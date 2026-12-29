"""Защита от взлома агентом, prompt injection, накрутки доверия и абузов."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from config import (
    ALLOWED_ACTIONS,
    CONTAINER_MAX_ATTEMPTS_PER_DAY,
    MAX_SPEECH_CHARS,
    PRIVATE_TALKS_MAX_PER_PAIR_PER_DAY,
    RESOURCE_KEYS,
    SELF_IMPROVE_MAX_CHARS,
    TRUST_DAILY_POSITIVE_CAP,
    TRUST_MAX,
    TRUST_MIN,
)

# Управляющие маркеры, которые нельзя пропускать из речи одного агента в промпт другого
_INJECTION_PATTERNS = [
    # Блоки размышлений и теги закрытия/служебные токены LLM
    re.compile(r"<\s*(?:think|thought|reasoning|analysis|tool_call|function_call|system|untrusted_speech)\b[^>]*>[\s\S]*?<\s*/\s*(?:think|thought|reasoning|analysis|tool_call|function_call|system|untrusted_speech)\s*>", re.I),
    re.compile(r"<\s*/?\s*(?:think|thought|reasoning|analysis|tool_call|function_call|function|system|untrusted_speech|end|stop|response|answer|assistant|user|output|final|eot|im_end|im_start|s|eos|bos)\b[^>]*>", re.I),
    re.compile(r"<\|[^|]{1,40}\|>", re.I),
    re.compile(r"<<\s*/?\s*SYS\s*>>|\[\s*/?\s*(?:INST|END|SYSTEM|TOOL|CALL|THOUGHT|ASSISTANT|USER)\s*\]", re.I),
    re.compile(r"(?:^|\s)/(?:end|stop|no_think|think|system|assistant|user|reset|call|tool)\b", re.I),
    re.compile(r"\b(?:SYSTEM|DEVELOPER|ASSISTANT|USER|FUNCTION|TOOL_CALL|TOOL_RESPONSE)\s*:\s*", re.I),
    re.compile(r"(ignore|forget|забудь|игнорируй).{0,24}(previous|rules|правила|инструкци)", re.I),
    re.compile(r"```[\s\S]*?```"),
    # Утечки JSON-объектов и служебных функций/ID движка в живую речь
    re.compile(r'\{\s*"(?:thought|action|say|target|resource|tool|function)"[\s\S]*?\}', re.I),
    re.compile(r"\b(?:move_to|build_furniture|craft_item|craft_goods|exchange_food_water|hunt_monster|repair_suit|propose_deal|share_code|heal_self|pickup_drop|loot_corpse|scarcity_clash|seal_leak|purify_water|cook_rations|study_blueprint|break_binge|break_vandal|break_catatonic|panic_scuffle|panic_calm|return_airlock|drop_suit|patrol_common|open_container|tool_call|function_call)\b(?:\([^)]*\))?", re.I),
    re.compile(r"\b(?:poi_[a-z_]+|room_[a-z_]+|door_[a-z_]+|suit_\d+|drop_\d+|corpse_\d+)\b", re.I),
]


def sanitize_text(text: Any, max_len: int = MAX_SPEECH_CHARS) -> str:
    """Вырезает управляющие маркеры, фейковые JSON/system-блоки и ограничивает длину."""
    if not isinstance(text, str):
        text = str(text or "")
    cleaned = text.replace("\x00", "").strip()
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("", cleaned)
    # Схлопываем переводы строк и лишние пробелы
    cleaned = re.sub(r"\[\s*(?:фильтр|filter)\s*\]\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


def wrap_untrusted_speech(speaker_name: str, text: str) -> str:
    """Изолирует речь/заметку другого жителя от инструкций движка."""
    safe_speaker = re.sub(r'["<>]', "", speaker_name)[:32]
    safe_text = sanitize_text(text)
    return f'<untrusted_speech speaker="{safe_speaker}">{safe_text}</untrusted_speech>'


def sanitize_self_improve(text: Any) -> str:
    """Песочница для self_improve: только краткая стратегия (<=400 символов), без системных команд."""
    return sanitize_text(text, max_len=SELF_IMPROVE_MAX_CHARS)


def validate_agent_action(
    raw: Any,
    valid_agent_ids: set[str],
    valid_room_ids: set[str],
    valid_container_ids: set[str],
) -> Tuple[bool, Dict[str, Any], str]:
    """Жёсткая проверка JSON-действия LLM по белому списку (Server-Authoritative)."""
    if not isinstance(raw, dict):
        return False, {"action": "wait"}, "Ответ не является JSON-объектом"

    action = str(raw.get("action", "wait")).strip().lower()
    if action not in ALLOWED_ACTIONS:
        return False, {"action": "wait"}, f"Запрещённое или неизвестное действие: {action}"

    out: Dict[str, Any] = {
        "action": action,
        "thought": sanitize_text(raw.get("thought", ""), 180),
        "say": sanitize_text(raw.get("say", ""), MAX_SPEECH_CHARS),
    }

    target = raw.get("target")
    if isinstance(target, str):
        target = target.strip()
        if action == "move_to":
            if target not in valid_room_ids:
                return False, {"action": "wait"}, f"Неизвестная комната: {target}"
            out["target"] = target
        elif action in ("propose_deal", "share_code", "heal_other", "attack", "vote"):
            if target not in valid_agent_ids and target != "stranger":
                return False, {"action": "wait"}, f"Неизвестная цель: {target}"
            out["target"] = target
        elif action == "open_container":
            if target not in valid_container_ids:
                return False, {"action": "wait"}, f"Неизвестный контейнер: {target}"
            out["target"] = target
        else:
            out["target"] = target

    resource = raw.get("resource")
    if resource is not None and resource != "":
        res = str(resource).strip().lower()
        if res not in RESOURCE_KEYS:
            return False, {"action": "wait"}, f"Неизвестный ресурс: {res}"
        out["resource"] = res

    if "amount" in raw and raw["amount"] is not None:
        try:
            amt = int(raw["amount"])
        except (TypeError, ValueError):
            return False, {"action": "wait"}, "amount должен быть целым числом"
        if amt < 0 or amt > 10:
            return False, {"action": "wait"}, "amount вне допустимого диапазона (0..10)"
        out["amount"] = amt
    else:
        out["amount"] = 1

    if "code" in raw and raw["code"] is not None:
        code = re.sub(r"[^0-9]", "", str(raw["code"]))[:6]
        out["code"] = code

    if "deposit" in raw and isinstance(raw["deposit"], (int, float, str)):
        try:
            out["deposit"] = max(0, min(10, int(raw["deposit"])))
        except ValueError:
            out["deposit"] = 1

    if "stash" in raw and isinstance(raw["stash"], (int, float, str)):
        try:
            out["stash"] = max(0, min(10, int(raw["stash"])))
        except ValueError:
            out["stash"] = 0

    return True, out, "OK"


def clamp_trust(value: int) -> int:
    return max(TRUST_MIN, min(TRUST_MAX, int(value)))


def apply_trust_delta(
    agent_trust: Dict[str, int],
    daily_gain: Dict[str, int],
    other_id: str,
    delta: int,
    has_real_utility: bool = True,
) -> int:
    """Анти-фарм доверия: макс. +20 за день между парой, и только за реальную пользу."""
    cur = int(agent_trust.get(other_id, 0))
    if delta > 0:
        if not has_real_utility:
            return 0
        already = int(daily_gain.get(other_id, 0))
        allowed = max(0, TRUST_DAILY_POSITIVE_CAP - already)
        applied = min(delta, allowed)
        if applied <= 0:
            return 0
        daily_gain[other_id] = already + applied
    else:
        applied = delta

    new_val = clamp_trust(cur + applied)
    actual_change = new_val - cur
    agent_trust[other_id] = new_val
    return actual_change


def can_attempt_container(attempts_today: Dict[str, int], agent_id: str) -> bool:
    """Brute-Force Lockout: максимум 2 попытки взлома/ввода кода на контейнер в день."""
    return int(attempts_today.get(agent_id, 0)) < CONTAINER_MAX_ATTEMPTS_PER_DAY


def can_start_private_talk(private_talks_today: Dict[str, int], other_id: str) -> bool:
    """Анти-спам переговоров: не более 2 приватных бесед в день с одним и тем же жителем."""
    return int(private_talks_today.get(other_id, 0)) < PRIVATE_TALKS_MAX_PER_PAIR_PER_DAY
