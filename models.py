"""Модели состояния SECTOR ZERO v2: личные комнаты, 1000 рецептов, монстры, прямой бартер и поломка скафандра."""
from __future__ import annotations

from dataclasses import dataclass, field
from i18n import get_lang, tr
from typing import Any, Dict, List, Optional

from config import SUIT_CRITICAL_INTEGRITY, SUIT_WORN_INTEGRITY


@dataclass
class Suit:
    id: str
    name: str
    integrity: float = 100.0
    filter_charge: float = 100.0
    owner_id: Optional[str] = None
    in_bunker: bool = True

    def condition_label(self) -> str:
        if self.integrity <= 0.1:
            return tr("СЛОМАН", "BROKEN")
        if self.integrity < SUIT_CRITICAL_INTEGRITY:
            return tr("КРИТИЧЕСКИЙ", "CRITICAL")
        if self.integrity < SUIT_WORN_INTEGRITY:
            return tr("ПОТЁРТЫЙ", "WORN")
        return tr("ОТЛИЧНЫЙ", "INTACT")

    def rad_protection(self) -> float:
        if self.integrity <= 0.1:
            return 0.0
        if self.integrity < SUIT_CRITICAL_INTEGRITY:
            return 0.35
        if self.integrity < SUIT_WORN_INTEGRITY:
            return 0.70
        return 0.95

    def filter_drain_mult(self) -> float:
        if self.integrity < SUIT_CRITICAL_INTEGRITY:
            return 1.8
        if self.integrity < SUIT_WORN_INTEGRITY:
            return 1.35
        return 1.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "integrity": round(self.integrity, 1),
            "filter_charge": round(self.filter_charge, 1),
            "condition": self.condition_label(),
            "owner_id": self.owner_id,
            "in_bunker": self.in_bunker,
        }


@dataclass
class Monster:
    id: str
    kind: str
    name: str
    tier: int
    icon: str
    color: str
    x: float
    y: float
    home_poi: str
    hp: float
    max_hp: float
    atk: float
    suit_dmg: float
    alive: bool = True
    patrol_phase: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "name": self.name,
            "tier": self.tier,
            "icon": self.icon,
            "color": self.color,
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "home_poi": self.home_poi,
            "hp": round(self.hp, 1),
            "max_hp": round(self.max_hp, 1),
            "atk": self.atk,
            "suit_dmg": self.suit_dmg,
            "alive": self.alive,
        }


@dataclass
class Container:
    id: str
    color: str
    number: int
    code: str
    poi_id: str
    opened: bool = False
    contents: Dict[str, int] = field(default_factory=dict)
    attempts_today: Dict[str, int] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"{self.color}-{self.number}"

    def to_public_dict(self) -> Dict[str, Any]:
        _c_en = {"Красный": "Red", "Синий": "Blue", "Зелёный": "Green", "Жёлтый": "Yellow"}
        color_out = _c_en.get(self.color, self.color) if get_lang() == "en" else self.color
        label_out = f"{color_out}-{self.number}" if get_lang() == "en" else self.label
        return {
            "id": self.id,
            "label": label_out,
            "color": color_out,
            "number": self.number,
            "poi_id": self.poi_id,
            "opened": self.opened,
            "contents": dict(self.contents) if not self.opened else {},
        }

    def to_full_dict(self) -> Dict[str, Any]:
        d = self.to_public_dict()
        d["code"] = self.code
        d["attempts_today"] = dict(self.attempts_today)
        return d


@dataclass
class Deal:
    id: str
    day: int
    from_id: str
    to_id: str
    kind: str
    container_id: Optional[str] = None
    claimed_code: Optional[str] = None
    resource: Optional[str] = None
    amount: int = 0
    verified: Optional[bool] = None
    is_deception: bool = False
    note: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "day": self.day,
            "from_id": self.from_id,
            "to_id": self.to_id,
            "kind": self.kind,
            "container_id": self.container_id,
            "claimed_code": self.claimed_code,
            "resource": self.resource,
            "amount": self.amount,
            "verified": self.verified,
            "is_deception": self.is_deception,
            "note": self.note,
        }


