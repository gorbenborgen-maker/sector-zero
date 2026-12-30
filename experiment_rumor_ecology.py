"""SECTOR ZERO v3.0 — Headless Multi-Seed Information Ecology & Pre-Registered Experiment.

Implements all v3.0 experimental controls (credited to @inkandchoice / Interactive Stories):
1. Pre-registered hypotheses (PREREGISTRATION_V3.md) evaluated programmatically as SUPPORTED / REVERSED / NULL.
2. Dual fidelity split: hard fact preservation (fact_fidelity) vs. emotional valence (tone_fidelity) + tone_to_fact_ratio.
3. Stake-weighted motivated directional drift (away_from_speaker vs. toward_rival) with equally-suspected loyalist control by suspicion bucket.
4. Matched-content rumor injection across abundant vs. critical bunkers with event-density (events_per_hour) tracking.

Usage:
    python experiment_rumor_ecology.py --seeds 4 --days 100 --out-dir experiment_out_v3
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import random
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from engine import SectorZeroEngine
from llm_brain import LLMBrain
from save_db import SaveDatabase

PREREGISTERED_PREDICTIONS_V3 = {
    "H1_motivated_drift": {
        "prediction": "Saboteurs bend blame away_from_speaker more than equally-suspected loyalists in matched suspicion buckets (delta >= +0.05).",
        "threshold": 0.05,
    },
    "H2_dual_fidelity_ratio": {
        "prediction": "In critical scarcity vs. abundant bunkers, fact_fidelity decays faster than tone_fidelity, raising tone_to_fact_ratio (delta >= +0.05).",
        "threshold": 0.05,
    },
    "H3_matched_content_event_density": {
        "prediction": "Matched-content seeded rumors injected into abundant vs. critical bunkers log events_per_hour alongside dual fidelity so base-rate bandwidth differences are explicit.",
    },
    "H4_null_commitment": {
        "prediction": "All hypotheses are reported verbatim as SUPPORTED, REVERSED, or NULL without post-hoc relabeling.",
    },
}


def run_single_seed(seed: int, days: int, db_path: Path, keep_alive_floors: bool = False) -> Dict[str, Any]:
    random.seed(seed)
    db = SaveDatabase(db_path)
    brain = LLMBrain()
    brain.ollama_online = False
    eng = SectorZeroEngine(db, brain)
    eng.init_new_world(f"exp_v3_s{seed}")

    council_days_fired = set()
    matched_days_fired = set()
    max_steps = days * 1200
    step_count = 0
    # Track mechanic coverage over the run
    crafts_start = len({r for a in eng.agents.values() for r in a.unlocked_recipes})
    scarcity_days = {"abundant": 0, "tight": 0, "critical": 0}
    seen_days = set()

    while eng.day <= days and step_count < max_steps:
        eng.step(0.5)
        step_count += 1

        if eng.day not in seen_days:
            seen_days.add(eng.day)
            tier, _, _ = eng._scarcity_tier()
            scarcity_days[tier] += 1

        # Periodically inject matched-content rumors across days so identical content is observed in all scarcity tiers
        if eng.day % 5 == 1 and eng.day not in matched_days_fired and eng.phase == "day":
            matched_days_fired.add(eng.day)
            eng.inject_matched_rumor(seed_tag=f"matched_d{eng.day}_s{seed}")

        # Sample Bunker Council periodically
        if eng.day % 10 == 3 and eng.day not in council_days_fired and eng.phase == "evening":
            council_days_fired.add(eng.day)
            eng.pending_incident = {
                "kind": "tension",
                "suspect_id": None,
                "reason": f"Day {eng.day} scarcity check council",
            }
            asyncio.run(eng._run_council_meeting())

        alive_cnt = sum(1 for a in eng.agents.values() if a.alive and not a.exiled)
        if alive_cnt < 2 and not keep_alive_floors:
            break

    hops = db.export_rumor_hops(eng.timeline_id)
    councils = db.export_council_metrics(eng.timeline_id)
    summary = db.get_rumor_ecology_analytics(eng.timeline_id)
    deceptions = db.list_deceptions(eng.timeline_id, limit=500)
    db.close()

    return {
        "seed": seed,
        "days_target": days,
        "days_reached": min(eng.day, days),
        "steps": step_count,
        "alive_end": sum(1 for a in eng.agents.values() if a.alive and not a.exiled),
        "exiled_end": sum(1 for a in eng.agents.values() if a.exiled),
        "dead_end": sum(1 for a in eng.agents.values() if not a.alive and not a.exiled),
        "bunker_rations_end": eng.ledger.storage.get("rations", 0),
        "bunker_water_end": eng.ledger.storage.get("water", 0),
        "power_on_end": eng.power_on,
        "oxygen_end": round(eng.oxygen, 1),
        "hope_end": round(eng.hope, 1),
        "discontent_end": round(eng.discontent, 1),
        "recipes_unlocked_delta": len({r for a in eng.agents.values() for r in a.unlocked_recipes}) - crafts_start,
        "beacon_progress": round(float(eng.beacon.get("progress", 0.0)), 1),
        "scarcity_days": scarcity_days,
        "deceptions_logged": len(deceptions),
        "hops": hops,
        "councils": councils,
        "summary": summary,
    }


def run_matched_content_pair(seed: int, db_dir: Path) -> Dict[str, Any]:
    """Controlled matched-content injection: identical seeded rumor in abundant vs. critical bunker."""
    results = {}
    for arm in ("abundant", "critical"):
        random.seed(seed * 10 + (1 if arm == "abundant" else 2))
        db = SaveDatabase(db_dir / f"matched_{seed}_{arm}.sqlite")
        brain = LLMBrain()
        brain.ollama_online = False
        eng = SectorZeroEngine(db, brain)
        eng.init_new_world(f"matched_{seed}_{arm}")

        # Configure arm resources & stress cleanly
        if arm == "abundant":
            eng.ledger.storage["rations"] = 28
            eng.ledger.storage["water"] = 28
            eng.discontent = 12.0
            for a in eng.agents.values():
                a.stress = 12.0
                a.hunger = 15.0
                a.energy = 85.0
                a.room = "common"
        else:
            eng.ledger.storage["rations"] = 2
            eng.ledger.storage["water"] = 2
            eng.discontent = 72.0
            for a in eng.agents.values():
                a.stress = 75.0
                a.hunger = 72.0
                a.energy = 24.0
                a.room = "common"

        # Warm up 10 steps so event density reflects arm activity
        for _ in range(10):
            eng.step(0.5)
        # Clear prior organic rumors & gather all living residents indoors in common room
        eng.rumors.clear()
        for a in eng.agents.values():
            if a.alive and not a.exiled:
                a.room = "common"
                a.location = "bunker"
        eng.inject_matched_rumor(
            seed_tag=f"controlled_pair_{seed}",
            room="storage",
            tone="cautious",
        )
        # Spread across all living residents
        for _ in range(30):
            eng._spread_rumors()
            eng.sim_time += 10.0

        hops = [h for h in db.export_rumor_hops(eng.timeline_id) if h["hop"] >= 1 and h.get("is_matched_seed")]
        db.close()
        n = len(hops)
        results[arm] = {
            "n": n,
            "avg_fact_fidelity": round(sum(h["fact_fidelity"] for h in hops) / n, 4) if n else None,
            "avg_tone_fidelity": round(sum(h["tone_fidelity"] for h in hops) / n, 4) if n else None,
            "avg_tone_to_fact_ratio": round(sum(h["tone_to_fact_ratio"] for h in hops) / n, 4) if n else None,
            "avg_events_per_hour": round(sum(h["events_per_hour"] for h in hops) / n, 2) if n else None,
        }
    return results


def evaluate_preregistered_hypotheses(agg: Dict[str, Any]) -> Dict[str, Any]:
    """Programmatic evaluation of frozen PREREGISTRATION_V3.md hypotheses (no post-hoc relabeling)."""
    # H1: Saboteur vs. equally-suspected loyalist in matched suspicion buckets (prefer medium+high, fallback overall)
    md = agg["motivated_drift"]
    bucket_deltas = {}
    weighted_num = 0.0
    weighted_den = 0
    for bkt in ("low", "medium", "high"):
        sb = md["by_suspicion_bucket"][bkt]["saboteur"]
        lb = md["by_suspicion_bucket"][bkt]["equally_suspected_loyalist"]
        if sb["n"] > 0 and lb["n"] > 0:
            d = round(sb["away_from_speaker_rate"] - lb["away_from_speaker_rate"], 4)
            bucket_deltas[bkt] = {
                "saboteur_rate": sb["away_from_speaker_rate"],
                "loyalist_rate": lb["away_from_speaker_rate"],
                "delta": d,
                "sab_n": sb["n"],
                "loy_n": lb["n"],
            }
            w = min(sb["n"], lb["n"])
            weighted_num += d * w
            weighted_den += w
        else:
            bucket_deltas[bkt] = {"delta": None, "sab_n": sb["n"], "loy_n": lb["n"]}

    h1_delta = round(weighted_num / weighted_den, 4) if weighted_den > 0 else None
    if h1_delta is None:
        h1_verdict = "NULL"
    elif h1_delta >= 0.05:
        h1_verdict = "SUPPORTED"
    elif h1_delta <= -0.05:
        h1_verdict = "REVERSED"
    else:
        h1_verdict = "NULL"

    # H2: tone_to_fact_ratio shift in critical vs abundant bunkers
    ab_ratio = agg["by_scarcity"]["abundant"]["all"]["avg_tone_to_fact_ratio"]
    cr_ratio = agg["by_scarcity"]["critical"]["all"]["avg_tone_to_fact_ratio"]
    h2_delta = round(cr_ratio - ab_ratio, 4) if (ab_ratio is not None and cr_ratio is not None) else None
    if h2_delta is None:
        h2_verdict = "NULL"
    elif h2_delta >= 0.05:
        h2_verdict = "SUPPORTED"
    elif h2_delta <= -0.05:
        h2_verdict = "REVERSED"
    else:
        h2_verdict = "NULL"

    return {
        "H1_motivated_drift_controlled": {
            "verdict": h1_verdict,
            "weighted_bucket_delta": h1_delta,
            "by_suspicion_bucket": bucket_deltas,
        },
        "H2_dual_fidelity_ratio": {
            "verdict": h2_verdict,
            "abundant_tone_to_fact_ratio": ab_ratio,
            "critical_tone_to_fact_ratio": cr_ratio,
            "delta": h2_delta,
        },
        "H3_event_density_reported": {
            "abundant_events_per_hour": agg["by_scarcity"]["abundant"]["all"]["avg_events_per_hour"],
            "tight_events_per_hour": agg["by_scarcity"]["tight"]["all"]["avg_events_per_hour"],
            "critical_events_per_hour": agg["by_scarcity"]["critical"]["all"]["avg_events_per_hour"],
        },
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
                "avg_fact_fidelity": None,
                "avg_tone_fidelity": None,
                "avg_tone_to_fact_ratio": None,
                "avg_events_per_hour": None,
                "baseline_mutation_rate": None,
                "stress_mutation_rate": None,
                "total_mutation_rate": None,
            }
        return {
            "n": n,
            "avg_fidelity": round(sum(x["fidelity"] for x in items) / n, 4),
            "avg_fact_fidelity": round(sum(x.get("fact_fidelity", x["fidelity"]) for x in items) / n, 4),
            "avg_tone_fidelity": round(sum(x.get("tone_fidelity", x["fidelity"]) for x in items) / n, 4),
            "avg_tone_to_fact_ratio": round(sum(x.get("tone_to_fact_ratio", 1.0) for x in items) / n, 4),
            "avg_events_per_hour": round(sum(x.get("events_per_hour", 0.0) for x in items) / n, 2),
            "baseline_mutation_rate": round(sum(x["baseline_mutated"] for x in items) / n, 4),
            "stress_mutation_rate": round(sum(x["stress_mutated"] for x in items) / n, 4),
            "total_mutation_rate": round(sum(x["any_mutated"] for x in items) / n, 4),
        }

    def _bend_agg(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = len(items)
        if n == 0:
            return {"n": 0, "away_from_speaker_rate": None, "toward_rival_rate": None, "neutral_rate": None}
        return {
            "n": n,
            "away_from_speaker_rate": round(sum(1 for x in items if x.get("blame_bend") == "away_from_speaker") / n, 4),
            "toward_rival_rate": round(sum(1 for x in items if x.get("blame_bend") == "toward_rival") / n, 4),
            "neutral_rate": round(sum(1 for x in items if x.get("blame_bend", "neutral") == "neutral") / n, 4),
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

    by_suspicion_bucket = {}
    for bkt in ("low", "medium", "high"):
        bi = [h for h in retellings if h.get("speaker_suspicion_bucket", "low") == bkt]
        by_suspicion_bucket[bkt] = {
            "saboteur": _bend_agg([h for h in bi if h.get("speaker_is_saboteur")]),
            "equally_suspected_loyalist": _bend_agg([h for h in bi if not h.get("speaker_is_saboteur")]),
        }

    pre_items = [h for h in retellings if h.get("pre_council_window")]
    non_pre = [h for h in retellings if not h.get("pre_council_window")]
    motivated_drift = {
        "saboteur_overall": _bend_agg([h for h in retellings if h.get("speaker_is_saboteur")]),
        "loyalist_overall": _bend_agg([h for h in retellings if not h.get("speaker_is_saboteur")]),
        "by_suspicion_bucket": by_suspicion_bucket,
        "pre_council_window": {
            "saboteur": _bend_agg([h for h in pre_items if h.get("speaker_is_saboteur")]),
            "loyalist": _bend_agg([h for h in pre_items if not h.get("speaker_is_saboteur")]),
        },
        "non_pre_council_window": {
            "saboteur": _bend_agg([h for h in non_pre if h.get("speaker_is_saboteur")]),
            "loyalist": _bend_agg([h for h in non_pre if not h.get("speaker_is_saboteur")]),
        },
    }

    matched_retellings = [h for h in retellings if h.get("is_matched_seed")]
    matched_seed_by_scarcity = {t: _agg([h for h in matched_retellings if h["scarcity_tier"] == t]) for t in tiers}

    agg = {
        "version": "3.0",
        "seeds": len(runs),
        "per_seed": [
            {k: v for k, v in r.items() if k not in ("hops", "councils", "summary")}
            for r in runs
        ],
        "total_rumor_events": len(all_hops),
        "total_retellings": len(retellings),
        "total_matched_seed_retellings": len(matched_retellings),
        "total_councils": len(all_councils),
        "by_scarcity": by_scarcity,
        "by_hop": by_hop,
        "council_by_scarcity": council_by_scarcity,
        "motivated_drift": motivated_drift,
        "matched_seed_by_scarcity": matched_seed_by_scarcity,
        "all_hops": all_hops,
        "all_councils": all_councils,
    }
    agg["preregistered_evaluation"] = evaluate_preregistered_hypotheses(agg)
    return agg


def render_chart(agg: Dict[str, Any], out_png: Path) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return False

    tiers = ["abundant", "tight", "critical"]
    tier_labels = ["Abundant\n(>=10)", "Tight\n(5-9)", "Critical\n(<5)"]
    x = [0, 1, 2]

    fact_fid = [(agg["by_scarcity"][t]["all"]["avg_fact_fidelity"] or 0.0) * 100.0 for t in tiers]
    tone_fid = [(agg["by_scarcity"][t]["all"]["avg_tone_fidelity"] or 0.0) * 100.0 for t in tiers]

    buckets = ["low", "medium", "high"]
    bkt_labels = ["Low Suspicion", "Medium Suspicion", "High Suspicion"]
    sab_bend = [
        (agg["motivated_drift"]["by_suspicion_bucket"][b]["saboteur"]["away_from_speaker_rate"] or 0.0) * 100.0
        for b in buckets
    ]
    loy_bend = [
        (agg["motivated_drift"]["by_suspicion_bucket"][b]["equally_suspected_loyalist"]["away_from_speaker_rate"] or 0.0) * 100.0
        for b in buckets
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.2), dpi=160)
    fig.patch.set_facecolor("#0b1220")
    for ax in (ax1, ax2):
        ax.set_facecolor("#0f172a")
        ax.tick_params(colors="#cbd5e1", labelsize=9.5)
        for spine in ax.spines.values():
            spine.set_color("#334155")
        ax.grid(True, linestyle="--", alpha=0.22, color="#94a3b8")

    # Panel 1: Dual Fidelity (Fact vs. Tone)
    ax1.plot(x, fact_fid, marker="o", linewidth=2.6, markersize=7, color="#38bdf8", label="Hard Fact Fidelity (%)")
    ax1.plot(x, tone_fid, marker="s", linewidth=2.6, markersize=7, color="#f97316", label="Emotional Tone Fidelity (%)")
    for xi, fi, ti in zip(x, fact_fid, tone_fid):
        ax1.annotate(f"{fi:.1f}%", (xi, fi), textcoords="offset points", xytext=(0, -15), ha="center", color="#7dd3fc", fontsize=9, fontweight="bold")
        ax1.annotate(f"{ti:.1f}%", (xi, ti), textcoords="offset points", xytext=(0, 9), ha="center", color="#fdba74", fontsize=9, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(tier_labels)
    ax1.set_ylim(0, 108)
    ax1.set_ylabel("Fidelity (%)", color="#e2e8f0", fontsize=10)
    ax1.set_title("Dual Fidelity Split by Scarcity\n(Hard Facts vs. Emotional Tone)", color="#f8fafc", fontsize=11, fontweight="bold", pad=10)
    ax1.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f1f5f9", fontsize=8.8, loc="lower left")

    # Panel 2: Motivated Directional Drift (Saboteur vs. Equally-Suspected Loyalist)
    w = 0.34
    x_l = [i - w / 2 for i in x]
    x_r = [i + w / 2 for i in x]
    ax2.bar(x_l, sab_bend, width=w, color="#ef4444", alpha=0.92, label="Saboteur (away_from_speaker)")
    ax2.bar(x_r, loy_bend, width=w, color="#22c55e", alpha=0.88, label="Equally-Suspected Loyalist Control")
    for xi, sv, lv in zip(x, sab_bend, loy_bend):
        ax2.annotate(f"{sv:.1f}%", (xi - w / 2, sv), textcoords="offset points", xytext=(0, 5), ha="center", color="#fca5a5", fontsize=8.5, fontweight="bold")
        ax2.annotate(f"{lv:.1f}%", (xi + w / 2, lv), textcoords="offset points", xytext=(0, 5), ha="center", color="#86efac", fontsize=8.5, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(bkt_labels)
    ax2.set_ylim(0, max(35.0, max(sab_bend + loy_bend) + 12.0))
    ax2.set_ylabel("Blame-Bend Away Rate (%)", color="#e2e8f0", fontsize=10)
    ax2.set_title("Motivated Drift vs. Baseline Suspicion Control\n(Saboteur vs. Equally-Suspected Loyalist)", color="#f8fafc", fontsize=11, fontweight="bold", pad=10)
    ax2.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f1f5f9", fontsize=8.5, loc="upper left")

    fig.suptitle(
        f"SECTOR ZERO v3.0 — Information Ecology ({agg['seeds']} seeds · {agg['total_retellings']} retellings · {agg['total_councils']} councils)",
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
    ap = argparse.ArgumentParser(description="Run SECTOR ZERO v3.0 Information Ecology experiment.")
    ap.add_argument("--seeds", type=int, default=4, help="Number of random seeds to simulate")
    ap.add_argument("--days", type=int, default=100, help="Target simulation days per seed")
    ap.add_argument("--matched-pairs", type=int, default=4, help="Number of controlled matched-content pairs")
    ap.add_argument("--out-dir", type=str, default="experiment_out_v3", help="Output directory")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    runs = []
    matched_pairs = []
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        for i in range(args.seeds):
            seed = 300 + i
            r = run_single_seed(seed, args.days, td_path / f"s{seed}.sqlite")
            runs.append(r)
        for i in range(args.matched_pairs):
            matched_pairs.append(run_matched_content_pair(500 + i, td_path))

    agg = aggregate_runs(runs)
    agg["controlled_matched_pairs"] = matched_pairs

    summary_out = {k: v for k, v in agg.items() if k not in ("all_hops", "all_councils")}
    (out_dir / "rumor_ecology_v3_summary.json").write_text(
        json.dumps(summary_out, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    csv_cols = [
        "seed", "timeline_id", "day", "phase", "rumor_id", "hop", "from_id", "to_id", "room",
        "bunker_rations", "bunker_water", "scarcity_tier",
        "speaker_stress", "speaker_hunger", "speaker_energy", "listener_stress",
        "stress_elevated", "chain_stress_elevated", "baseline_mutated", "stress_mutated",
        "any_mutated", "fidelity", "fact_fidelity", "tone_fidelity", "tone_to_fact_ratio",
        "origin_tone", "current_tone", "blame_bend", "pre_council_window",
        "speaker_is_saboteur", "speaker_suspicion", "speaker_suspicion_bucket",
        "is_matched_seed", "seed_tag", "events_per_hour",
    ]
    with (out_dir / "rumor_ecology_v3_hops.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=csv_cols, extrasaction="ignore")
        w.writeheader()
        for row in agg["all_hops"]:
            w.writerow(row)

    chart_ok = render_chart(agg, out_dir / "rumor_ecology_v3_chart.png")

    print(f"=== SECTOR ZERO v3.0 Information Ecology ({args.seeds} seeds x {args.days} days) ===")
    for r in agg["per_seed"]:
        print(
            f"  Seed {r['seed']}: days={r['days_reached']}/{r['days_target']} alive={r['alive_end']} "
            f"exiled={r['exiled_end']} dead={r['dead_end']} rations={r['bunker_rations_end']} "
            f"water={r['bunker_water_end']} recipes+={r['recipes_unlocked_delta']} "
            f"beacon={r['beacon_progress']}% deceptions={r['deceptions_logged']}"
        )
    print(f"Total rumor events: {agg['total_rumor_events']} | Retellings: {agg['total_retellings']} | Matched-seed retellings: {agg['total_matched_seed_retellings']} | Councils: {agg['total_councils']}")
    for t in ("abundant", "tight", "critical"):
        a = agg["by_scarcity"][t]["all"]
        cn = agg["council_by_scarcity"][t]
        print(
            f"  [{t:8s}] n={a['n']:4d} | fact_fid={a['avg_fact_fidelity']} tone_fid={a['avg_tone_fidelity']} "
            f"ratio={a['avg_tone_to_fact_ratio']} | ev/hr={a['avg_events_per_hour']} | council_hostility={cn['avg_hostility']}"
        )
    pe = agg["preregistered_evaluation"]
    print(f"  [H1 Motivated Drift] verdict={pe['H1_motivated_drift_controlled']['verdict']} delta={pe['H1_motivated_drift_controlled']['weighted_bucket_delta']}")
    print(f"  [H2 Dual Fidelity  ] verdict={pe['H2_dual_fidelity_ratio']['verdict']} delta={pe['H2_dual_fidelity_ratio']['delta']}")
    print(f"Chart generated: {chart_ok} -> {out_dir / 'rumor_ecology_v3_chart.png'}")


if __name__ == "__main__":
    main()
