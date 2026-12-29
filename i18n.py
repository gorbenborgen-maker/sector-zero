"""Билингвальный модуль локализации SECTOR ZERO (RU / EN)."""
from __future__ import annotations

import os

_CURRENT_LANG: str = "en" if os.getenv("SZ_LANG", "ru").strip().lower().startswith("en") else "ru"


def get_lang() -> str:
    return _CURRENT_LANG


def set_lang(lang: str) -> str:
    global _CURRENT_LANG
    val = (lang or "ru").strip().lower()
    _CURRENT_LANG = "en" if val.startswith("en") else "ru"
    os.environ["SZ_LANG"] = _CURRENT_LANG
    return _CURRENT_LANG


def tr(ru_text: str, en_text: str) -> str:
    return en_text if _CURRENT_LANG == "en" else ru_text
