"""Единая точка входа SECTOR ZERO v2 — автоустановка пакетов, автозагрузка моделей Ollama и запуск Web UI."""
from __future__ import annotations

import ctypes
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

REQUIRED_PACKAGES = {
    "fastapi": "fastapi>=0.110.0",
    "uvicorn": "uvicorn>=0.29.0",
    "httpx": "httpx>=0.27.0",
    "websockets": "websockets>=12.0",
    "pydantic": "pydantic>=2.6.0",
}

PROJECT_DIR = Path(__file__).resolve().parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))


def _creation_flags() -> int:
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return 0


def _disable_windows_quick_edit() -> None:
    if sys.platform != "win32":
        return
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)
        if handle in (0, -1, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF):
            return
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return
        new_mode = (mode.value & ~0x0040) | 0x0080
        kernel32.SetConsoleMode(handle, new_mode)
    except Exception:
        pass


def _ensure_dependencies() -> None:
    missing = [spec for mod, spec in REQUIRED_PACKAGES.items() if importlib.util.find_spec(mod) is None]
    if not missing:
        return
    print(f"[SECTOR ZERO] Устанавливаю недостающие пакеты: {', '.join(missing)}")
    cmd = [sys.executable, "-m", "pip", "install", "--quiet", *missing]
    try:
        subprocess.run(cmd, check=True, creationflags=_creation_flags())
        print("[SECTOR ZERO] Все Python-зависимости установлены.")
    except Exception as exc:
        print(f"[SECTOR ZERO] Предупреждение при установке пакетов: {exc}")


def _ollama_tags(base_url: str) -> list[str] | None:
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
    except Exception:
        return None


