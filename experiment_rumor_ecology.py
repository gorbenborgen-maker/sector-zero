"""SECTOR ZERO v2.0 — Headless Multi-Seed Information Ecology & Scarcity Experiment.

Tests the null hypothesis vs. situated drama hypothesis:
- Does rumor fidelity degrade flatly across scarcity tiers (uniform baseline mutation = null hypothesis)?
- Or does resource scarcity + stress/fatigue degrade rumor fidelity *beyond* the baseline mutation rate,
  while shifting Bunker Council verdicts toward hostility?

Usage:
    python experiment_rumor_ecology.py --seeds 5 --days 10 --out-dir experiment_out
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import random
import tempfile
from pathlib import Path
from typing import Any, Dict, List

from engine import SectorZeroEngine
from llm_brain import LLMBrain
from save_db import SaveDatabase


def run_single_seed(seed: int, days: int, db_path: Path) -> Dict[str, Any]:
    random.seed(seed)
    db = SaveDatabase(db_path)
    brain = LLMBrain()
    brain.ollama_online = False
    eng = SectorZeroEngine(db, brain)
    eng.init_new_world(f"exp_s{seed}")

    council_days_fired = set()
    max_steps = days * 1200
    step_count = 0

    while eng.day <= days and step_count < max_steps:
        eng.step(0.5)
        step_count += 1
        # Sample council tone periodically across abundant, tight, and critical days
        if eng.day in (1, 3, 6, 9) and eng.day not in council_days_fired and eng.phase == "evening":
            council_days_fired.add(eng.day)
            eng.pending_incident = {
                "kind": "tension",
                "suspect_id": None,
                "reason": f"Day {eng.day} scarcity check council",
            }
            asyncio.run(eng._run_council_meeting())
        # Stop early if fewer than 3 alive residents remain
        alive_cnt = sum(1 for a in eng.agents.values() if a.alive and not a.exiled)
        if alive_cnt < 3:
            break

    hops = db.export_rumor_hops(eng.timeline_id)
    councils = db.export_council_metrics(eng.timeline_id)
    summary = db.get_rumor_ecology_analytics(eng.timeline_id)
    db.close()
    return {
        "seed": seed,
        "days_reached": eng.day,
        "alive_end": sum(1 for a in eng.agents.values() if a.alive and not a.exiled),
        "hops": hops,
        "councils": councils,
        "summary": summary,
    }


def aggregate_runs(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    all_hops: List[Dict[str, Any]] = []
    all_councils: List[Dict[str, Any]] = []
    for r in runs:
        for h in r["hops"]:
            h_copy = dict(h)
            h_copy["seed"] = r["seed"]
            all_hops.append(h_copy)
        for c in r["councils"]:
            c_copy = dict(c)
            c_copy["seed"] = r["seed"]
            all_councils.append(c_copy)

    retellings = [h for h in all_hops if h["hop"] >= 1]
    tiers = ["abundant", "tight", "critical"]

    def _agg(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = len(items)
        if n == 0:
            return {
                "n": 0,
                "avg_fidelity": None,
                "baseline_mutation_rate": None,
                "stress_mutation_rate": None,
                "total_mutation_rate": None,
            }
        return {
            "n": n,
            "avg_fidelity": round(sum(x["fidelity"] for x in items) / n, 4),
            "baseline_mutation_rate": round(sum(x["baseline_mutated"] for x in items) / n, 4),
            "stress_mutation_rate": round(sum(x["stress_mutated"] for x in items) / n, 4),
            "total_mutation_rate": round(sum(x["any_mutated"] for x in items) / n, 4),
        }

    by_scarcity = {}
    for t in tiers:
        ti = [h for h in retellings if h["scarcity_tier"] == t]
        by_scarcity[t] = {
            "all": _agg(ti),
            "calm_chain": _agg([h for h in ti if not h["chain_stress_elevated"]]),
            "stressed_chain": _agg([h for h in ti if h["chain_stress_elevated"]]),
        }

    by_hop = {}
    for hp, key in ((1, "hop_1"), (2, "hop_2"), (3, "hop_3plus")):
        hi = [h for h in retellings if (h["hop"] == hp if hp < 3 else h["hop"] >= 3)]
        by_hop[key] = {
            "all": _agg(hi),
            "calm_chain": _agg([h for h in hi if not h["chain_stress_elevated"]]),
            "stressed_chain": _agg([h for h in hi if h["chain_stress_elevated"]]),
        }

    council_by_scarcity = {}
    for t in tiers:
        ci = [c for c in all_councils if c["scarcity_tier"] == t]
        cn = len(ci)
        council_by_scarcity[t] = {
            "n": cn,
            "avg_hostility": round(sum(c["hostility_ratio"] for c in ci) / cn, 4) if cn else None,
            "exile_rate": round(sum(1 for c in ci if c["verdict"] == "exile") / cn, 4) if cn else None,
        }

    return {
        "seeds": len(runs),
        "total_rumor_events": len(all_hops),
        "total_retellings": len(retellings),
        "total_councils": len(all_councils),
        "by_scarcity": by_scarcity,
        "by_hop": by_hop,
        "council_by_scarcity": council_by_scarcity,
        "all_hops": all_hops,
        "all_councils": all_councils,
    }


def render_chart(agg: Dict[str, Any], out_png: Path) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return False

    tiers = ["abundant", "tight", "critical"]
    labels = ["Abundant\n(Food/Water >= 10)", "Tight\n(5–9)", "Critical\n(< 5)"]
    x = [0, 1, 2]

    calm_fid = [
        (agg["by_scarcity"][t]["calm_chain"]["avg_fidelity"] or 0.0) * 100.0
        if agg["by_scarcity"][t]["calm_chain"]["n"] > 0 else None
        for t in tiers
    ]
    stress_fid = [
        (agg["by_scarcity"][t]["stressed_chain"]["avg_fidelity"] or 0.0) * 100.0
        if agg["by_scarcity"][t]["stressed_chain"]["n"] >= 5 else None
        for t in tiers
    ]

    base_mut = [(agg["by_scarcity"][t]["all"]["baseline_mutation_rate"] or 0.0) * 100.0 for t in tiers]
    stress_mut = [(agg["by_scarcity"][t]["all"]["stress_mutation_rate"] or 0.0) * 100.0 for t in tiers]
    hostility = [
        (agg["council_by_scarcity"][t]["avg_hostility"] or 0.0) * 100.0
        if agg["council_by_scarcity"][t]["n"] > 0 else None
        for t in tiers
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2), dpi=160)
    fig.patch.set_facecolor("#0b1220")
    for ax in (ax1, ax2):
        ax.set_facecolor("#0f172a")
        ax.tick_params(colors="#cbd5e1", labelsize=9.5)
        for spine in ax.spines.values():
            spine.set_color("#334155")
        ax.grid(True, linestyle="--", alpha=0.22, color="#94a3b8")

    # Left Panel: Rumor Fidelity (Null Hypothesis vs Stressed Chain)
    cx = [i for i, v in zip(x, calm_fid) if v is not None]
    cy = [v for v in calm_fid if v is not None]
    sx = [i for i, v in zip(x, stress_fid) if v is not None]
    sy = [v for v in stress_fid if v is not None]

    if cx:
        ax1.plot(cx, cy, marker="o", linewidth=2.6, markersize=7, color="#22c55e", label="Calm Chain (Null Baseline)")
        for xi, yi in zip(cx, cy):
            ax1.annotate(f"{yi:.1f}%", (xi, yi), textcoords="offset points", xytext=(0, 9), ha="center", color="#86efac", fontsize=9, fontweight="bold")
    if sx:
        ax1.plot(sx, sy, marker="s", linewidth=2.6, markersize=7, color="#ef4444", label="Stress / Fatigue-Elevated Chain")
        for xi, yi in zip(sx, sy):
            ax1.annotate(f"{yi:.1f}%", (xi, yi), textcoords="offset points", xytext=(0, -15), ha="center", color="#fca5a5", fontsize=9, fontweight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 108)
    ax1.set_ylabel("Mean Rumor Fidelity (%)", color="#e2e8f0", fontsize=10)
    ax1.set_title("Rumor Fidelity vs. Resource Scarcity\n(Null Hypothesis vs. Situated Pressure)", color="#f8fafc", fontsize=11, fontweight="bold", pad=10)
    ax1.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f1f5f9", fontsize=8.8, loc="lower left")

    # Right Panel: Stacked Mutation Rate (Baseline vs Stress-Driven) + Council Hostility
    width = 0.42
    ax2.bar(x, base_mut, width=width, color="#38bdf8", alpha=0.88, label="Baseline Random Drift (Null)")
    ax2.bar(x, stress_mut, width=width, bottom=base_mut, color="#f97316", alpha=0.92, label="Stress / Scarcity-Driven Mutation")

    hx = [i for i, v in zip(x, hostility) if v is not None]
    hy = [v for v in hostility if v is not None]
    if hx:
        ax2.plot(hx, hy, marker="D", linewidth=2.4, markersize=6.5, color="#e879f9", label="Council Hostility Ratio")
        for xi, yi in zip(hx, hy):
            ax2.annotate(f"{yi:.0f}%", (xi, yi), textcoords="offset points", xytext=(0, 8), ha="center", color="#f0abfc", fontsize=9, fontweight="bold")

    ax2.set_xticks(x)
    ax2.set_xticklabels(labels)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("Rate / Hostility (%)", color="#e2e8f0", fontsize=10)
    ax2.set_title("Mutation Source & Council Hostility by Scarcity\n(Separating Null Drift from Pressure)", color="#f8fafc", fontsize=11, fontweight="bold", pad=10)
    ax2.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f1f5f9", fontsize=8.5, loc="upper left")

    fig.suptitle(
        f"SECTOR ZERO v2.0 — Information Ecology ({agg['seeds']} seeds · {agg['total_retellings']} rumor hops · {agg['total_councils']} councils)",
        color="#f8fafc",
        fontsize=12.5,
        fontweight="bold",
        y=0.99,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_png, facecolor=fig.get_facecolor(), dpi=160)
    plt.close(fig)
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description="Run SECTOR ZERO v2.0 Information Ecology experiment.")
    ap.add_argument("--seeds", type=int, default=5, help="Number of random seeds to simulate")
    ap.add_argument("--days", type=int, default=10, help="Target simulation days per seed")
    ap.add_argument("--out-dir", type=str, default="experiment_out", help="Output directory")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    runs = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(args.seeds):
            seed = 100 + i
            r = run_single_seed(seed, args.days, Path(td) / f"s{seed}.sqlite")
            runs.append(r)

    agg = aggregate_runs(runs)

    # Save JSON summary (without bulky raw lists)
    summary_out = {k: v for k, v in agg.items() if k not in ("all_hops", "all_councils")}
    (out_dir / "rumor_ecology_summary.json").write_text(
        json.dumps(summary_out, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Save raw CSV of all hops
    csv_cols = [
        "seed", "timeline_id", "day", "phase", "rumor_id", "hop", "from_id", "to_id", "room",
        "bunker_rations", "bunker_water", "scarcity_tier",
        "speaker_stress", "speaker_hunger", "speaker_energy", "listener_stress",
        "stress_elevated", "chain_stress_elevated", "baseline_mutated", "stress_mutated",
        "any_mutated", "fidelity",
    ]
    with (out_dir / "rumor_ecology_hops.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=csv_cols, extrasaction="ignore")
        w.writeheader()
        for row in agg["all_hops"]:
            w.writerow(row)

    chart_ok = render_chart(agg, out_dir / "rumor_ecology_v2_chart.png")

    print(f"=== SECTOR ZERO v2.0 Information Ecology ({args.seeds} seeds x {args.days} days) ===")
    print(f"Total rumor events: {agg['total_rumor_events']} | Retellings (hop 1+): {agg['total_retellings']} | Councils: {agg['total_councils']}")
    for t in ("abundant", "tight", "critical"):
        c = agg["by_scarcity"][t]["calm_chain"]
        s = agg["by_scarcity"][t]["stressed_chain"]
        a = agg["by_scarcity"][t]["all"]
        cn = agg["council_by_scarcity"][t]
        print(
            f"  [{t:8s}] calm_fid={c['avg_fidelity']} (n={c['n']}) | "
            f"stressed_fid={s['avg_fidelity']} (n={s['n']}) | "
            f"base_mut={a['baseline_mutation_rate']} stress_mut={a['stress_mutation_rate']} | "
            f"council_hostility={cn['avg_hostility']} (n={cn['n']})"
        )
    print(f"Chart generated: {chart_ok} -> {out_dir / 'rumor_ecology_v2_chart.png'}")


if __name__ == "__main__":
    main()
