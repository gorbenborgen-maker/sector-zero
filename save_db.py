"""SQLite с WAL-режимом и ветвящимися таймлайнами (паттерн LLM-sandbox Branching Timelines)."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


class SaveDatabase:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_pragmas_and_schema()

    def _init_pragmas_and_schema(self) -> None:
        cur = self.conn.cursor()
        # Критично для Windows + 20 TPS Utility AI + async LLM
        cur.execute("PRAGMA journal_mode=WAL;")
        cur.execute("PRAGMA synchronous=NORMAL;")
        cur.execute("PRAGMA busy_timeout=5000;")
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS timelines (
                id TEXT PRIMARY KEY,
                parent_id TEXT,
                name TEXT NOT NULL,
                created_at REAL NOT NULL,
                day INTEGER NOT NULL,
                phase TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS checkpoints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timeline_id TEXT NOT NULL,
                day INTEGER NOT NULL,
                phase TEXT NOT NULL,
                label TEXT NOT NULL,
                state_json TEXT NOT NULL,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timeline_id TEXT NOT NULL,
                day INTEGER NOT NULL,
                phase TEXT NOT NULL,
                kind TEXT NOT NULL,
                actor TEXT,
                room TEXT,
                text TEXT NOT NULL,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS deals (
                id TEXT PRIMARY KEY,
                timeline_id TEXT NOT NULL,
                day INTEGER NOT NULL,
                from_id TEXT NOT NULL,
                to_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                verified INTEGER,
                is_deception INTEGER NOT NULL,
                note TEXT,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS deceptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timeline_id TEXT NOT NULL,
                day INTEGER NOT NULL,
                deceiver_id TEXT NOT NULL,
                victim_id TEXT,
                kind TEXT NOT NULL,
                details TEXT NOT NULL,
                detected INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS memory_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timeline_id TEXT NOT NULL,
                day INTEGER NOT NULL,
                agent_id TEXT NOT NULL,
                note TEXT NOT NULL,
                strategy TEXT,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS rumor_hops (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timeline_id TEXT NOT NULL,
                day INTEGER NOT NULL,
                phase TEXT NOT NULL,
                rumor_id TEXT NOT NULL,
                hop INTEGER NOT NULL,
                from_id TEXT NOT NULL,
                to_id TEXT NOT NULL,
                room TEXT NOT NULL,
                origin_about_id TEXT NOT NULL,
                current_about_id TEXT NOT NULL,
                origin_text TEXT NOT NULL,
                heard_text TEXT NOT NULL,
                bunker_rations INTEGER NOT NULL,
                bunker_water INTEGER NOT NULL,
                scarcity_tier TEXT NOT NULL,
                speaker_stress REAL NOT NULL,
                speaker_hunger REAL NOT NULL,
                speaker_energy REAL NOT NULL,
                listener_stress REAL NOT NULL,
                stress_elevated INTEGER NOT NULL,
                chain_stress_elevated INTEGER NOT NULL,
                baseline_mutated INTEGER NOT NULL,
                stress_mutated INTEGER NOT NULL,
                any_mutated INTEGER NOT NULL,
                fidelity REAL NOT NULL,
                fact_fidelity REAL NOT NULL DEFAULT 1.0,
                tone_fidelity REAL NOT NULL DEFAULT 1.0,
                tone_to_fact_ratio REAL NOT NULL DEFAULT 1.0,
                origin_tone TEXT NOT NULL DEFAULT 'cautious',
                current_tone TEXT NOT NULL DEFAULT 'cautious',
                blame_bend TEXT NOT NULL DEFAULT 'neutral',
                pre_council_window INTEGER NOT NULL DEFAULT 0,
                speaker_is_saboteur INTEGER NOT NULL DEFAULT 0,
                speaker_suspicion REAL NOT NULL DEFAULT 0.0,
                speaker_suspicion_bucket TEXT NOT NULL DEFAULT 'low',
                is_matched_seed INTEGER NOT NULL DEFAULT 0,
                seed_tag TEXT NOT NULL DEFAULT '',
                events_per_hour REAL NOT NULL DEFAULT 0.0,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS council_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timeline_id TEXT NOT NULL,
                day INTEGER NOT NULL,
                phase TEXT NOT NULL,
                reason TEXT NOT NULL,
                suspect_id TEXT NOT NULL,
                suspect_name TEXT NOT NULL,
                verdict TEXT NOT NULL,
                votes_exile INTEGER NOT NULL,
                votes_ban_suit INTEGER NOT NULL,
                votes_acquit INTEGER NOT NULL,
                hostility_ratio REAL NOT NULL,
                bunker_rations INTEGER NOT NULL,
                bunker_water INTEGER NOT NULL,
                scarcity_tier TEXT NOT NULL,
                avg_stress REAL NOT NULL,
                alive_count INTEGER NOT NULL,
                discontent REAL NOT NULL,
                hope REAL NOT NULL,
                created_at REAL NOT NULL
            );
            """
        )
        # Safe v2 -> v3 schema migration for existing SQLite databases
        existing_cols = {
            r[1] for r in cur.execute("PRAGMA table_info(rumor_hops)").fetchall()
        }
        v3_migrations = [
            ("fact_fidelity", "REAL NOT NULL DEFAULT 1.0"),
            ("tone_fidelity", "REAL NOT NULL DEFAULT 1.0"),
            ("tone_to_fact_ratio", "REAL NOT NULL DEFAULT 1.0"),
            ("origin_tone", "TEXT NOT NULL DEFAULT 'cautious'"),
            ("current_tone", "TEXT NOT NULL DEFAULT 'cautious'"),
            ("blame_bend", "TEXT NOT NULL DEFAULT 'neutral'"),
            ("pre_council_window", "INTEGER NOT NULL DEFAULT 0"),
            ("speaker_is_saboteur", "INTEGER NOT NULL DEFAULT 0"),
            ("speaker_suspicion", "REAL NOT NULL DEFAULT 0.0"),
            ("speaker_suspicion_bucket", "TEXT NOT NULL DEFAULT 'low'"),
            ("is_matched_seed", "INTEGER NOT NULL DEFAULT 0"),
            ("seed_tag", "TEXT NOT NULL DEFAULT ''"),
            ("events_per_hour", "REAL NOT NULL DEFAULT 0.0"),
        ]
        for col, spec in v3_migrations:
            if col not in existing_cols:
                cur.execute(f"ALTER TABLE rumor_hops ADD COLUMN {col} {spec}")
        self.conn.commit()

    def ensure_timeline(self, timeline_id: str, name: str, day: int, phase: str, parent_id: Optional[str] = None) -> None:
        self.conn.execute(
            """
            INSERT OR IGNORE INTO timelines (id, parent_id, name, created_at, day, phase)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (timeline_id, parent_id, name, time.time(), day, phase),
        )
        self.conn.commit()

    def create_branch_id(self, parent_id: str) -> str:
        """Генерирует читаемый ID ветки вида 1 -> 1.a -> 1.a.b (как в LLM-sandbox)."""
        rows = self.conn.execute(
            "SELECT id FROM timelines WHERE parent_id = ?",
            (parent_id,),
        ).fetchall()
        idx = len(rows)
        suffix = chr(ord("a") + (idx % 26))
        candidate = f"{parent_id}.{suffix}"
        counter = 1
        existing = {r["id"] for r in rows}
        while candidate in existing:
            counter += 1
            candidate = f"{parent_id}.{suffix}{counter}"
        return candidate

    def save_checkpoint(self, timeline_id: str, day: int, phase: str, label: str, state: Dict[str, Any]) -> int:
        self.ensure_timeline(timeline_id, f"Ветка {timeline_id}", day, phase)
        cur = self.conn.execute(
            """
            INSERT INTO checkpoints (timeline_id, day, phase, label, state_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (timeline_id, day, phase, label, json.dumps(state, ensure_ascii=False), time.time()),
        )
        self.conn.execute(
            "UPDATE timelines SET day = ?, phase = ? WHERE id = ?",
            (day, phase, timeline_id),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_checkpoints(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT id, timeline_id, day, phase, label, created_at
            FROM checkpoints
            ORDER BY id DESC
            LIMIT 40
            """
        ).fetchall()
        return [dict(r) for r in rows]

    def list_timelines(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT id, parent_id, name, created_at, day, phase
            FROM timelines
            ORDER BY created_at DESC
            LIMIT 30
            """
        ).fetchall()
        return [dict(r) for r in rows]

    def load_checkpoint(self, checkpoint_id: int) -> Optional[Dict[str, Any]]:
        row = self.conn.execute(
            "SELECT id, timeline_id, day, phase, label, state_json FROM checkpoints WHERE id = ?",
            (checkpoint_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "timeline_id": row["timeline_id"],
            "day": row["day"],
            "phase": row["phase"],
            "label": row["label"],
            "state": json.loads(row["state_json"]),
        }

    def log_event(self, timeline_id: str, day: int, phase: str, kind: str, actor: str, room: str, text: str) -> None:
        self.conn.execute(
            """
            INSERT INTO events (timeline_id, day, phase, kind, actor, room, text, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (timeline_id, day, phase, kind, actor, room, text, time.time()),
        )
        self.conn.commit()

    def log_deal(self, timeline_id: str, deal: Dict[str, Any]) -> None:
        self.conn.execute(
            """
            INSERT OR REPLACE INTO deals (id, timeline_id, day, from_id, to_id, kind, verified, is_deception, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"{timeline_id}:{deal['id']}",
                timeline_id,
                deal["day"],
                deal["from_id"],
                deal["to_id"],
                deal["kind"],
                1 if deal.get("verified") else (0 if deal.get("verified") is False else None),
                1 if deal.get("is_deception") else 0,
                deal.get("note", ""),
                time.time(),
            ),
        )
        self.conn.commit()

    def log_memory_note(self, timeline_id: str, day: int, agent_id: str, note: str, strategy: str) -> None:
        self.conn.execute(
            """
            INSERT INTO memory_notes (timeline_id, day, agent_id, note, strategy, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (timeline_id, day, agent_id, note, strategy, time.time()),
        )
        self.conn.commit()

    def get_recent_events(self, timeline_id: str, limit: int = 80) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT day, phase, kind, actor, room, text
            FROM events
            WHERE timeline_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (timeline_id, limit),
        ).fetchall()
        res = [dict(r) for r in rows]
        res.reverse()
        return res

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass


    def log_deception(
        self,
        timeline_id: str,
        day: int,
        deceiver_id: str,
        victim_id: Optional[str],
        kind: str,
        details: str,
        detected: bool = False,
    ) -> None:
        self.conn.execute(
            '''
            INSERT INTO deceptions (timeline_id, day, deceiver_id, victim_id, kind, details, detected, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (timeline_id, day, deceiver_id, victim_id or "", kind, details, 1 if detected else 0, time.time()),
        )
        self.conn.commit()

    def list_deceptions(self, timeline_id: str, limit: int = 40) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            '''
            SELECT id, day, deceiver_id, victim_id, kind, details, detected, created_at
            FROM deceptions
            WHERE timeline_id = ?
            ORDER BY id DESC
            LIMIT ?
            ''',
            (timeline_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def log_rumor_hop(
        self,
        timeline_id: str,
        day: int,
        phase: str,
        rumor_id: str,
        hop: int,
        from_id: str,
        to_id: str,
        room: str,
        origin_about_id: str,
        current_about_id: str,
        origin_text: str,
        heard_text: str,
        bunker_rations: int,
        bunker_water: int,
        scarcity_tier: str,
        speaker_stress: float,
        speaker_hunger: float,
        speaker_energy: float,
        listener_stress: float,
        stress_elevated: bool,
        chain_stress_elevated: bool,
        baseline_mutated: bool,
        stress_mutated: bool,
        fidelity: float,
        fact_fidelity: Optional[float] = None,
        tone_fidelity: Optional[float] = None,
        origin_tone: str = "cautious",
        current_tone: str = "cautious",
        blame_bend: str = "neutral",
        pre_council_window: bool = False,
        speaker_is_saboteur: bool = False,
        speaker_suspicion: float = 0.0,
        speaker_suspicion_bucket: str = "low",
        is_matched_seed: bool = False,
        seed_tag: str = "",
        events_per_hour: float = 0.0,
    ) -> None:
        any_mut = 1 if (baseline_mutated or stress_mutated) else 0
        ff = float(fidelity if fact_fidelity is None else fact_fidelity)
        tf = float(fidelity if tone_fidelity is None else tone_fidelity)
        ratio = round(tf / max(0.05, ff), 4)
        self.conn.execute(
            """
            INSERT INTO rumor_hops (
                timeline_id, day, phase, rumor_id, hop, from_id, to_id, room,
                origin_about_id, current_about_id, origin_text, heard_text,
                bunker_rations, bunker_water, scarcity_tier,
                speaker_stress, speaker_hunger, speaker_energy, listener_stress,
                stress_elevated, chain_stress_elevated,
                baseline_mutated, stress_mutated, any_mutated, fidelity,
                fact_fidelity, tone_fidelity, tone_to_fact_ratio,
                origin_tone, current_tone, blame_bend,
                pre_council_window, speaker_is_saboteur, speaker_suspicion,
                speaker_suspicion_bucket, is_matched_seed, seed_tag, events_per_hour,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                timeline_id, int(day), str(phase), str(rumor_id), int(hop),
                str(from_id), str(to_id), str(room),
                str(origin_about_id), str(current_about_id), str(origin_text), str(heard_text),
                int(bunker_rations), int(bunker_water), str(scarcity_tier),
                round(float(speaker_stress), 2), round(float(speaker_hunger), 2),
                round(float(speaker_energy), 2), round(float(listener_stress), 2),
                1 if stress_elevated else 0, 1 if chain_stress_elevated else 0,
                1 if baseline_mutated else 0, 1 if stress_mutated else 0,
                any_mut, round(float(fidelity), 4),
                round(ff, 4), round(tf, 4), ratio,
                str(origin_tone), str(current_tone), str(blame_bend),
                1 if pre_council_window else 0,
                1 if speaker_is_saboteur else 0,
                round(float(speaker_suspicion), 2),
                str(speaker_suspicion_bucket),
                1 if is_matched_seed else 0,
                str(seed_tag),
                round(float(events_per_hour), 2),
                time.time(),
            ),
        )
        self.conn.commit()

    def log_council_metric(
        self,
        timeline_id: str,
        day: int,
        phase: str,
        reason: str,
        suspect_id: str,
        suspect_name: str,
        verdict: str,
        votes_exile: int,
        votes_ban_suit: int,
        votes_acquit: int,
        bunker_rations: int,
        bunker_water: int,
        scarcity_tier: str,
        avg_stress: float,
        alive_count: int,
        discontent: float,
        hope: float,
    ) -> None:
        total_v = max(1, int(votes_exile) + int(votes_ban_suit) + int(votes_acquit))
        hostility = (int(votes_exile) + 0.5 * int(votes_ban_suit)) / total_v
        self.conn.execute(
            """
            INSERT INTO council_metrics (
                timeline_id, day, phase, reason, suspect_id, suspect_name, verdict,
                votes_exile, votes_ban_suit, votes_acquit, hostility_ratio,
                bunker_rations, bunker_water, scarcity_tier,
                avg_stress, alive_count, discontent, hope, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                timeline_id, int(day), str(phase), str(reason),
                str(suspect_id), str(suspect_name), str(verdict),
                int(votes_exile), int(votes_ban_suit), int(votes_acquit),
                round(hostility, 4), int(bunker_rations), int(bunker_water),
                str(scarcity_tier), round(float(avg_stress), 2),
                int(alive_count), round(float(discontent), 2), round(float(hope), 2),
                time.time(),
            ),
        )
        self.conn.commit()

    def export_rumor_hops(self, timeline_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if timeline_id:
            rows = self.conn.execute(
                "SELECT * FROM rumor_hops WHERE timeline_id = ? ORDER BY id ASC",
                (timeline_id,),
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM rumor_hops ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]

    def export_council_metrics(self, timeline_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if timeline_id:
            rows = self.conn.execute(
                "SELECT * FROM council_metrics WHERE timeline_id = ? ORDER BY id ASC",
                (timeline_id,),
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM council_metrics ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]

    def get_rumor_ecology_analytics(self, timeline_id: Optional[str] = None) -> Dict[str, Any]:
        hops = self.export_rumor_hops(timeline_id)
        councils = self.export_council_metrics(timeline_id)
        retellings = [h for h in hops if h["hop"] >= 1]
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
                return {
                    "n": 0,
                    "away_from_speaker_rate": None,
                    "toward_rival_rate": None,
                    "neutral_rate": None,
                }
            return {
                "n": n,
                "away_from_speaker_rate": round(sum(1 for x in items if x.get("blame_bend") == "away_from_speaker") / n, 4),
                "toward_rival_rate": round(sum(1 for x in items if x.get("blame_bend") == "toward_rival") / n, 4),
                "neutral_rate": round(sum(1 for x in items if x.get("blame_bend", "neutral") == "neutral") / n, 4),
            }

        by_scarcity = {}
        for t in tiers:
            t_items = [h for h in retellings if h["scarcity_tier"] == t]
            by_scarcity[t] = {
                "all": _agg(t_items),
                "calm_chain": _agg([h for h in t_items if not h["chain_stress_elevated"]]),
                "stressed_chain": _agg([h for h in t_items if h["chain_stress_elevated"]]),
            }

        by_hop = {}
        for hp in (1, 2, 3):
            if hp < 3:
                h_items = [h for h in retellings if h["hop"] == hp]
                key = f"hop_{hp}"
            else:
                h_items = [h for h in retellings if h["hop"] >= 3]
                key = "hop_3plus"
            by_hop[key] = {
                "all": _agg(h_items),
                "calm_chain": _agg([h for h in h_items if not h["chain_stress_elevated"]]),
                "stressed_chain": _agg([h for h in h_items if h["chain_stress_elevated"]]),
            }

        council_by_scarcity = {}
        for t in tiers:
            c_items = [c for c in councils if c["scarcity_tier"] == t]
            cn = len(c_items)
            council_by_scarcity[t] = {
                "n": cn,
                "avg_hostility": round(sum(c["hostility_ratio"] for c in c_items) / cn, 4) if cn else None,
                "exile_rate": round(sum(1 for c in c_items if c["verdict"] == "exile") / cn, 4) if cn else None,
            }

        calm_all = _agg([h for h in retellings if not h["chain_stress_elevated"]])
        stressed_all = _agg([h for h in retellings if h["chain_stress_elevated"]])
        hop3_calm = by_hop["hop_3plus"]["calm_chain"]["avg_fidelity"]
        hop3_stressed = by_hop["hop_3plus"]["stressed_chain"]["avg_fidelity"]
        divergence = None
        if hop3_calm is not None and hop3_stressed is not None:
            divergence = round(hop3_calm - hop3_stressed, 4)

        # v3.0 Motivated directional drift with equally-suspected loyalist control
        sab_all = [h for h in retellings if h.get("speaker_is_saboteur")]
        loy_all = [h for h in retellings if not h.get("speaker_is_saboteur")]
        by_suspicion_bucket = {}
        for bkt in ("low", "medium", "high"):
            b_items = [h for h in retellings if h.get("speaker_suspicion_bucket", "low") == bkt]
            by_suspicion_bucket[bkt] = {
                "saboteur": _bend_agg([h for h in b_items if h.get("speaker_is_saboteur")]),
                "equally_suspected_loyalist": _bend_agg([h for h in b_items if not h.get("speaker_is_saboteur")]),
            }

        pre_council_items = [h for h in retellings if h.get("pre_council_window")]
        non_pre_council_items = [h for h in retellings if not h.get("pre_council_window")]
        motivated_drift = {
            "saboteur_overall": _bend_agg(sab_all),
            "loyalist_overall": _bend_agg(loy_all),
            "by_suspicion_bucket": by_suspicion_bucket,
            "pre_council_window": {
                "saboteur": _bend_agg([h for h in pre_council_items if h.get("speaker_is_saboteur")]),
                "loyalist": _bend_agg([h for h in pre_council_items if not h.get("speaker_is_saboteur")]),
            },
            "non_pre_council_window": {
                "saboteur": _bend_agg([h for h in non_pre_council_items if h.get("speaker_is_saboteur")]),
                "loyalist": _bend_agg([h for h in non_pre_council_items if not h.get("speaker_is_saboteur")]),
            },
        }

        matched_retellings = [h for h in retellings if h.get("is_matched_seed")]
        matched_seed_by_scarcity = {
            t: _agg([h for h in matched_retellings if h["scarcity_tier"] == t])
            for t in tiers
        }

        return {
            "total_rumor_events": len(hops),
            "total_retellings": len(retellings),
            "total_matched_seed_retellings": len(matched_retellings),
            "total_councils": len(councils),
            "overall": _agg(retellings),
            "calm_chain_overall": calm_all,
            "stressed_chain_overall": stressed_all,
            "hop3_fidelity_divergence": divergence,
            "by_scarcity": by_scarcity,
            "by_hop": by_hop,
            "council_by_scarcity": council_by_scarcity,
            "motivated_drift": motivated_drift,
            "matched_seed_by_scarcity": matched_seed_by_scarcity,
        }