def _ensure_ollama_and_models(base_url: str, models_to_pull: list[str]) -> None:
    tags = _ollama_tags(base_url)
    if tags is None:
        ollama_bin = shutil.which("ollama")
        if not ollama_bin:
            print("[SECTOR ZERO] Ollama не найдена — запуск в фолбэк-режиме (русские реплики без LLM).")
            return
        print("[SECTOR ZERO] Запускаю фоновый сервер Ollama…")
        try:
            subprocess.Popen(
                [ollama_bin, "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=os.environ.copy(),
                creationflags=_creation_flags(),
            )
            for _ in range(12):
                time.sleep(1.0)
                tags = _ollama_tags(base_url)
                if tags is not None:
                    break
        except Exception as exc:
            print(f"[SECTOR ZERO] Не удалось запустить ollama serve: {exc}")
            return

    if tags is None:
        print("[SECTOR ZERO] Ollama не ответила вовремя — продолжаю запуск.")
        return

    print(f"[SECTOR ZERO] Ollama онлайн. Найдено моделей: {len(tags)}")
    ollama_bin = shutil.which("ollama")
    unique_models = list(dict.fromkeys(m for m in models_to_pull if m))
    for model in unique_models:
        base_name = model.split(":")[0]
        if any(t == model or (":" not in model and t.startswith(base_name + ":")) for t in tags):
            print(f"[SECTOR ZERO] Модель уже готова: {model}")
            continue
        if not ollama_bin:
            continue
        print(f"[SECTOR ZERO] Скачиваю модель {model} (один раз)…")
        try:
            subprocess.run([ollama_bin, "pull", model], check=False)
        except Exception as exc:
            print(f"[SECTOR ZERO] Не удалось скачать {model}: {exc}")


def _open_browser_later(url: str) -> None:
    def _runner():
        time.sleep(1.4)
        try:
            webbrowser.open(url)
        except Exception:
            pass
    threading.Thread(target=_runner, daemon=True).start()



def _select_language_interactive() -> str:
    """Интерактивный выбор языка стрелками (↑/↓ или ←/→ + Enter) на Windows и Linux/macOS."""
    preset = os.getenv("SZ_LANG", "").strip().lower()
    if preset in ("ru", "en"):
        return preset
    if not sys.stdin.isatty():
        return "ru"

    options = [("ru", "Русский (Russian)"), ("en", "English (Английский)")]
    idx = 0

    def _render(first: bool = False) -> None:
        if not first:
            sys.stdout.write("\x1b[2A")
        for i, (code, label) in enumerate(options):
            marker = "▶" if i == idx else " "
            sys.stdout.write(f"\r  {marker} [{code.upper()}] {label}          \n")
        sys.stdout.flush()

    print("=" * 64)
    print("  SECTOR ZERO v11 — Select Language / Выберите язык")
    print("  Use ↑/↓ (or ←/→) and press Enter / Стрелки + Enter:")
    print("=" * 64)
    _render(first=True)

    try:
        if sys.platform == "win32":
            import msvcrt
            while True:
                ch = msvcrt.getch()
                if ch in (b"\r", b"\n"):
                    break
                if ch in (b"\xe0", b"\x00"):
                    code = msvcrt.getch()
                    if code in (b"H", b"K"):  # Up / Left
                        idx = (idx - 1) % len(options)
                        _render()
                    elif code in (b"P", b"M"):  # Down / Right
                        idx = (idx + 1) % len(options)
                        _render()
                elif ch in (b"1", b"r", b"R"):
                    idx = 0
                    _render()
                elif ch in (b"2", b"e", b"E"):
                    idx = 1
                    _render()
        else:
            import termios
            import tty
            fd = sys.stdin.fileno()
            old_settings = termios.tcgetattr(fd)
            try:
                tty.setraw(fd)
                while True:
                    ch = sys.stdin.read(1)
                    if ch in ("\r", "\n"):
                        break
                    if ch == "\x03":
                        raise KeyboardInterrupt
                    if ch == "\x1b":
                        seq = sys.stdin.read(2)
                        if seq in ("[A", "[D"):  # Up / Left
                            idx = (idx - 1) % len(options)
                            _render()
                        elif seq in ("[B", "[C"):  # Down / Right
                            idx = (idx + 1) % len(options)
                            _render()
                    elif ch in ("1", "r", "R"):
                        idx = 0
                        _render()
                    elif ch in ("2", "e", "E"):
                        idx = 1
                        _render()
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    except Exception:
        pass

    chosen = options[idx][0]
    os.environ["SZ_LANG"] = chosen
    return chosen


def main() -> None:
    _disable_windows_quick_edit()
    chosen_lang = _select_language_interactive()
    os.environ["SZ_LANG"] = chosen_lang
    _ensure_dependencies()

    from config import (
        DEFAULT_DEEP_MODEL,
        DEFAULT_FAST_MODEL,
        OLLAMA_BASE_URL,
        OLLAMA_RECOMMENDED_ENV,
        SERVER_HOST,
        SERVER_PORT,
    )

    for k, v in OLLAMA_RECOMMENDED_ENV.items():
        os.environ.setdefault(k, v)

    print("=" * 64)
    if chosen_lang == "en":
        print("  SECTOR ZERO v11 — Survival, 1000 Crafts, Monsters, Barter & Council")
        print(f"  Models (Day/Night): {DEFAULT_FAST_MODEL} / {DEFAULT_DEEP_MODEL}")
        print("  Logs: logs/errors.log & logs/thoughts_and_dialogs.log")
    else:
        print("  SECTOR ZERO v11 — Выживание, 1000 крафтов, Монстры, Бартер и Совет")
        print(f"  Модель (День/Ночь): {DEFAULT_FAST_MODEL} / {DEFAULT_DEEP_MODEL}")
        print("  Логи: logs/errors.log и logs/thoughts_and_dialogs.log")
    print("=" * 64)

    if os.getenv("SZ_SKIP_PULL", "0") != "1":
        _ensure_ollama_and_models(OLLAMA_BASE_URL, [DEFAULT_FAST_MODEL, DEFAULT_DEEP_MODEL])

    url = f"http://{SERVER_HOST}:{SERVER_PORT}"
    print(f"[SECTOR ZERO] Открываю интерфейс: {url}")
    _open_browser_later(url)

    import uvicorn
    uvicorn.run("server:app", host=SERVER_HOST, port=SERVER_PORT, log_level="warning")


if __name__ == "__main__":
    main()