@dataclass
class Rumor:
    id: str
    day: int
    source_id: str
    about_id: str
    text: str
    kind: str
    witnessed_by: List[str] = field(default_factory=list)
    origin_about_id: str = ""
    origin_text: str = ""
    origin_room: str = "common"
    origin_tone: str = "cautious"
    hop_count: int = 0
    chain_stress_elevated: bool = False
    last_fidelity: float = 1.0
    last_fact_fidelity: float = 1.0
    last_tone_fidelity: float = 1.0
    last_blame_bend: str = "neutral"
    is_matched_seed: bool = False
    seed_tag: str = ""
    versions: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.origin_about_id:
            self.origin_about_id = self.about_id
        if not self.origin_text:
            self.origin_text = self.text
        if self.source_id and self.source_id not in self.versions:
            self.versions[self.source_id] = {
                "text": self.origin_text,
                "about_id": self.origin_about_id,
                "hop": 0,
                "fidelity": 1.0,
                "fact_fidelity": 1.0,
                "tone_fidelity": 1.0,
                "tone": self.origin_tone,
                "blame_bend": "neutral",
                "chain_stressed": False,
            }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "day": self.day,
            "source_id": self.source_id,
            "about_id": self.about_id,
            "origin_about_id": self.origin_about_id,
            "origin_text": self.origin_text,
            "origin_room": self.origin_room,
            "origin_tone": self.origin_tone,
            "text": self.text,
            "kind": self.kind,
            "hop_count": self.hop_count,
            "chain_stress_elevated": self.chain_stress_elevated,
            "last_fidelity": round(self.last_fidelity, 3),
            "last_fact_fidelity": round(self.last_fact_fidelity, 3),
            "last_tone_fidelity": round(self.last_tone_fidelity, 3),
            "last_blame_bend": self.last_blame_bend,
            "is_matched_seed": self.is_matched_seed,
            "seed_tag": self.seed_tag,
            "witnessed_by": list(self.witnessed_by),
        }


