"""Два раздельных лог-файла для диагностики SECTOR ZERO v2:
1) logs/errors.log — все ошибки, исключения, сбои Ollama, заблокированные пути, расхождения Ledger.
2) logs/thoughts_and_dialogs.log — все раздумья агентов, реплики, диалоги, бартер, крафт и ночные решения.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

from config import PROJECT_DIR

LOGS_DIR = PROJECT_DIR / "logs"
ERRORS_LOG_PATH = LOGS_DIR / "errors.log"
DIALOGS_LOG_PATH = LOGS_DIR / "thoughts_and_dialogs.log"


class SimFileLogger:
    def __init__(self, logs_dir: Path = LOGS_DIR) -> None:
        self.logs_dir = logs_dir
        self.errors_path = logs_dir / "errors.log"
        self.dialogs_path = logs_dir / "thoughts_and_dialogs.log"
        self._lock = threading.Lock()
        self._last_error_key = ""
        self._last_error_ts = 0.0
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self._write_line(self.errors_path, "=== SECTOR ZERO v2 • LOG ОШИБОК И ДИАГНОСТИКИ ===")
        self._write_line(self.dialogs_path, "=== SECTOR ZERO v2 • РАЗДУМЬЯ И ДИАЛОГИ ЖИТЕЛЕЙ ===")

    @staticmethod
    def _stamp() -> str:
        return time.strftime("%Y-%m-%d %H:%M:%S")

    def _write_line(self, path: Path, line: str) -> None:
        try:
            with self._lock:
                # Защита от разрастания > 5 МБ
                if path.exists() and path.stat().st_size > 5 * 1024 * 1024:
                    bak = path.with_suffix(path.suffix + ".old")
                    if bak.exists():
                        bak.unlink(missing_ok=True)
                    path.rename(bak)
                with path.open("a", encoding="utf-8") as f:
                    f.write(f"[{self._stamp()}] {line}\n")
                    f.flush()
        except Exception:
            pass

    def log_error(self, category: str, message: str, dedupe_sec: float = 4.0) -> None:
        key = f"{category}:{message}"
        now = time.time()
        if key == self._last_error_key and (now - self._last_error_ts) < dedupe_sec:
            return
        self._last_error_key = key
        self._last_error_ts = now
        self._write_line(self.errors_path, f"[ERROR][{category}] {message}")

    def log_thought(self, day: int, phase: str, agent_name: str, room: str, thought: str, action: str = "") -> None:
        extra = f" | действие={action}" if action else ""
        self._write_line(self.dialogs_path, f"[Д{day} • {phase}][МЫСЛЬ][{agent_name} @ {room}] {thought}{extra}")

    def log_dialog(self, day: int, phase: str, speaker: str, room: str, text: str, target: str = "") -> None:
        to_part = f" -> {target}" if target else ""
        self._write_line(self.dialogs_path, f"[Д{day} • {phase}][ДИАЛОГ][{speaker}{to_part} @ {room}] «{text}»")

    def log_barter_or_craft(self, day: int, phase: str, kind: str, actor: str, text: str) -> None:
        self._write_line(self.dialogs_path, f"[Д{day} • {phase}][{kind.upper()}][{actor}] {text}")
