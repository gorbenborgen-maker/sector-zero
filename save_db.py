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
            """
        )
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