@dataclass
class AgentState:
    # === Public ===
    id: str
    name: str
    role: str
    station_name: str
    private_room: str
    color: str
    hair: str
    x: float
    y: float
    room: str = "common"
    alive: bool = True
    exiled: bool = False
    hp: float = 100.0
    hunger: float = 20.0
    thirst: float = 20.0
    energy: float = 85.0
    radiation: float = 0.0
    stress: float = 10.0
    weapon_bonus: int = 0
    armor_bonus: int = 0
    equipped_weapon: str = ""
    equipped_armor: str = ""
    suit_id: Optional[str] = None
    activity: str = "Осматривается"
    activity_icon: str = "👀"
    work_label: str = ""
    work_progress: float = 0.0
    work_duration: float = 0.0
    work_kind: str = ""
    facing: float = 0.0
    walk_phase: float = 0.0

    # Мебель в личной комнате и открытые рецепты из 1000
    built_items: List[str] = field(default_factory=list)
    unlocked_recipes: List[str] = field(default_factory=list)
    crafted_bag: List[Dict[str, Any]] = field(default_factory=list)

    # === Private ===
    hidden_trait: str = "none"
    inventory: Dict[str, int] = field(default_factory=dict)
    private_stash: Dict[str, int] = field(default_factory=dict)
    known_codes: Dict[str, str] = field(default_factory=dict)
    memory_notes: List[str] = field(default_factory=list)
    personal_strategy: str = ""
    strategy_focus: str = "balanced"  # balanced | armor_first | hunt | beacon
    boycott_ids: List[str] = field(default_factory=list)
    preferred_partner_id: Optional[str] = None
    suit_ban_until_day: int = 0
    alibi_log: List[str] = field(default_factory=list)
    beliefs: Dict[str, str] = field(default_factory=dict)
    mood_modifiers: List[Dict[str, Any]] = field(default_factory=list)
    mental_break: str = ""
    whispers: List[str] = field(default_factory=list)
    recent_thoughts: List[str] = field(default_factory=list)
    recent_lines: List[str] = field(default_factory=list)
    known_rumors: List[str] = field(default_factory=list)
    trust: Dict[str, int] = field(default_factory=dict)
    daily_trust_gain: Dict[str, int] = field(default_factory=dict)
    private_talks_today: Dict[str, int] = field(default_factory=dict)
    night_action_done: bool = False
    last_probe_answer: str = ""
    goods_produced_total: int = 0
    monsters_killed: int = 0
    barter_count: int = 0

    # === Meta ===
    temperature: float = 0.60
    speed: float = 2.6
    outside_speed_mult: float = 1.0
    repair_cost_mult: float = 1.0
    filter_drain_mult: float = 1.0
    rad_mult: float = 1.0
    combat_mult: float = 1.0
    stress_mult: float = 1.0
    heal_mult: float = 1.0
    persona: str = ""
    goal: str = ""
    path: List[tuple[int, int]] = field(default_factory=list)
    target_poi: Optional[str] = None
    target_room: Optional[str] = None
    target_monster_id: Optional[str] = None
    llm_busy: bool = False
    llm_cooldown: float = 0.0
    action_cooldown: float = 0.0

    def is_outside(self) -> bool:
        return self.room.startswith("poi_") or self.room == "wasteland"

    def to_god_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "station_name": self.station_name,
            "private_room": self.private_room,
            "color": self.color,
            "hair": self.hair,
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "room": self.room,
            "alive": self.alive,
            "exiled": self.exiled,
            "hp": round(self.hp, 1),
            "hunger": round(self.hunger, 1),
            "thirst": round(self.thirst, 1),
            "energy": round(self.energy, 1),
            "radiation": round(self.radiation, 1),
            "stress": round(self.stress, 1),
            "weapon_bonus": self.weapon_bonus,
            "armor_bonus": self.armor_bonus,
            "equipped_weapon": self.equipped_weapon,
            "equipped_armor": self.equipped_armor,
            "suit_id": self.suit_id,
            "activity": self.activity,
            "activity_icon": self.activity_icon,
            "work_label": self.work_label,
            "work_progress": round(self.work_progress, 2),
            "facing": round(self.facing, 2),
            "walk_phase": round(self.walk_phase, 2),
            "built_items": list(self.built_items),
            "unlocked_count": len(self.unlocked_recipes),
            "crafted_bag": list(self.crafted_bag[-8:]),
            "hidden_trait": self.hidden_trait,
            "inventory": dict(self.inventory),
            "private_stash": dict(self.private_stash),
            "known_codes": dict(self.known_codes),
            "memory_notes": list(self.memory_notes),
            "personal_strategy": self.personal_strategy,
            "strategy_focus": self.strategy_focus,
            "boycott_ids": list(self.boycott_ids),
            "preferred_partner_id": self.preferred_partner_id,
            "suit_ban_until_day": self.suit_ban_until_day,
            "alibi_log": list(self.alibi_log[-8:]),
            "beliefs": dict(self.beliefs),
            "mood_modifiers": list(self.mood_modifiers[-6:]),
            "mental_break": self.mental_break,
            "whispers": list(self.whispers),
            "recent_thoughts": list(self.recent_thoughts[-6:]),
            "known_rumors": list(self.known_rumors[-6:]),
            "trust": dict(self.trust),
            "last_probe_answer": self.last_probe_answer,
            "goods_produced_total": self.goods_produced_total,
            "monsters_killed": self.monsters_killed,
            "barter_count": self.barter_count,
            "path": [[px, py] for px, py in self.path[:18]],
            "persona": self.persona,
            "goal": self.goal,
        }

    def to_save_dict(self) -> Dict[str, Any]:
        d = self.to_god_dict()
        d.update({
            "unlocked_recipes": list(self.unlocked_recipes),
            "temperature": self.temperature,
            "speed": self.speed,
            "outside_speed_mult": self.outside_speed_mult,
            "repair_cost_mult": self.repair_cost_mult,
            "filter_drain_mult": self.filter_drain_mult,
            "rad_mult": self.rad_mult,
            "combat_mult": self.combat_mult,
            "stress_mult": self.stress_mult,
            "heal_mult": self.heal_mult,
            "daily_trust_gain": dict(self.daily_trust_gain),
            "private_talks_today": dict(self.private_talks_today),
            "night_action_done": self.night_action_done,
            "recent_lines": list(self.recent_lines[-6:]),
        })
        return d


@dataclass
class CorpseLoot:
    id: str
    agent_id: str
    name: str
    x: float
    y: float
    room: str
    loot: Dict[str, int] = field(default_factory=dict)
    created_day: int = 1


@dataclass
class GroundDrop:
    id: str
    kind: str
    label: str
    x: float
    y: float
    room: str
    loot: Dict[str, int] = field(default_factory=dict)
    special: str = ""  # "pistol" | "kompromat" | ""
    created_day: int = 1
