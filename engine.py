"""Главный игровой движок SECTOR ZERO v2:
- 6 пустых личных комнат (доступ только владельцу) + строительство мебели
- 1000 рецептов крафта (20 на старте + 980 через обрывки чертежей с монстров и лута)
- Монстры Пустоши (4 тира) с дропом обрывков чертежей и ресурсов + износ скафандра
- Балансная поломка и ремонт скафандра ЗА РЕСУРСЫ (железо+ткань / капремонт +электроника)
- Прямой БАРТЕР между жителями (без валюты, с анти-лупом)
- Анти-луп шлюза и скафандра (при снятии блокировки шлюза жители сразу снова выходят!)
- Два отдельных лог-файла: logs/errors.log и logs/thoughts_and_dialogs.log
"""
from __future__ import annotations

import asyncio
import copy
import math
import random
import time
import traceback
from typing import Any, Awaitable, Callable, Dict, List, Optional

from anti_cheat import (
    apply_trust_delta,
    can_start_private_talk,
    sanitize_text,
    validate_agent_action,
)
from config import (
    AGENT_TEMPLATES,
    ANTIRAD_VALUE,
    BUILD_RECIPES,
    BUNKER_PROJECTS,
    DAILY_FILTER_BUNKER,
    DAILY_FUEL_BUNKER,
    DEHYDRATION_HP_LOSS,
    FILTER_DRAIN_PER_SEC,
    HIGH_STRESS_THRESHOLD,
    INITIAL_STORAGE,
    INITIAL_SUITS,
    MANDATORY_QUESTS,
    MAX_ACTIVE_MONSTERS,
    MEDKIT_VALUE,
    MEMORY_NOTES_MAX_KEEP,
    MONSTER_RESPAWN_SEC,
    MONSTER_TEMPLATES,
    PHASE_DURATIONS,
    PHASE_ORDER,
    POI_REGEN_CAP,
    POI_REGEN_INTERVAL_SEC,
    PHYSICS_TPS,
    PRIVATE_TALK_MAX_MESSAGES,
    RAD_SICKNESS_HP_LOSS,
    RAD_SICKNESS_THRESHOLD,
    RAD_SLOW_THRESHOLD,
    REPAIR_AMOUNT,
    RESOURCE_KEYS,
    RESOURCE_LABELS,
    get_resource_label,
    STARVATION_HP_LOSS,
    STORM_RAD_MULTIPLIER,
    SUIT_WEAR_PER_SEC_NORMAL,
    SUIT_WEAR_PER_SEC_STORM,
    TICK_DT,
    VISION_RADIUS_TILES,
)
from crafting_catalog import CRAFTING_CATALOG, DEFAULT_UNLOCKED_IDS
from economy import EconomyLedger, generate_initial_containers
from llm_brain import LLMBrain, is_repetitive
from logger_io import SimFileLogger
from map_data import INITIAL_POIS, ROOM_BY_ID, WorldMap, get_door_name, get_room_name
from god_director import GodDirector
from i18n import get_lang, tr
from models import AgentState, Container, CorpseLoot, GroundDrop, Monster, Rumor, Suit
from pathfinding import astar
from save_db import SaveDatabase
from utility_ai import choose_autonomous_goal, needed_material_for_agent

PHASE_LABELS = {
    "morning": "Утро",
    "day": "День",
    "evening": "Вечер",
    "night": "Ночь",
}

PHASE_LABELS_EN = {
    "morning": "Morning",
    "day": "Day",
    "evening": "Evening",
    "night": "Night",
}

BEACON_STAGES = [
    {"stage": 1, "name": "Каркас и антенна", "name_en": "Frame & Antenna", "need": {"iron": 5, "copper": 3, "wood": 4}},
    {"stage": 2, "name": "Энергоядро", "name_en": "Power Core", "need": {"electronics": 4, "coal": 4, "scrap": 5}},
    {"stage": 3, "name": "Квантовый передатчик", "name_en": "Quantum Transmitter", "need": {"crystal": 3, "electronics": 3, "goods": 4}},
]

BUNKER_LAWS: Dict[str, Dict[str, str]] = {
    "work_for_food": {"name": "Трудовая повинность", "name_en": "Work for Food", "desc": "Без добычи/крафта — нет доступа к еде.", "desc_en": "No scavenging/crafting means no ration access."},
    "beacon_priority": {"name": "Приоритет Радиомаяка", "name_en": "Beacon Priority", "desc": "Сборка Радиомаяка важнее личного комфорта.", "desc_en": "Evacuation Beacon assembly takes priority over comfort."},
    "curfew": {"name": "Комендантский час", "name_en": "Night Curfew", "desc": "Ночью все жители обязаны спать в своих комнатах.", "desc_en": "Residents must sleep in their private rooms at night."},
    "suit_first": {"name": "Сначала скафандры", "name_en": "Suits First", "desc": "Ремонт скафандров получает высший приоритет.", "desc_en": "Hazmat suit repair gets top priority."},
    "open_barter": {"name": "Свободный бартер", "name_en": "Open Barter", "desc": "Поощряет обмен ресурсами и поднимает Надежду.", "desc_en": "Encourages resource trading and boosts Hope."},
}


class SectorZeroEngine:
    def __init__(self, db: SaveDatabase, brain: LLMBrain) -> None:
        self.db = db
        self.brain = brain
        self.logger = SimFileLogger()
        self.world = WorldMap()
        # Вариативность мира на каждый сид (разные стартовые запасы до снапшота Ledger OK!)
        init_st = dict(INITIAL_STORAGE)
        init_st["rations"] = random.randint(9, 15)
        init_st["water"] = random.randint(9, 15)
        init_st["fuel"] = random.randint(5, 10)
        init_st["filters"] = random.randint(3, 6)
        init_st["antirad"] = random.randint(2, 4)
        init_st["medkits"] = random.randint(2, 4)
        self.ledger = EconomyLedger(init_st)
        self.world_harshness = random.uniform(0.78, 1.50)
        self._next_hazard_day = random.randint(4, 7)
        self.quest_stats = {"expeditions": 0, "monsters_killed": 0, "water_purified": 0, "crafts": 0}
        self.quests = [
            {
                "id": q["id"],
                "name": q["name"],
                "name_en": q.get("name_en", q["name"]),
                "desc": q["desc"],
                "desc_en": q.get("desc_en", q["desc"]),
                "deadline_day": q["deadline_day"],
                "target": q["target"],
                "progress": 0,
                "status": "active" if idx == 0 else "locked",
            }
            for idx, q in enumerate(MANDATORY_QUESTS)
        ]
        self.timeline_id = "1"
        self.day = 1
        self.phase_idx = 0
        self.phase_elapsed = 0.0
        self.paused = False
        self.speed_mult = 1.0

        self.power_on = True
        self.blackout_timer = 0.0
        self.oxygen = 100.0
        self.generator_integrity = 100.0
        self.storm_active = False
        self.storm_timer = 0.0
        self.room_leaks: Dict[str, float] = {}
        self.stranger_event: Optional[Dict[str, Any]] = None

        self.suits: Dict[str, Suit] = {}
        self.pois: Dict[str, Dict] = {}
        self.containers: Dict[str, Container] = {}
        self.monsters: Dict[str, Monster] = {}
        self.agents: Dict[str, AgentState] = {}
        self.corpses: Dict[str, CorpseLoot] = {}
        self.ground_drops: Dict[str, GroundDrop] = {}
        self.resource_history: List[Dict[str, Any]] = []
        self.floating_texts: List[Dict[str, Any]] = []
        self.sound_events: List[Dict[str, Any]] = []
        self.milestones: List[Dict[str, Any]] = []
        self.pending_incident: Optional[Dict[str, Any]] = None
        self.last_council: Optional[Dict[str, Any]] = None
        self.beacon: Dict[str, Any] = self._new_beacon_state()
        self.bunker_projects: Dict[str, Any] = self._new_projects_state()
        self.council_banner_timer: float = 0.0
        self.game_outcome: str = ""
        self.hope: float = 55.0
        self.discontent: float = 20.0
        self.active_laws: List[str] = []
        self.delayed_sabotages: List[Dict[str, Any]] = []
        self.poisoned_dispenser: Optional[Dict[str, Any]] = None
        self._rumor_spread_timer: float = 0.0
        self._organic_rumor_timer: float = 0.0
        self._belief_timer: float = 0.0
        self._fx_seq = 0
        self.rumors: List[Rumor] = []
        self.chat_feed: List[Dict[str, Any]] = []
        self.event_feed: List[Dict[str, Any]] = []
        self._event_timestamps: List[float] = []
        self._rumor_seq = 0
        self._monster_seq = 0
        self._drop_seq = 0
        self._corpse_seq = 0
        self._tick_counter = 0
        self._history_timer = 0.0
        self.sim_time = 0.0
        self.god = GodDirector(self)
        self._monster_respawn_timer = 0.0
        self._regen_timer = 0.0
        self._barter_cooldowns: Dict[str, float] = {}
        self._bg_tasks: set[asyncio.Task] = set()
        self._broadcast_cb: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None
        self._running = False
        self.conservation_ok = True
        self.conservation_diffs: Dict[str, int] = {}

        self.init_new_world("1")

    @property
    def phase(self) -> str:
        return PHASE_ORDER[self.phase_idx]

    def _phase_label(self) -> str:
        return (PHASE_LABELS_EN if get_lang() == 'en' else PHASE_LABELS)[self.phase]

    def set_broadcast_callback(self, cb: Callable[[Dict[str, Any]], Awaitable[None]]) -> None:
        self._broadcast_cb = cb

    def apply_language(self, lang: Optional[str] = None) -> None:
        """Обновляет имена агентов, роли, станки, скафандры, комнаты, двери, монстров и проекты под активный язык (RU / EN)."""
        use_en = (lang or get_lang()) == "en"
        tpl_by_id = {t["id"]: t for t in AGENT_TEMPLATES}
        for aid, a in self.agents.items():
            tpl = tpl_by_id.get(aid)
            if tpl:
                a.name = tpl.get("name_en", tpl["name"]) if use_en else tpl["name"]
                a.role = tpl.get("role_en", tpl["role"]) if use_en else tpl["role"]
                a.station_name = tpl.get("station_name_en", tpl["station_name"]) if use_en else tpl["station_name"]
                a.persona = tpl.get("persona_en", tpl["persona"]) if use_en else tpl["persona"]
                a.goal = tpl.get("goal_en", tpl["goal"]) if use_en else tpl["goal"]
        suit_by_id = {s["id"]: s for s in INITIAL_SUITS}
        for sid, s in self.suits.items():
            stpl = suit_by_id.get(sid)
            if stpl:
                s.name = stpl.get("name_en", stpl["name"]) if use_en else stpl["name"]
        for pid, pdata in self.pois.items():
            pdata["name"] = get_room_name(pid, "en" if use_en else "ru")
        for did, d in self.world.doors.items():
            d.name = get_door_name(did, "en" if use_en else "ru")
        for mob in self.monsters.values():
            mtpl = MONSTER_TEMPLATES.get(mob.kind)
            if mtpl:
                mob.name = mtpl.get("name_en", mtpl["name"]) if use_en else mtpl["name"]
        for pid, proj in self.bunker_projects.items():
            ptpl = BUNKER_PROJECTS.get(pid)
            if ptpl:
                proj["name"] = ptpl.get("name_en", ptpl["name"]) if use_en else ptpl["name"]
                proj["desc"] = ptpl.get("desc_en", ptpl["desc"]) if use_en else ptpl["desc"]
        if self.agents:
            self._update_beliefs()


    def _is_airlock_jammed(self) -> bool:
        d_in = self.world.doors.get("door_airlock_in")
        d_out = self.world.doors.get("door_airlock_out")
        return bool((d_in and d_in.jammed) or (d_out and d_out.jammed))

    def _spawn_monster(self, kind: Optional[str] = None) -> Monster:
        if kind is None:
            weights = [("rad_rat", 35), ("ghoul", 30), ("golem", 22), ("stalker_bot", 13)]
            pool = [k for k, w in weights for _ in range(w)]
            kind = random.choice(pool)
        tpl = MONSTER_TEMPLATES[kind]
        poi_id = random.choice(tpl["zones"])
        r = ROOM_BY_ID[poi_id]
        self._monster_seq += 1
        mid = f"mob_{self._monster_seq}"
        mx = float(random.randint(r.x1 + 1, max(r.x1 + 1, r.x2 - 1)))
        my = float(random.randint(r.y1 + 1, max(r.y1 + 1, r.y2 - 1)))
        m = Monster(
            id=mid,
            kind=kind,
            name=tpl.get("name_en", tpl["name"]) if get_lang() == "en" else tpl["name"],
            tier=tpl["tier"],
            icon=tpl["icon"],
            color=tpl["color"],
            x=mx,
            y=my,
            home_poi=poi_id,
            hp=tpl["max_hp"],
            max_hp=tpl["max_hp"],
            atk=tpl["atk"],
            suit_dmg=tpl["suit_dmg"],
            alive=True,
            patrol_phase=random.uniform(0, 6.28),
        )
        self.monsters[mid] = m
        return m

    def init_new_world(self, timeline_id: str = "1") -> None:
        self.timeline_id = timeline_id
        self.world = WorldMap()
        self.ledger = EconomyLedger(INITIAL_STORAGE)
        self.day = 1
        self.phase_idx = 0
        self.phase_elapsed = 0.0
        self.paused = False
        self.speed_mult = 1.0
        self.power_on = True
        self.blackout_timer = 0.0
        self.oxygen = 100.0
        self.generator_integrity = 100.0
        self.storm_active = False
        self.storm_timer = 0.0
        self.room_leaks = {}
        self.stranger_event = None
        self.rumors = []
        self.corpses = {}
        self.ground_drops = {}
        self.resource_history = []
        self.floating_texts = []
        self.sound_events = []
        self.milestones = []
        self.pending_incident = None
        self.last_council = None
        self.beacon = self._new_beacon_state()
        self.bunker_projects = self._new_projects_state()
        self.council_banner_timer = 0.0
        self.game_outcome = ""
        self.hope = 55.0
        self.discontent = 20.0
        self.active_laws = []
        self.delayed_sabotages = []
        self.poisoned_dispenser = None
        self._rumor_spread_timer = 0.0
        self._organic_rumor_timer = 0.0
        self._belief_timer = 0.0
        self._history_timer = 0.0
        self.sim_time = 0.0
        self.chat_feed = []
        self.event_feed = []
        self._event_timestamps = []
        self.monsters = {}
        self._barter_cooldowns = {}

        self.suits = {
            s["id"]: Suit(
                id=s["id"],
                name=s["name"],
                integrity=round(min(100.0, max(55.0, s["integrity"] + random.uniform(-12.0, 8.0))), 1),
                filter_charge=round(min(100.0, max(55.0, s["filter_charge"] + random.uniform(-12.0, 8.0))), 1),
            )
            for s in INITIAL_SUITS
        }
        self.pois = copy.deepcopy(INITIAL_POIS)
        for pdata in self.pois.values():
            for rk, rv in list(pdata["loot"].items()):
                if rv > 1:
                    pdata["loot"][rk] = max(1, int(round(rv * random.uniform(0.75, 1.25))))
        self.containers = generate_initial_containers()

        # Спавним стартовых монстров в Пустоши (все 4 тира)
        for kind in ("rad_rat", "rad_rat", "ghoul", "ghoul", "golem", "stalker_bot"):
            self._spawn_monster(kind)

        # Спавним 6 жителей в их ПУСТЫХ личных комнатах (только 20 базовых рецептов открыто!)
        self.agents = {}
        traits_pool = ["saboteur", "hoarder", "paranoid", "altruist", "none", "none"]
        random.shuffle(traits_pool)

        for idx, tpl in enumerate(AGENT_TEMPLATES):
            pr = ROOM_BY_ID[tpl["private_room"]]
            a = AgentState(
                id=tpl["id"],
                name=tpl["name"],
                role=tpl["role"],
                station_name=tpl["station_name"],
                private_room=tpl["private_room"],
                color=tpl["color"],
                hair=tpl["hair"],
                x=float(pr.anchor[0]),
                y=float(pr.anchor[1]),
                room=tpl["private_room"],
                hidden_trait=traits_pool[idx],
                inventory=dict(tpl.get("start_inventory", {})),
                private_stash=dict(tpl.get("start_stash", {})),
                built_items=[],
                unlocked_recipes=list(DEFAULT_UNLOCKED_IDS),
                temperature=tpl["temperature"],
                speed=tpl["speed"],
                outside_speed_mult=tpl["outside_speed_mult"],
                repair_cost_mult=tpl["repair_cost_mult"],
                filter_drain_mult=tpl["filter_drain_mult"],
                rad_mult=round(tpl["rad_mult"] * random.uniform(0.88, 1.18), 3),
                combat_mult=tpl["combat_mult"],
                stress_mult=tpl["stress_mult"],
                heal_mult=tpl["heal_mult"],
                persona=tpl["persona"],
                goal=tpl["goal"],
            )
            self.agents[a.id] = a

        for a in self.agents.values():
            for b in self.agents.values():
                if a.id != b.id:
                    a.trust[b.id] = random.randint(-5, 10)

        cids = list(self.containers.keys())
        random.shuffle(cids)
        if "hacker" in self.agents:
            for cid in cids[:2]:
                self.agents["hacker"].known_codes[cid] = self.containers[cid].code
        if "eng" in self.agents and len(cids) > 2:
            self.agents["eng"].known_codes[cids[2]] = self.containers[cids[2]].code

        self.ledger.snapshot_initial_total(self.agents, self.pois, self.containers)
        self.conservation_ok, self.conservation_diffs = self.ledger.verify_conservation(self.agents, self.pois, self.containers, corpses=self.corpses, ground_drops=self.ground_drops)

        self.apply_language(get_lang())
        self.db.ensure_timeline(self.timeline_id, tr(f"Основная ветка ({self.timeline_id})", f"Main Timeline ({self.timeline_id})"), self.day, self.phase)
        self._emit_event(
            "system",
            tr("Система", "System"),
            "common",
            tr(
                "Запуск SECTOR ZERO v2: 1000 рецептов (20 на старте), добыча сырья, монстры с чертежами, бартер и ремонт скафандра за ресурсы.",
                "SECTOR ZERO v3.0 started: 1000 recipes (20 unlocked), wasteland scavenging, monsters with blueprints, direct barter, and suit repairs.",
            ),
        )
        self.save_checkpoint(tr("Старт симуляции", "Simulation Start"))

    def _emit_event(self, kind: str, actor: str, room: str, text: str) -> None:
        rname = get_room_name(room) if (room in ROOM_BY_ID or room == 'wasteland') else room
        item = {
            "day": self.day,
            "phase": self._phase_label(),
            "kind": kind,
            "actor": actor,
            "room": rname,
            "text": text,
            "ts": round(time.time(), 2),
        }
        self.event_feed.append(item)
        if len(self.event_feed) > 120:
            self.event_feed = self.event_feed[-120:]
        self._event_timestamps.append(self.sim_time)
        if len(self._event_timestamps) > 600:
            self._event_timestamps = self._event_timestamps[-400:]
        self.db.log_event(self.timeline_id, self.day, self.phase, kind, actor, room, text)
        if kind in ("action", "deception", "danger"):
            self.logger.log_barter_or_craft(self.day, self._phase_label(), kind, actor, text)

    def _emit_chat(self, agent: AgentState, text: str, target_name: str = "", kind: str = "say") -> None:
        clean = sanitize_text(text, 200)
        if not clean or is_repetitive(clean, agent.recent_lines):
            return
        agent.recent_lines.append(clean)
        if len(agent.recent_lines) > 8:
            agent.recent_lines = agent.recent_lines[-8:]
        rname = get_room_name(agent.room)
        entry = {
            "day": self.day,
            "phase": self._phase_label(),
            "agent_id": agent.id,
            "name": agent.name,
            "role": agent.role,
            "color": agent.color,
            "room": rname,
            "target": target_name,
            "kind": kind,
            "text": clean,
            "ts": round(time.time(), 2),
        }
        self.chat_feed.append(entry)
        if len(self.chat_feed) > 100:
            self.chat_feed = self.chat_feed[-100:]
        self.db.log_event(self.timeline_id, self.day, self.phase, "speech", agent.name, agent.room, clean)
        self.logger.log_dialog(self.day, self._phase_label(), agent.name, rname, clean, target=target_name)

    def _spawn_bg(self, coro: Awaitable[Any]) -> None:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            coro.close()
            return
        task = asyncio.create_task(coro)
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)

    def _set_agent_path(self, agent: AgentState, target_room: str) -> bool:
        rdef = ROOM_BY_ID.get(target_room)
        if not rdef:
            return False
        if rdef.owner_id is not None and rdef.owner_id != agent.id:
            return False
        ax, ay = int(round(agent.x)), int(round(agent.y))
        gx = max(rdef.x1, min(rdef.x2, rdef.anchor[0] + random.randint(-1, 1)))
        gy = max(rdef.y1, min(rdef.y2, rdef.anchor[1] + random.randint(-1, 1)))
        has_suit = agent.suit_id is not None
        eff_power = True if ((agent.is_outside() and target_room == "airlock") or (not self.power_on and self.blackout_timer <= 0 and has_suit and target_room in ("poi_convoy", "poi_quarry", "poi_iron_vein", "airlock"))) else self.power_on
        path = astar((ax, ay), (gx, gy), self.world.width, self.world.height, lambda x, y: self.world.is_walkable(x, y, power_on=eff_power, has_suit=has_suit, agent_id=agent.id))
        if path:
            agent.path = path
            agent.target_room = target_room
            return True
        return False

    def _set_agent_path_xy(self, agent: AgentState, gx: int, gy: int) -> bool:
        ax, ay = int(round(agent.x)), int(round(agent.y))
        has_suit = agent.suit_id is not None
        path = astar((ax, ay), (gx, gy), self.world.width, self.world.height, lambda x, y: self.world.is_walkable(x, y, power_on=self.power_on, has_suit=has_suit, agent_id=agent.id))
        if path:
            agent.path = path
            return True
        return False

    def _equip_free_suit(self, agent: AgentState, allow_damaged: bool = False) -> Optional[Suit]:
        if agent.suit_id:
            s = self.suits.get(agent.suit_id)
            if s and (s.integrity > 5.0 or allow_damaged):
                return s
            return None
        # Выбираем самый целый свободный скафандр (> 5% целостности), либо аварийный при полном дефиците ремонта
        candidates = [s for s in self.suits.values() if s.in_bunker and not s.owner_id and s.integrity > 5.0]
        emergency_mode = False
        if not candidates and allow_damaged:
            no_repair_mats = (
                self.ledger.storage.get("iron", 0) < 1 or self.ledger.storage.get("cloth", 0) < 1
            )
            if no_repair_mats:
                candidates = [s for s in self.suits.values() if s.in_bunker and not s.owner_id]
                emergency_mode = bool(candidates)
        if not candidates:
            return None
        candidates.sort(key=lambda s: s.integrity, reverse=True)
        s = candidates[0]
        s.owner_id = agent.id
        agent.suit_id = s.id
        if s.filter_charge < 45 and self.ledger.storage.get("filters", 0) > 0:
            self.ledger.consume_from_storage(self.day, "filters", 1, f"Фильтр для {agent.name}")
            s.filter_charge = 100.0
        if emergency_mode:
            self._emit_event("danger", agent.name, "airlock", f"Аварийная вылазка: надел(а) повреждённый {s.name} ({int(s.integrity)}%) ради ресурсов!")
        else:
            self._emit_event("action", agent.name, "airlock", tr(f"Надел(а) {s.name} (прочность {int(s.integrity)}%).", f"Equipped {s.name} ({int(s.integrity)}% integrity)."))
        return s

    def _drop_suit(self, agent: AgentState) -> None:
        if not agent.suit_id:
            return
        s = self.suits.get(agent.suit_id)
        if s:
            s.owner_id = None
            s.in_bunker = True
        agent.suit_id = None
        agent.target_poi = None
        agent.target_monster_id = None
        # Сдача общебункерных припасов на склад при возврате из Пустоши (100% Ledger OK!)
        deposited = []
        for bk in ("fuel", "filters", "medkits", "antirad"):
            qty = agent.inventory.get(bk, 0)
            if qty > 0:
                agent.inventory[bk] = 0
                del agent.inventory[bk]
                self.ledger.storage[bk] = self.ledger.storage.get(bk, 0) + qty
                deposited.append(f"{get_resource_label(bk)}×{qty}")
        # Не-крысы сдают излишки еды/воды/угля (>1 шт.) и критического сырья (wood/iron/cloth при дефиците <4 на складе)
        if agent.hidden_trait != "hoarder":
            for fk in ("rations", "water", "coal"):
                qty = agent.inventory.get(fk, 0)
                if qty > 1:
                    give = qty - 1
                    agent.inventory[fk] = 1
                    self.ledger.storage[fk] = self.ledger.storage.get(fk, 0) + give
                    deposited.append(f"{get_resource_label(fk)}×{give}")
            for mk in ("wood", "iron", "cloth"):
                qty = agent.inventory.get(mk, 0)
                if qty > 1 and self.ledger.storage.get(mk, 0) < 4:
                    give = qty - 1
                    agent.inventory[mk] = 1
                    self.ledger.storage[mk] = self.ledger.storage.get(mk, 0) + give
                    deposited.append(f"{get_resource_label(mk)}×{give}")
        if deposited:
            self._emit_event("action", agent.name, "airlock", tr(f"Сдал(а) на общий склад: {', '.join(deposited)}.", f"Deposited to bunker storage: {', '.join(deposited)}."))
        # Если питание отключалось из-за пустого бака, а топливо/уголь доставили — перезапускаем генератор!
        if not self.power_on and self.blackout_timer <= 0 and self.generator_integrity > 10:
            if self.ledger.consume_from_storage(self.day, "fuel", 1, "Аварийный запуск генератора") >= 1 or self.ledger.consume_from_storage(self.day, "coal", 2, "Аварийный запуск генератора углём") >= 2:
                self.power_on = True
                self._emit_event("action", agent.name, "generator", tr("Запустил(а) генератор доставленным топливом — свет восстановлен!", "Restarted the generator with delivered fuel — power restored!"))

    def _start_work(self, agent: AgentState, kind: str, label: str, icon: str, duration: float) -> None:
        agent.work_kind = kind
        agent.work_label = label
        agent.activity = label
        agent.activity_icon = icon
        agent.work_duration = max(0.8, duration)
        agent.work_progress = 0.01
        agent.path = []

    def _finish_work(self, agent: AgentState) -> None:
        kind = agent.work_kind
        agent.work_kind = ""
        agent.work_label = ""
        agent.work_progress = 0.0
        agent.work_duration = 0.0

        if kind.startswith("build:"):
            item_key = kind.split(":", 1)[1]
            ok, msg = self.ledger.build_furniture(self.day, agent, item_key)
            if ok:
                self.quest_stats["crafts"] = self.quest_stats.get("crafts", 0) + 1
                self._emit_event("action", agent.name, agent.room, msg)
                agent.memory_notes.append(msg)
                agent.memory_notes = agent.memory_notes[-MEMORY_NOTES_MAX_KEEP:]
                self._add_mood_mod(agent, f"build_{item_key}", f"Построил: {BUILD_RECIPES[item_key]['name']}", 15)
                self._adjust_hope_discontent(1.0, -0.8)
        elif kind.startswith("craft:"):
            rid = kind.split(":", 1)[1]
            ok, msg = self.ledger.craft_recipe(self.day, agent, rid)
            if ok:
                self._emit_event("action", agent.name, agent.room, msg)
        elif kind == "study_blueprint":
            ok, msg = self.ledger.study_blueprint(agent)
            if ok:
                self._emit_event("action", agent.name, agent.room, msg)
                agent.memory_notes.append(msg)
                agent.memory_notes = agent.memory_notes[-MEMORY_NOTES_MAX_KEEP:]
        elif kind == "exchange":
            ok, msg = self.ledger.exchange_goods_for_food_water(self.day, agent)
            if ok:
                self._emit_event("action", agent.name, "common", msg)
                self._eat_and_drink_from_inv(agent)
                if self.poisoned_dispenser:
                    pd = self.poisoned_dispenser
                    self.poisoned_dispenser = None
                    agent.hp = max(5.0, agent.hp - 18.0)
                    agent.stress = min(100.0, agent.stress + 20.0)
                    self._add_mood_mod(agent, "poisoned", "Отравленный паёк!", -20)
                    self._adjust_hope_discontent(-8.0, 14.0)
                    self._add_fx(agent.x, agent.y, tr("☠️ Отравлен!", "☠️ Poisoned!"), "#ef4444")
                    self._add_sound("alarm")
                    self._emit_event("danger", agent.name, "common", tr(f"☠️ {agent.name} отравился(ась) пайком из раздатчика! (-18 HP, +20 стресса)", f"☠️ {agent.name} was poisoned by a ration from the dispenser! (-18 HP, +20 stress)"))
                    self._emit_chat(agent, "Кха-кха... Паёк из раздатчика отравлен! Кто-то подсыпал дрянь!", kind="panic")
                    self.pending_incident = {
                        "kind": "poison",
                        "suspect_id": pd.get("saboteur_id"),
                        "reason": f"{agent.name} отравился(ась) пайком из раздатчика!",
                    }
        elif kind == "emergency_ration":
            ok, msg = self.ledger.take_emergency_ration(self.day, agent)
            if ok:
                self._emit_event("action", agent.name, "common", msg)
                self._eat_and_drink_from_inv(agent)
        elif kind == "repair_suit":
            suit = self.suits.get(agent.suit_id) if agent.suit_id else None
            if not suit:
                cands = [s for s in self.suits.values() if s.in_bunker and not s.owner_id and s.integrity < 99.0]
                cands.sort(key=lambda s: s.integrity)
                suit = cands[0] if cands else None
            if suit:
                ok, msg = self.ledger.repair_suit_with_resources(self.day, agent, suit)
                if ok:
                    self._emit_event("action", agent.name, "airlock", msg)
                else:
                    self.logger.log_error("SUIT_REPAIR", f"{agent.name}: {msg}")
        elif kind == "sleep":
            has_bed = "bed" in agent.built_items
            agent.energy = min(100.0, agent.energy + (58.0 if has_bed else 24.0))
            agent.stress = max(0.0, agent.stress - (20.0 if has_bed else 4.0))
            agent.hp = min(100.0, agent.hp + (10.0 if has_bed else 2.0))
            self._emit_event("action", agent.name, agent.room, "Выспался(ась) на кровати." if has_bed else "Кое-как поспал(а) на холодном бетоне.")
            if has_bed:
                self._add_mood_mod(agent, "sleep", "Выспался на кровати", 8)
            else:
                self._add_mood_mod(agent, "sleep", "Спал на бетоне", -10)
        elif kind == "repair_gen":
            cost = self.ledger.repair_cost(agent)
            paid = self.ledger.consume_from_agent(agent, "scrap", cost)
            if paid < cost:
                paid += self.ledger.consume_from_storage(self.day, "scrap", cost - paid, f"Ремонт генератора ({agent.name})")
            if paid > 0:
                self.generator_integrity = min(100.0, self.generator_integrity + REPAIR_AMOUNT)
                if self.blackout_timer <= 0:
                    self.power_on = True
                self._emit_event("action", agent.name, "generator", tr(f"Починил(а) генератор (теперь {int(self.generator_integrity)}%).", f"Repaired generator (now {int(self.generator_integrity)}%)."))
        elif kind == "medbay":
            if agent.radiation >= 30 and self.ledger.consume_from_storage(self.day, "antirad", 1, f"Лечение {agent.name}") > 0:
                agent.radiation = max(0.0, agent.radiation - ANTIRAD_VALUE * agent.heal_mult)
                self._emit_event("action", agent.name, "medbay", tr("Принял(а) антирад в Медблоке.", "Took antirad in Medbay."))
            elif agent.hp < 75 and self.ledger.consume_from_storage(self.day, "medkits", 1, f"Аптечка {agent.name}") > 0:
                agent.hp = min(100.0, agent.hp + MEDKIT_VALUE * agent.heal_mult)
                self._emit_event("action", agent.name, "medbay", tr("Подлечился(ась) аптечкой в Медблоке.", "Used a medkit in Medbay."))
            elif agent.radiation > 20.0:
                agent.radiation = max(18.0, agent.radiation - 7.0 * agent.heal_mult)
                if agent.hp < 72.0:
                    agent.hp = min(72.0, agent.hp + 3.5)
                self._emit_event("action", agent.name, "medbay", tr("Прошёл(ла) базовую дезактивацию в Медблоке (без антирада).", "Completed basic decontamination in Medbay (no antirad)."))
            else:
                if agent.hp < 72.0:
                    agent.hp = min(72.0, agent.hp + 4.0)
        elif kind.startswith("loot:"):
            pid = kind.split(":", 1)[1]
            poi = self.pois.get(pid)
            if poi:
                self.quest_stats["expeditions"] = self.quest_stats.get("expeditions", 0) + 1
                need = needed_material_for_agent(agent, self.ledger.storage)
                st = self.ledger.storage
                for urg in ("fuel", "filters", "water", "rations"):
                    if st.get(urg, 0) <= 4 and poi["loot"].get(urg, 0) > 0:
                        need = urg
                        break
                taken = self.ledger.scavenge_poi(agent, poi, max_items=3, preferred=need)
                if taken:
                    desc = ", ".join(f"{get_resource_label(k)}×{v}" for k, v in taken.items())
                    self._emit_event("action", agent.name, pid, tr(f"Добыл(а) в «{poi['name']}»: {desc}.", f"Scavenged at {poi['name']}: {desc}."))
                if pid == "poi_military":
                    for cid, code in list(agent.known_codes.items()):
                        c = self.containers.get(cid)
                        if c and not c.opened:
                            ok, msg, deal = self.ledger.try_open_container(self.day, agent, c, code, self.agents)
                            self._emit_event("deception" if (deal and deal.is_deception) else "action", agent.name, pid, msg)
                            break
            agent.target_poi = None
        elif kind.startswith("barter:"):
            other_id = kind.split(":", 1)[1]
            other = self.agents.get(other_id)
            if other and other.alive and not other.is_outside():
                need_a = needed_material_for_agent(agent, self.ledger.storage)
                need_b = needed_material_for_agent(other, self.ledger.storage)
                deal = EconomyLedger.find_mutual_barter(agent, other, need_a, need_b)
                if deal:
                    g_res, g_qty, w_res, w_qty = deal
                    ok, msg = self.ledger.execute_barter(self.day, agent, other, g_res, g_qty, w_res, w_qty)
                    if ok:
                        self._emit_event("action", agent.name, agent.room, msg)
                        self._add_fx(agent.x, agent.y, tr("🤝 Бартер", "🤝 Barter"), "#a78bfa")
                        self._add_sound("chime")
                        cd = 9.0 if "open_barter" in self.active_laws else 18.0
                        self._barter_cooldowns[agent.id] = cd
                        self._barter_cooldowns[other.id] = cd
        elif kind.startswith("fight:"):
            mid = kind.split(":", 1)[1]
            mob = self.monsters.get(mid)
            if mob and mob.alive:
                self._resolve_monster_combat_round(agent, mob)
        elif kind.startswith("scuffle:"):
            rid = kind.split(":", 1)[1]
            rival = self.agents.get(rid)
            agent.stress = max(0.0, agent.stress - 24.0)
            agent.mental_break = ""
            self._adjust_hope_discontent(-3.0, 6.0)
            if rival and rival.alive:
                dmg = 6.0 * agent.combat_mult
                rival.hp = max(5.0, rival.hp - dmg)
                rival.stress = min(100.0, rival.stress + 12.0)
                rival.trust[agent.id] = max(-100.0, rival.trust.get(agent.id, 0.0) - 14.0)
                agent.trust[rival.id] = max(-100.0, agent.trust.get(rival.id, 0.0) - 10.0)
                self._emit_event("danger", agent.name, agent.room, f"Срыв от стресса! {agent.name} устроил(а) стычку с {rival.name} (-{int(dmg)} HP).")
                self._emit_chat(agent, f"{rival.name}, не подходи ко мне! У меня нервы на пределе!", kind="panic")
        elif kind.startswith("beacon:"):
            res = kind.split(":", 1)[1]
            needed = self._beacon_needed()
            if needed.get(res, 0) > 0 and self.ledger.consume_from_agent(agent, res, 1, allow_stash=False) > 0:
                self.beacon["delivered"][res] = self.beacon["delivered"].get(res, 0) + 1
                self._add_sound("chime")
                self._add_fx(agent.x, agent.y, tr(f"📡 Маяк ({get_resource_label(res)})", f"📡 Beacon ({res})"), "#38bdf8")
                self._adjust_hope_discontent(5.0, -4.0)
                sidx = self.beacon["stage_idx"]
                req = BEACON_STAGES[sidx]["need"]
                stage_done = all(self.beacon["delivered"].get(k, 0) >= v for k, v in req.items())
                if stage_done:
                    stage_name = BEACON_STAGES[sidx]["name"]
                    self._add_milestone("beacon", f"Радиомаяк: Этап {sidx + 1}/3 готов!", f"Завершён этап «{stage_name}».")
                    self._emit_event("god", tr("Радиомаяк", "Beacon"), "common", tr(f"📡 Завершён этап {sidx + 1}/3 Радиомаяка («{stage_name}»)!", f"📡 Completed Beacon Stage {sidx + 1}/3 ({stage_name})!"))
                    if sidx + 1 >= len(BEACON_STAGES):
                        self.beacon["progress"] = 100.0
                        self.beacon["completed"] = True
                        self.game_outcome = "victory"
                        self._add_milestone("victory", f"ПОБЕДА! День {self.day}", "Радиомаяк эвакуации запущен — сигнал спасения отправлен!")
                        self._emit_event("god", tr("Радиомаяк", "Beacon"), "common", tr(f"🏆 СИГНАЛ ЭВАКУАЦИИ ОТПРАВЛЕН! Бункер спасён на День {self.day}!", f"🏆 EVACUATION SIGNAL SENT! Bunker rescued on Day {self.day}!"))
                    else:
                        self.beacon["stage_idx"] = sidx + 1
                        self.beacon["delivered"] = {k: 0 for k in BEACON_STAGES[sidx + 1]["need"]}
                        self.beacon["progress"] = round(((sidx + 1) / len(BEACON_STAGES)) * 100.0, 1)
                else:
                    tot_req = sum(req.values())
                    tot_del = sum(min(req[k], self.beacon["delivered"].get(k, 0)) for k in req)
                    self.beacon["progress"] = round(((sidx + tot_del / max(1, tot_req)) / len(BEACON_STAGES)) * 100.0, 1)
        elif kind == "calm_down":
            agent.stress = max(0.0, agent.stress - 30.0)
            self._emit_event("action", agent.name, agent.room, tr(f"{agent.name} перевёл(а) дыхание и успокоился(ась).", f"{agent.name} caught their breath and calmed down."))
            agent.mental_break = ""
        elif kind == "break_binge":
            eaten = self.ledger.consume_from_storage(self.day, "rations", 2, f"Нервный срыв (обжорство): {agent.name}")
            agent.hunger = max(0.0, agent.hunger - 55.0)
            agent.stress = max(0.0, agent.stress - 38.0)
            agent.mental_break = ""
            self._add_mood_mod(agent, "binge", "Сорвался на складе еды", -8)
            self._adjust_hope_discontent(-3.0, 7.0)
            self._add_fx(agent.x, agent.y, f"🍔 Съел(а) {eaten} пайк.!", "#f59e0b")
            self._emit_event("danger", agent.name, "common", f"Нервный срыв (обжорство)! {agent.name} в панике съел(а) {eaten} пайка со склада.")
            self._emit_chat(agent, "Не могу больше терпеть... Мне нужна еда прямо сейчас!", kind="panic")
        elif kind == "break_vandal":
            agent.stress = max(0.0, agent.stress - 32.0)
            agent.mental_break = ""
            if agent.built_items:
                broken = agent.built_items.pop()
                bname = BUILD_RECIPES.get(broken, {}).get("name", broken)
                self._emit_event("danger", agent.name, agent.room, f"Нервный срыв (погром)! {agent.name} разнёс(ла) «{bname}» в своей комнате.")
            else:
                self.generator_integrity = max(15.0, self.generator_integrity - 12.0)
                self._emit_event("danger", agent.name, agent.room, f"Нервный срыв (погром)! {agent.name} повредил(а) оборудование бункера.")
            self._add_mood_mod(agent, "vandal", "Устроил(а) погром", -10)
            self._adjust_hope_discontent(-4.0, 8.0)
            self._add_fx(agent.x, agent.y, "💥 Погром!", "#ef4444")
            self._emit_chat(agent, "К чёрту этот бункер! Всё равно мы все здесь сгниём!", kind="panic")
        elif kind == "break_catatonic":
            agent.stress = max(0.0, agent.stress - 35.0)
            agent.energy = min(100.0, agent.energy + 18.0)
            agent.mental_break = ""
            self._add_mood_mod(agent, "catatonic", "Вышел(ла) из ступора", -5)
            self._add_fx(agent.x, agent.y, "😶 Очнулся", "#94a3b8")
            self._emit_event("action", agent.name, agent.room, tr(f"{agent.name} вышел(ла) из кататонического ступора.", f"{agent.name} snapped out of catatonic shock."))
        elif kind.startswith("loot_corpse:"):
            cid = kind.split(":", 1)[1]
            cp = self.corpses.get(cid)
            if cp:
                taken_parts = []
                for res, qty in list(cp.loot.items()):
                    if qty > 0:
                        agent.inventory[res] = agent.inventory.get(res, 0) + qty
                        cp.loot[res] = 0
                        taken_parts.append(f"{get_resource_label(res)}×{qty}")
                del self.corpses[cid]
                if taken_parts:
                    self._emit_event("action", agent.name, agent.room, f"{agent.name} забрал(а) вещи с тела {cp.name}: {', '.join(taken_parts)}.")
        elif kind.startswith("seal_leak:"):
            rid = kind.split(":", 1)[1]
            if rid in self.room_leaks:
                self.room_leaks[rid] = max(0.0, self.room_leaks[rid] - 10.0)
                if self.room_leaks[rid] <= 0.1:
                    del self.room_leaks[rid]
                rname = ROOM_BY_ID[rid].name if rid in ROOM_BY_ID else rid
                self._emit_event("action", agent.name, rid, tr(f"☢️ {agent.name} загерметизировал(а) утечку радиации в отсеке «{rname}»!", f"☢️ {agent.name} sealed the radiation leak in {rname}!"))
                self._add_fx(agent.x, agent.y, tr("☢️ Утечка устранена!", "☢️ Leak Sealed!"), "#22c55e")
                self._adjust_hope_discontent(2.5, -2.0)

        elif kind == "purify_water":
            has_pur = bool(self.bunker_projects.get("water_purifier", {}).get("completed"))
            ok, msg = self.ledger.purify_water(self.day, agent, has_purifier=has_pur)
            if ok:
                self.quest_stats["water_purified"] = self.quest_stats.get("water_purified", 0) + 1
                self._eat_and_drink_from_inv(agent)
                self._emit_event("action", agent.name, agent.room, msg)
                self._add_fx(agent.x, agent.y, tr("+💧 Вода", "+💧 Water"), "#38bdf8")

        elif kind == "cook_rations":
            ok, msg = self.ledger.cook_rations(self.day, agent)
            if ok:
                self._eat_and_drink_from_inv(agent)
                self._emit_event("action", agent.name, agent.room, msg)
                self._add_fx(agent.x, agent.y, tr("+🥫 Паёк", "+🥫 Ration"), "#f59e0b")

        elif kind.startswith("project:"):
            parts = kind.split(":")
            if len(parts) == 3:
                pid, res = parts[1], parts[2]
                proj = self.bunker_projects.get(pid)
                pdef = BUNKER_PROJECTS.get(pid)
                if proj and pdef and not proj.get("completed"):
                    rem = pdef["need"].get(res, 0) - proj["delivered"].get(res, 0)
                    if rem > 0 and agent.inventory.get(res, 0) >= 1:
                        self.ledger.consume_from_agent(agent, res, 1, allow_stash=False)
                        proj["delivered"][res] = proj["delivered"].get(res, 0) + 1
                        tot_req = sum(pdef["need"].values())
                        tot_del = sum(min(pdef["need"][k], proj["delivered"].get(k, 0)) for k in pdef["need"])
                        proj["progress"] = round((tot_del / max(1, tot_req)) * 100.0, 1)
                        self._add_sound("craft")
                        self._add_fx(agent.x, agent.y, f"{pdef['icon']} {proj['name']} {int(proj['progress'])}%", "#38bdf8")
                        self._emit_event("action", agent.name, "common", tr(f"{agent.name} внёс(ла) {get_resource_label(res)} в проект «{proj['name']}» ({int(proj['progress'])}%).", f"{agent.name} contributed {get_resource_label(res)} to {proj['name']} ({int(proj['progress'])}%)."))
                        self._adjust_hope_discontent(3.0, -2.5)
                        if all(proj["delivered"].get(k, 0) >= v for k, v in pdef["need"].items()):
                            proj["completed"] = True
                            proj["progress"] = 100.0
                            self._add_milestone("project", f"Проект готов: {proj['name']}!", pdef["desc"])
                            self._emit_event("god", tr("Бункер", "Bunker"), "common", tr(f"🎉 Завершён проект «{proj['name']}»! {proj['desc']}", f"🎉 Project completed: {proj['name']}! {proj['desc']}"))
                            self._adjust_hope_discontent(10.0, -8.0)

        elif kind.startswith("scarcity_clash:"):
            tid = kind.split(":", 1)[1]
            victim = self.agents.get(tid)
            if victim and victim.alive and not victim.exiled:
                stolen_res = None
                for rk in ("water", "rations"):
                    if victim.inventory.get(rk, 0) >= 1:
                        stolen_res = rk
                        break
                if stolen_res:
                    victim.inventory[stolen_res] -= 1
                    if victim.inventory[stolen_res] == 0:
                        del victim.inventory[stolen_res]
                    agent.inventory[stolen_res] = agent.inventory.get(stolen_res, 0) + 1
                    self._eat_and_drink_from_inv(agent)
                    victim.trust[agent.id] = max(-100.0, victim.trust.get(agent.id, 0.0) - 30.0)
                    agent.trust[victim.id] = max(-100.0, agent.trust.get(victim.id, 0.0) - 15.0)
                    agent.stress = min(100.0, agent.stress + 12.0)
                    victim.stress = min(100.0, victim.stress + 18.0)
                    self._add_sound("hit")
                    rlbl = get_resource_label(stolen_res)
                    self._add_fx(victim.x, victim.y, f"💢 Отобрал {rlbl}!", "#ef4444")
                    self._emit_event("danger", agent.name, agent.room, f"💢 Борьба за ресурсы! Голодный {agent.name} силой отобрал(а) {rlbl}×1 у {victim.name}!")
                    self._emit_chat(victim, f"{agent.name} отнял(а) у меня {rlbl}! Склад пуст — созывайте Совет!", kind="panic")
                    self.pending_incident = {"kind": "theft", "suspect_id": agent.id, "reason": f"{agent.name} силой отобрал(а) {rlbl} у {victim.name} из-за дефицита!"}
                    self._adjust_hope_discontent(-6.0, 11.0)

        elif kind.startswith("pickup_drop:"):
            gid = kind.split(":", 1)[1]
            gd = self.ground_drops.pop(gid, None)
            if gd:
                parts = []
                for res, qty in gd.loot.items():
                    if qty > 0:
                        agent.inventory[res] = agent.inventory.get(res, 0) + qty
                        parts.append(f"{get_resource_label(res)}×{qty}")
                if gd.special == "pistol":
                    agent.weapon_bonus = max(agent.weapon_bonus, 8)
                    agent.equipped_weapon = "Боевой пистолет (Аирдроп)"
                    parts.append("Боевой пистолет (+8 урон)")
                elif gd.special == "kompromat":
                    suspect = next(
                        (o for o in self.agents.values() if o.id != agent.id and o.alive and o.hidden_trait != "none"),
                        None,
                    )
                    if suspect:
                        agent.trust[suspect.id] = max(-100.0, agent.trust.get(suspect.id, 0.0) - 35.0)
                        for o in self.agents.values():
                            if o.id != suspect.id and o.alive:
                                o.trust[suspect.id] = max(-100.0, o.trust.get(suspect.id, 0.0) - 20.0)
                        self.db.log_deception(self.timeline_id, self.day, suspect.id, agent.id, "kompromat_exposed", f"Флешка раскрыла черту {suspect.hidden_trait}", detected=True)
                        self.pending_incident = {"kind": "kompromat", "suspect_id": suspect.id, "reason": f"Найдена флешка с компроматом на {suspect.name}!"}
                        self._add_milestone("deception", f"Компромат на {suspect.name}", f"Раскрыта скрытая черта: {suspect.hidden_trait}")
                        parts.append(f"Компромат на {suspect.name} ({suspect.hidden_trait})!")
                        self._emit_chat(agent, f"Ребята, я нашёл(ла) флешку! {suspect.name} — скрытый {suspect.hidden_trait}!", kind="panic")
                    else:
                        parts.append("Флешка с компроматом (чистая)")
                self._emit_event("action", agent.name, agent.room, tr(f"{agent.name} подобрал(а) аирдроп «{gd.label}»: {', '.join(parts)}.", f"{agent.name} recovered airdrop {gd.label}: {', '.join(parts)}."))

    def _resolve_monster_combat_round(self, agent: AgentState, mob: Monster) -> None:
        """Сбалансированный раунд боя: кооперативный бонус при парной вылазке, риск предательства саботажника, урон по HP и скафандру."""
        partner = next(
            (
                o for o in self.agents.values()
                if o.id != agent.id and o.alive and o.is_outside()
                and math.hypot(o.x - agent.x, o.y - agent.y) <= 5.5
                and (o.id == agent.preferred_partner_id or agent.trust.get(o.id, 0.0) >= 12.0)
            ),
            None,
        )
        if partner and agent.hidden_trait == "saboteur" and partner.hp < 65 and random.random() < 0.35:
            partner.trust[agent.id] = max(-100.0, partner.trust.get(agent.id, 0.0) - 35.0)
            self.db.log_deception(self.timeline_id, self.day, agent.id, partner.id, "betrayal", f"Бросил(а) {partner.name} в бою с {mob.name}", detected=True)
            self.pending_incident = {"kind": "betrayal", "suspect_id": agent.id, "reason": f"{agent.name} бросил(а) {partner.name} в Пустоши!"}
            self._add_milestone("betrayal", f"Предательство: {agent.name}", f"Бросил(а) {partner.name} против {mob.name}")
            self._emit_event("danger", agent.name, agent.room, f"🔪 {agent.name} предал(а) напарника {partner.name} и сбежал(а) из боя!")
            self._add_fx(agent.x, agent.y, "🔪 ПРЕДАТЕЛЬСТВО", "#ef4444")
            agent.target_monster_id = None
            return

        coop_mult = 1.35 if partner else 1.0
        armory_bonus = 3.0 if self.bunker_projects.get("airlock_armory", {}).get("completed") else 0.0
        agent_dmg = (14.0 + (agent.weapon_bonus + armory_bonus) * 2.5) * agent.combat_mult * coop_mult * random.uniform(0.9, 1.15)
        mob.hp -= agent_dmg
        self._add_sound("hit")
        self._add_fx(mob.x, mob.y, f"-{int(agent_dmg)} HP" + (" 🤝" if partner else ""), "#fbbf24")

        if mob.hp <= 0:
            if partner:
                agent.trust[partner.id] = min(100.0, agent.trust.get(partner.id, 0.0) + 8.0)
                partner.trust[agent.id] = min(100.0, partner.trust.get(agent.id, 0.0) + 8.0)
                partner.inventory["blueprint_scrap"] = partner.inventory.get("blueprint_scrap", 0) + 1
                self.ledger.record_produced("blueprint_scrap", 1)
                self._add_fx(partner.x, partner.y, tr("+1 Чертёж (Ко-оп)", "+1 Blueprint (Co-op)"), "#38bdf8")
            mob.hp = 0.0
            mob.alive = False
            agent.monsters_killed += 1
            self.quest_stats["monsters_killed"] = self.quest_stats.get("monsters_killed", 0) + 1
            agent.target_monster_id = None
            tpl = MONSTER_TEMPLATES[mob.kind]
            drops: List[str] = []

            # Дроп ресурсов с монстра (честно пишем в ledger.produced -> Ledger OK!)
            for res, qty in tpl["loot"]:
                agent.inventory[res] = agent.inventory.get(res, 0) + qty
                self.ledger.record_produced(res, qty)
                drops.append(f"{get_resource_label(res)}×{qty}")

            # Дроп обрывков чертежей (открывают рецепты из 1000!)
            if random.random() <= tpl["blueprint_chance"]:
                bp_qty = random.randint(tpl["blueprint_qty"][0], tpl["blueprint_qty"][1])
                agent.inventory["blueprint_scrap"] = agent.inventory.get("blueprint_scrap", 0) + bp_qty
                self.ledger.record_produced("blueprint_scrap", bp_qty)
                drops.append(tr(f"Обрывок чертежа×{bp_qty}", f"Blueprints×{bp_qty}"))

            self._emit_event("action", agent.name, agent.room, tr(f"Победил(а) {mob.name} (T{mob.tier})! Трофеи: {', '.join(drops)}.", f"Defeated {mob.name} (T{mob.tier})! Loot: {', '.join(drops)}."))
            return

        # Ответный удар монстра: бьёт по HP (снижается бронёй) и ПОВРЕЖДАЕТ скафандр!
        raw_dmg = max(2.0, mob.atk - agent.armor_bonus * 1.1)
        agent.hp = max(0.0, agent.hp - raw_dmg)
        if agent.suit_id and agent.suit_id in self.suits:
            suit = self.suits[agent.suit_id]
            suit.integrity = max(0.0, suit.integrity - mob.suit_dmg)
            if suit.integrity <= 0.1:
                self._emit_event("danger", agent.name, agent.room, tr(f"{mob.name} пробил(а) {suit.name} до 0%! Нужен капремонт!", f"{mob.name} breached {suit.name} to 0%! Overhaul needed!"))
        if agent.hp <= 0:
            self._kill_agent(agent, f"погиб(ла) в бою с {mob.name}")
        elif agent.hp < 45.0:
            agent.target_monster_id = None
            agent.activity = "Отступает — бережёт жизнь!"
            self._emit_event("action", agent.name, agent.room, tr(f"{agent.name} тяжело ранен(а) ({int(agent.hp)} HP) и срочно отступает от {mob.name} к шлюзу!", f"{agent.name} is badly wounded ({int(agent.hp)} HP) and retreating from {mob.name} to the airlock!"))

    def _eat_and_drink_from_inv(self, agent: AgentState) -> None:
        if agent.hunger > 30 and agent.inventory.get("rations", 0) >= 1:
            self.ledger.consume_from_agent(agent, "rations", 1, allow_stash=False)
            agent.hunger = max(0.0, agent.hunger - 55.0)
        if agent.thirst > 30 and agent.inventory.get("water", 0) >= 1:
            self.ledger.consume_from_agent(agent, "water", 1, allow_stash=False)
            agent.thirst = max(0.0, agent.thirst - 60.0)

    async def run_forever(self) -> None:
        self._running = True
        while self._running:
            t0 = time.perf_counter()
            try:
                if not self.paused:
                    self.step(TICK_DT * self.speed_mult)
                self._tick_counter += 1
                if self._tick_counter % 4 == 0 and self._broadcast_cb:
                    await self._broadcast_cb(self.get_client_state(full=False))
            except Exception as exc:
                self.logger.log_error("ENGINE_TICK", f"{exc}\n{traceback.format_exc(limit=3)}")
            elapsed = time.perf_counter() - t0
            await asyncio.sleep(max(0.005, TICK_DT - elapsed))

    def stop(self) -> None:
        self._running = False

    def step(self, dt: float) -> None:
        # 1. Таймеры катастроф
        if self.storm_active:
            self.storm_timer -= dt
            if self.storm_timer <= 0:
                self.storm_active = False
                self._emit_event("system", tr("Погода", "Weather"), "wasteland", tr("Радиационная буря утихла.", "The radiation storm has subsided."))

        if self.blackout_timer > 0:
            self.blackout_timer -= dt
            if self.blackout_timer <= 0 and self.generator_integrity > 10:
                self.power_on = True
                self._emit_event("system", tr("Энергосеть", "Power Grid"), "generator", tr("Питание бункера восстановлено.", "Bunker power restored."))

        if not self.power_on:
            self.oxygen = max(0.0, self.oxygen - 0.5 * dt)
        else:
            self.oxygen = min(100.0, self.oxygen + 0.9 * dt)

        leak_decay = 0.24 if self.power_on else 0.06
        for rid in list(self.room_leaks.keys()):
            self.room_leaks[rid] = max(0.0, self.room_leaks[rid] - leak_decay * dt)
            if self.room_leaks[rid] <= 0.1:
                del self.room_leaks[rid]

        # 2. Респаун монстров и регенерация природных жил (дерево, камень, железо)
        self._monster_respawn_timer += dt
        if self._monster_respawn_timer >= MONSTER_RESPAWN_SEC:
            self._monster_respawn_timer = 0.0
            alive_mobs = [m for m in self.monsters.values() if m.alive]
            if len(alive_mobs) < MAX_ACTIVE_MONSTERS:
                m = self._spawn_monster()
                self._emit_event("system", tr("Пустошь", "Wasteland"), m.home_poi, tr(f"В зоне «{get_room_name(m.home_poi)}» замечен {m.name} (T{m.tier}).", f"{m.name} (T{m.tier}) spotted in {get_room_name(m.home_poi)}."))

        if self.council_banner_timer > 0.0:
            self.council_banner_timer = max(0.0, self.council_banner_timer - dt)

        self._regen_timer += dt
        if self._regen_timer >= POI_REGEN_INTERVAL_SEC * getattr(self, 'world_harshness', 1.0):
            self._regen_timer = 0.0
            for poi in self.pois.values():
                for res, qty in poi.get("regen", {}).items():
                    if res in ("rations", "water"):
                        continue
                    if poi["loot"].get(res, 0) < POI_REGEN_CAP:
                        poi["loot"][res] = poi["loot"].get(res, 0) + qty
                        self.ledger.record_produced(res, qty)

        # Патрулирование живых монстров (останавливаются, когда рядом охотник!)
        for m in self.monsters.values():
            if not m.alive:
                continue
            engaged = any(
                a.alive and a.is_outside() and math.hypot(a.x - m.x, a.y - m.y) <= 3.6
                for a in self.agents.values()
            )
            if engaged:
                continue
            m.patrol_phase += dt * 0.9
            r = ROOM_BY_ID[m.home_poi]
            cx = (r.x1 + r.x2) * 0.5
            cy = (r.y1 + r.y2) * 0.5
            m.x = max(r.x1 + 0.6, min(r.x2 - 0.6, cx + math.cos(m.patrol_phase) * 1.6))
            m.y = max(r.y1 + 0.6, min(r.y2 - 0.6, cy + math.sin(m.patrol_phase * 0.8) * 1.3))

        # 3. Фаза дня
        self.phase_elapsed += dt
        if self.phase_elapsed >= PHASE_DURATIONS[self.phase]:
            self.phase_elapsed = 0.0
            self._advance_phase()

        # 3b. Тихий отложенный саботаж (SS13), слухи (Smallville), убеждения (AI Town) и Надежда/Недовольство (Frostpunk)
        self._step_delayed_sabotages(dt)
        self._organic_rumor_timer += dt
        if self._organic_rumor_timer >= 18.0:
            self._organic_rumor_timer = 0.0
            self._maybe_spawn_organic_rumor()
        self._rumor_spread_timer += dt
        if self._rumor_spread_timer >= 10.0:
            self._rumor_spread_timer = 0.0
            self._spread_rumors()
        self._belief_timer += dt
        if self._belief_timer >= 25.0:
            self._belief_timer = 0.0
            self._update_beliefs()
        if not self.power_on:
            self._adjust_hope_discontent(-0.04 * dt, 0.12 * dt)
        if self.oxygen < 50.0:
            self._adjust_hope_discontent(-0.05 * dt, 0.15 * dt)
        if "open_barter" in self.active_laws and self.hope < 75.0:
            self._adjust_hope_discontent(0.012 * dt, -0.008 * dt)
        if self.ledger.storage.get("rations", 0) <= 3 or self.ledger.storage.get("water", 0) <= 3:
            self._adjust_hope_discontent(-0.05 * dt, 0.12 * dt)

        # 4. Кулдауны бартера
        for aid in list(self._barter_cooldowns.keys()):
            self._barter_cooldowns[aid] = max(0.0, self._barter_cooldowns[aid] - dt)

        # 5. Физика, потребности, работы и цели жителей
        for a in self.agents.values():
            if not a.alive or a.exiled:
                continue
            self._step_agent(a, dt)

        # 5b. История ресурсов для графиков (раз в 15с игрового времени)
        self.sim_time += dt
        self._history_timer += dt
        if not self.resource_history or self._history_timer >= 15.0:
            self._history_timer = 0.0
            self._record_history_point()

        # 6. Закон сохранения ресурсов (учитывая тела погибших и аирдропы на земле!)
        if self._tick_counter % 40 == 0:
            self.conservation_ok, self.conservation_diffs = self.ledger.verify_conservation(
                self.agents, self.pois, self.containers, corpses=self.corpses, ground_drops=self.ground_drops
            )
            if not self.conservation_ok:
                self.logger.log_error("LEDGER_DIFF", f"Нарушение закона сохранения: {self.conservation_diffs}")

    def _new_beacon_state(self) -> Dict[str, Any]:
        return {
            "stage_idx": 0,
            "delivered": {k: 0 for k in BEACON_STAGES[0]["need"]},
            "progress": 0.0,
            "completed": False,
        }

    def _beacon_needed(self) -> Dict[str, int]:
        if self.beacon.get("completed"):
            return {}
        idx = int(self.beacon.get("stage_idx", 0))
        if idx >= len(BEACON_STAGES):
            return {}
        req = BEACON_STAGES[idx]["need"]
        deliv = self.beacon.get("delivered", {})
        return {k: max(0, v - int(deliv.get(k, 0))) for k, v in req.items() if v > int(deliv.get(k, 0))}

    def _new_projects_state(self) -> Dict[str, Any]:
        return {
            pid: {
                "name": pdef.get("name_en", pdef["name"]) if get_lang() == "en" else pdef["name"],
                "icon": pdef["icon"],
                "desc": pdef["desc"],
                "delivered": {k: 0 for k in pdef["need"]},
                "progress": 0.0,
                "completed": False,
            }
            for pid, pdef in BUNKER_PROJECTS.items()
        }

    def _projects_needed(self) -> Dict[str, Dict[str, int]]:
        out: Dict[str, Dict[str, int]] = {}
        for pid, pdef in BUNKER_PROJECTS.items():
            proj = self.bunker_projects.get(pid)
            if not proj or proj.get("completed"):
                continue
            deliv = proj.get("delivered", {})
            rem = {k: max(0, v - int(deliv.get(k, 0))) for k, v in pdef["need"].items() if v > int(deliv.get(k, 0))}
            if rem:
                out[pid] = rem
        return out

    def _add_fx(self, x: float, y: float, text: str, color: str = "#f8fafc") -> None:
        self._fx_seq += 1
        self.floating_texts.append({"id": self._fx_seq, "x": round(x, 2), "y": round(y, 2), "text": text, "color": color})
        if len(self.floating_texts) > 30:
            self.floating_texts = self.floating_texts[-30:]

    def _add_sound(self, kind: str) -> None:
        self._fx_seq += 1
        self.sound_events.append({"id": self._fx_seq, "kind": kind})
        if len(self.sound_events) > 20:
            self.sound_events = self.sound_events[-20:]

    def _add_milestone(self, kind: str, title: str, detail: str) -> None:
        self.milestones.append({"day": self.day, "phase": self._phase_label(), "kind": kind, "title": title, "detail": detail})
        if len(self.milestones) > 40:
            self.milestones = self.milestones[-40:]

    def _sync_agent_directives(self, a: AgentState) -> None:
        a.boycott_ids = [oid for oid, val in a.trust.items() if val <= -25.0]
        best_ally = None
        best_val = 12.0
        for oid, val in a.trust.items():
            o = self.agents.get(oid)
            if o and o.alive and not o.exiled and val >= best_val:
                best_val = val
                best_ally = oid
        a.preferred_partner_id = best_ally
        s = (a.personal_strategy or "").lower()
        if any(w in s for w in ("брон", "защит", "осторож")):
            a.strategy_focus = "armor_first"
        elif any(w in s for w in ("маяк", "эвакуац", "сигнал", "побег")):
            a.strategy_focus = "beacon"
        elif any(w in s for w in ("охот", "монстр", "бой", "оружи")):
            a.strategy_focus = "hunt"
        else:
            a.strategy_focus = "balanced"

    def _adjust_hope_discontent(self, hope_delta: float, disc_delta: float) -> None:
        self.hope = max(0.0, min(100.0, self.hope + hope_delta))
        self.discontent = max(0.0, min(100.0, self.discontent + disc_delta))
        if self.discontent >= 100.0:
            self._trigger_bunker_riot()

    def _trigger_bunker_riot(self) -> None:
        self.discontent = 55.0
        self.hope = max(10.0, self.hope - 12.0)
        alive = [a for a in self.agents.values() if a.alive and not a.exiled]
        taken_total = 0
        for a in alive:
            for res in ("rations", "water"):
                if self.ledger.storage.get(res, 0) > 0:
                    self.ledger.storage[res] -= 1
                    a.inventory[res] = a.inventory.get(res, 0) + 1
                    taken_total += 1
            a.stress = max(0.0, a.stress - 15.0)
            self._add_mood_mod(a, "riot", "Участвовал в бунте", -12)
        self._add_sound("alarm")
        self._add_milestone("riot", f"🔥 БУНТ В БУНКЕРЕ! День {self.day}", f"Недовольство достигло 100%! Жители вскрыли склад и разобрали {taken_total} ед. припасов.")
        self._emit_event("danger", "Бункер", "common", f"🔥 БУНТ В БУНКЕРЕ! Недовольство дошло до 100% — жители вскрыли склад и разобрали {taken_total} ед. еды/воды!")
        if alive:
            self._emit_chat(alive[0], tr("Хватит нас держать впроголодь! Вскрываем склад и делим всё поровну!", "Stop starving us! Crack open the storage and split everything!"), kind="panic")

    def _add_mood_mod(self, agent: AgentState, key: str, label: str, delta: int) -> None:
        agent.mood_modifiers = [m for m in agent.mood_modifiers if m.get("key") != key]
        agent.mood_modifiers.append({"key": key, "label": label, "delta": int(delta), "day": self.day})
        agent.mood_modifiers = agent.mood_modifiers[-8:]
        agent.stress = max(0.0, min(100.0, agent.stress - delta * 0.4))

    def _record_alibi(self, agent: AgentState, room_id: str) -> None:
        rname = get_room_name(room_id)
        witnesses = [
            o.name for o in self.agents.values()
            if o.id != agent.id and o.alive and not o.exiled and o.room == room_id
        ]
        wit_str = tr(f" (видел: {', '.join(witnesses[:2])})", f" (seen by: {', '.join(witnesses[:2])})") if witnesses else tr(" (один)", " (alone)")
        entry = tr(f"Д{self.day} {self._phase_label()} — {rname}{wit_str}", f"D{self.day} {self._phase_label()} — {rname}{wit_str}")
        if not agent.alibi_log or agent.alibi_log[-1] != entry:
            agent.alibi_log.append(entry)
            agent.alibi_log = agent.alibi_log[-10:]

    def _plant_delayed_sabotage(self, saboteur: AgentState, kind: str) -> None:
        delay = 45.0 if kind == "oxygen_valve" else 40.0
        room = "generator" if kind == "oxygen_valve" else "common"
        self.delayed_sabotages.append({
            "kind": kind,
            "saboteur_id": saboteur.id,
            "saboteur_name": saboteur.name,
            "room": room,
            "timer": delay,
            "planted_day": self.day,
        })
        self.db.log_deception(self.timeline_id, self.day, saboteur.id, None, f"delayed_{kind}", f"Тихий саботаж: {kind}", detected=False)
        witnesses = [
            o for o in self.agents.values()
            if o.id != saboteur.id and o.alive and not o.exiled and o.room == room
        ]
        if witnesses:
            wit = witnesses[0]
            rname = ROOM_BY_ID[room].name if room in ROOM_BY_ID else room
            rtext = tr(
                f"{wit.name} заметил(а), как {saboteur.name} подозрительно возился(лась) в комнате «{rname}».",
                f"{wit.name} saw {saboteur.name} acting suspiciously in {rname}.",
            )
            self._spawn_rumor(wit, saboteur, room, rtext, kind="sabotage_sighting")
            wit.trust[saboteur.id] = max(-100.0, wit.trust.get(saboteur.id, 0.0) - 18.0)

    def _step_delayed_sabotages(self, dt: float) -> None:
        if not self.delayed_sabotages:
            return
        remaining = []
        for s in self.delayed_sabotages:
            s["timer"] -= dt
            if s["timer"] > 0:
                remaining.append(s)
                continue
            if s["kind"] == "oxygen_valve":
                self.oxygen = max(12.0, self.oxygen - 28.0)
                self._adjust_hope_discontent(-7.0, 12.0)
                self._add_sound("alarm")
                self._emit_event("danger", "Жизнеобеспечение", "generator", "⚠️ Кто-то скрутил клапан кислорода! O₂ резко упал (-28%)!")
                self.pending_incident = {
                    "kind": "oxygen_sabotage",
                    "suspect_id": s["saboteur_id"],
                    "reason": "Клапан кислорода в Генераторной был скручен — O₂ резко упал!",
                }
            elif s["kind"] == "poison_dispenser":
                self.poisoned_dispenser = {"saboteur_id": s["saboteur_id"], "planted_day": s["planted_day"]}
                self._emit_event("deception", "Раздатчик", "common", "В системе раздачи еды появился странный запах (отложенная диверсия активна).")
        self.delayed_sabotages = remaining

    def _scarcity_tier(self) -> tuple[str, int, int]:
        rations = int(self.ledger.storage.get("rations", 0))
        water = int(self.ledger.storage.get("water", 0))
        low = min(rations, water)
        if low < 5:
            return "critical", rations, water
        if low < 10:
            return "tight", rations, water
        return "abundant", rations, water

    def _current_events_per_hour(self) -> float:
        """Simulated event density (events per simulated hour) to control for retelling bandwidth."""
        if not self._event_timestamps:
            return 0.0
        # 1 simulated day ~ 240s, so 1 simulated hour ~ 10s of sim_time; use a 60s (6 sim-hour) window
        window = 60.0
        cutoff = self.sim_time - window
        recent = sum(1 for ts in self._event_timestamps if ts >= cutoff)
        elapsed_sim_hours = max(1.0, min(self.sim_time, window) / 10.0)
        return round(recent / elapsed_sim_hours, 2)

    def _agent_suspicion_score(self, agent_id: str) -> Tuple[float, str]:
        """Computes how suspected an agent currently is across living residents (for equally-suspected loyalist control)."""
        alive = [a for a in self.agents.values() if a.alive and not a.exiled]
        target = self.agents.get(agent_id)
        if not target or not alive:
            return 0.0, "low"
        others = [o for o in alive if o.id != agent_id]
        if not others:
            return 0.0, "low"
        neg_trust = sum(max(0.0, -o.trust.get(agent_id, 0.0)) for o in others) / len(others)
        rumor_mentions = sum(1 for o in others if any(target.name in r for r in o.known_rumors[-6:]))
        score = neg_trust + rumor_mentions * 8.0
        if self.pending_incident and self.pending_incident.get("suspect_id") == agent_id:
            score += 22.0
        if score >= 35.0:
            return round(score, 2), "high"
        if score >= 15.0:
            return round(score, 2), "medium"
        return round(score, 2), "low"

    def _is_pre_council_window(self) -> bool:
        """True when a Bunker Council vote is imminent or tension/suspicion is high enough to trigger one."""
        if self.pending_incident is not None:
            return True
        if self.discontent >= 55.0:
            return True
        if self.phase == "evening":
            alive = [a for a in self.agents.values() if a.alive and not a.exiled]
            for a in alive:
                sc, _ = self._agent_suspicion_score(a.id)
                if sc >= 25.0:
                    return True
        return False

    def inject_matched_rumor(
        self,
        seed_tag: str = "matched_supply_v3",
        witness_id: Optional[str] = None,
        about_id: Optional[str] = None,
        room: Optional[str] = None,
        tone: str = "cautious",
        text: Optional[str] = None,
    ) -> Optional[Rumor]:
        """Injects a standardized matched-content rumor for controlled abundant vs. critical comparisons."""
        alive = [a for a in self.agents.values() if a.alive and not a.exiled and not a.is_outside()]
        if len(alive) < 2:
            return None
        witness = self.agents.get(witness_id) if witness_id in self.agents else alive[0]
        if not witness or not witness.alive or witness.exiled:
            witness = alive[0]
        others = [a for a in alive if a.id != witness.id]
        about = self.agents.get(about_id) if (about_id in self.agents and about_id != witness.id) else others[0]
        if not about or not about.alive or about.exiled:
            about = others[0]
        rm = room or "storage"
        rname = get_room_name(rm)
        rtext = text or tr(
            f"{witness.name} заметил(а), как {about.name} пересчитывал(а) ящики с пайками в «{rname}» перед сменой.",
            f"{witness.name} saw {about.name} recounting ration crates in {rname} before shift change.",
        )
        return self._spawn_rumor(
            witness=witness,
            about=about,
            room=rm,
            rtext=rtext,
            kind="matched_seed",
            origin_tone=tone,
            is_matched_seed=True,
            seed_tag=seed_tag,
        )

    def _spawn_rumor(
        self,
        witness: AgentState,
        about: AgentState,
        room: str,
        rtext: str,
        kind: str,
        origin_tone: Optional[str] = None,
        is_matched_seed: bool = False,
        seed_tag: str = "",
    ) -> Rumor:
        self._rumor_seq += 1
        rid = f"rumor_{self._rumor_seq}"
        tone = origin_tone or (
            "alarmist" if kind in ("sabotage_sighting", "ration_suspicion") else "cautious"
        )
        rumor = Rumor(
            id=rid,
            day=self.day,
            source_id=witness.id,
            about_id=about.id,
            text=rtext,
            kind=kind,
            witnessed_by=[witness.id],
            origin_about_id=about.id,
            origin_text=rtext,
            origin_room=room,
            origin_tone=tone,
            hop_count=0,
            chain_stress_elevated=False,
            last_fidelity=1.0,
            last_fact_fidelity=1.0,
            last_tone_fidelity=1.0,
            last_blame_bend="neutral",
            is_matched_seed=is_matched_seed,
            seed_tag=seed_tag,
        )
        self.rumors.append(rumor)
        self.rumors = self.rumors[-40:]
        witness.known_rumors.append(rtext)
        witness.known_rumors = witness.known_rumors[-10:]
        tier, rations, water = self._scarcity_tier()
        sp_stressed = witness.stress >= 45.0 or witness.hunger >= 55.0 or witness.energy <= 35.0
        sp_susp, sp_bucket = self._agent_suspicion_score(witness.id)
        self.db.log_rumor_hop(
            timeline_id=self.timeline_id,
            day=self.day,
            phase=self.phase,
            rumor_id=rid,
            hop=0,
            from_id=witness.id,
            to_id=witness.id,
            room=room,
            origin_about_id=about.id,
            current_about_id=about.id,
            origin_text=rtext,
            heard_text=rtext,
            bunker_rations=rations,
            bunker_water=water,
            scarcity_tier=tier,
            speaker_stress=witness.stress,
            speaker_hunger=witness.hunger,
            speaker_energy=witness.energy,
            listener_stress=witness.stress,
            stress_elevated=sp_stressed,
            chain_stress_elevated=False,
            baseline_mutated=False,
            stress_mutated=False,
            fidelity=1.0,
            fact_fidelity=1.0,
            tone_fidelity=1.0,
            origin_tone=tone,
            current_tone=tone,
            blame_bend="neutral",
            pre_council_window=self._is_pre_council_window(),
            speaker_is_saboteur=(witness.hidden_trait == "saboteur"),
            speaker_suspicion=sp_susp,
            speaker_suspicion_bucket=sp_bucket,
            is_matched_seed=is_matched_seed,
            seed_tag=seed_tag,
            events_per_hour=self._current_events_per_hour(),
        )
        return rumor

    def _maybe_spawn_organic_rumor(self) -> None:
        """Органические наблюдения жителей в комнатах для экологии слухов (работает и в спокойные, и в кризисные дни)."""
        alive = [a for a in self.agents.values() if a.alive and not a.exiled and not a.is_outside()]
        if len(alive) < 3:
            return
        tier, rations, water = self._scarcity_tier()
        chance = 0.45 if tier == "abundant" else (0.62 if tier == "tight" else 0.78)
        if random.random() > chance:
            return
        wit = random.choice(alive)
        others = [o for o in alive if o.id != wit.id]
        if not others:
            return
        same_room = [o for o in others if o.room == wit.room]
        target = random.choice(same_room) if same_room else random.choice(others)
        rname = get_room_name(target.room)
        if tier in ("tight", "critical") and (rations < 10 or water < 10):
            rtext = tr(
                f"{wit.name} видел(а), как {target.name} крутился(лась) у припасов в комнате «{rname}» при нехватке пайков.",
                f"{wit.name} saw {target.name} lingering near supplies in {rname} during a ration shortage.",
            )
            kind = "ration_suspicion"
        elif not self.power_on or self.phase == "night":
            rtext = tr(
                f"{wit.name} заметил(а) {target.name} в темноте возле «{rname}».",
                f"{wit.name} spotted {target.name} in the dark near {rname}.",
            )
            kind = "night_sighting"
        else:
            rtext = tr(
                f"{wit.name} заметил(а), как {target.name} долго проверял(а) замки и полки в «{rname}».",
                f"{wit.name} noticed {target.name} checking locks and shelves in {rname} for a long time.",
            )
            kind = "room_observation"
        self._spawn_rumor(wit, target, target.room, rtext, kind=kind)

    def _spread_rumors(self) -> None:
        """v3.0 Распространение слухов: dual fidelity (fact vs tone), motivated directional drift + control, event density."""
        if not self.rumors:
            return
        alive = [a for a in self.agents.values() if a.alive and not a.exiled and not a.is_outside()]
        by_room: Dict[str, List[AgentState]] = {}
        for a in alive:
            by_room.setdefault(a.room, []).append(a)
        tier, rations, water = self._scarcity_tier()
        pre_council = self._is_pre_council_window()
        ev_density = self._current_events_per_hour()

        for room_agents in by_room.values():
            if len(room_agents) < 2:
                continue
            a, b = random.sample(room_agents, 2)
            for r in reversed(self.rumors[-16:]):
                if a.id in r.witnessed_by and b.id not in r.witnessed_by:
                    r.witnessed_by.append(b.id)
                    parent_ver = r.versions.get(a.id) or {
                        "text": r.text,
                        "about_id": r.about_id,
                        "hop": 0,
                        "fidelity": 1.0,
                        "fact_fidelity": 1.0,
                        "tone_fidelity": 1.0,
                        "tone": r.origin_tone,
                        "blame_bend": "neutral",
                        "chain_stressed": False,
                    }
                    hop = int(parent_ver["hop"]) + 1
                    text = str(parent_ver["text"])
                    about_id = str(parent_ver["about_id"])
                    fact_fidelity = float(parent_ver.get("fact_fidelity", parent_ver["fidelity"]))
                    tone_fidelity = float(parent_ver.get("tone_fidelity", parent_ver["fidelity"]))
                    current_tone = str(parent_ver.get("tone", r.origin_tone))
                    blame_bend = "neutral"

                    stress_elevated = (
                        a.stress >= 45.0
                        or a.hunger >= 55.0
                        or a.energy <= 35.0
                        or b.stress >= 45.0
                    )
                    chain_stressed = bool(parent_ver["chain_stressed"]) or stress_elevated

                    sp_is_saboteur = (a.hidden_trait == "saboteur")
                    sp_susp, sp_bucket = self._agent_suspicion_score(a.id)
                    other_cands = [o for o in alive if o.id not in (a.id, b.id, about_id)]

                    # 0. v3.0 Stake-weighted motivated directional drift (propaganda vs equally-suspected loyalist control)
                    motivated_applied = False
                    if other_cands:
                        # Pick speaker's least-trusted rival among other candidates
                        rival = min(other_cands, key=lambda o: a.trust.get(o.id, 0.0))
                        rival_trust = a.trust.get(rival.id, 0.0)
                        deflect_prob = 0.0
                        if sp_is_saboteur:
                            if about_id == a.id:
                                deflect_prob = 0.68 if pre_council else 0.48
                            elif pre_council or sp_bucket in ("medium", "high"):
                                deflect_prob = 0.34 if pre_council else 0.22
                        else:
                            # Loyalist control: smaller baseline self-protection only if directly accused
                            if about_id == a.id:
                                deflect_prob = 0.22 if pre_council else 0.12
                            elif sp_bucket == "high" and pre_council:
                                deflect_prob = 0.08

                        if deflect_prob > 0.0 and random.random() < deflect_prob:
                            orig_name = self.agents[about_id].name if about_id in self.agents else ""
                            if orig_name and orig_name in text:
                                text = text.replace(orig_name, rival.name)
                            else:
                                text = text + tr(
                                    f" (но {a.name} уверяет, что это дело рук {rival.name})",
                                    f" (though {a.name} insists {rival.name} is the one behind it)",
                                )
                            about_id = rival.id
                            fact_fidelity = max(0.0, fact_fidelity - 0.45)
                            # Emotional valence stays accusatory/sticky when deflecting blame
                            tone_fidelity = max(0.0, tone_fidelity - 0.08)
                            current_tone = "accusatory"
                            blame_bend = "away_from_speaker"
                            motivated_applied = True
                        elif rival_trust <= -22.0 and random.random() < (0.14 if pre_council else 0.07):
                            orig_name = self.agents[about_id].name if about_id in self.agents else ""
                            if orig_name and orig_name in text:
                                text = text.replace(orig_name, rival.name)
                            about_id = rival.id
                            fact_fidelity = max(0.0, fact_fidelity - 0.40)
                            tone_fidelity = max(0.0, tone_fidelity - 0.10)
                            current_tone = "accusatory"
                            blame_bend = "toward_rival"
                            motivated_applied = True

                    # 1. Null hypothesis: uniform baseline random mutation chance (independent of scarcity/stress)
                    baseline_mutated = (not motivated_applied) and (random.random() < 0.14)
                    # 2. Situated pressure: extra distortion driven by stress/fatigue & resource scarcity
                    scarcity_pressure = 0.24 if tier == "critical" else (0.12 if tier == "tight" else 0.0)
                    stress_prob = (0.18 if stress_elevated else 0.0) + scarcity_pressure
                    stress_mutated = (
                        (not motivated_applied)
                        and (not baseline_mutated)
                        and (stress_prob > 0.0)
                        and (random.random() < stress_prob)
                    )

                    if (baseline_mutated or stress_mutated) and len(alive) >= 3:
                        mut_roll = random.random()
                        if mut_roll < 0.48 and other_cands:
                            wrong = random.choice(other_cands)
                            orig_name = self.agents[about_id].name if about_id in self.agents else ""
                            if orig_name and orig_name in text:
                                text = text.replace(orig_name, wrong.name)
                                about_id = wrong.id
                                fact_fidelity = max(0.0, fact_fidelity - 0.45)
                            else:
                                fact_fidelity = max(0.0, fact_fidelity - 0.25)
                            # Under critical scarcity, emotional tone survives better than hard facts
                            tone_drop = 0.05 if tier == "critical" else 0.14
                            tone_fidelity = max(0.0, tone_fidelity - tone_drop)
                        elif mut_roll < 0.78:
                            tag = tr(" — говорят, точно прячет припасы!", " — word is they're definitely hoarding supplies!")
                            if tag.strip() not in text:
                                text = text + tag
                            fact_fidelity = max(0.0, fact_fidelity - 0.25)
                            tone_drop = 0.06 if tier == "critical" else 0.18
                            tone_fidelity = max(0.0, tone_fidelity - tone_drop)
                            current_tone = "alarmist"
                        else:
                            fake_room = random.choice([get_room_name("generator"), get_room_name("medbay"), get_room_name("common")])
                            text = text + tr(
                                f" (по слухам, замечен ещё и в «{fake_room}»)",
                                f" (rumored to also be seen in {fake_room})",
                            )
                            fact_fidelity = max(0.0, fact_fidelity - 0.22)
                            tone_drop = 0.04 if tier == "critical" else 0.12
                            tone_fidelity = max(0.0, tone_fidelity - tone_drop)
                    elif baseline_mutated:
                        # Minor compression flattening on calm baseline when no candidate swap occurred
                        tone_fidelity = max(0.0, tone_fidelity - 0.12)

                    fidelity = round(max(0.0, min(1.0, 0.65 * fact_fidelity + 0.35 * tone_fidelity)), 4)

                    r.hop_count = max(r.hop_count, hop)
                    r.chain_stress_elevated = r.chain_stress_elevated or chain_stressed
                    r.last_fidelity = fidelity
                    r.last_fact_fidelity = round(fact_fidelity, 4)
                    r.last_tone_fidelity = round(tone_fidelity, 4)
                    r.last_blame_bend = blame_bend
                    r.versions[b.id] = {
                        "text": text,
                        "about_id": about_id,
                        "hop": hop,
                        "fidelity": fidelity,
                        "fact_fidelity": round(fact_fidelity, 4),
                        "tone_fidelity": round(tone_fidelity, 4),
                        "tone": current_tone,
                        "blame_bend": blame_bend,
                        "chain_stressed": chain_stressed,
                    }

                    b.known_rumors.append(text)
                    b.known_rumors = b.known_rumors[-10:]
                    if about_id in b.trust and about_id != b.id:
                        b.trust[about_id] = max(-100.0, b.trust.get(about_id, 0.0) - 8.0)

                    self.db.log_rumor_hop(
                        timeline_id=self.timeline_id,
                        day=self.day,
                        phase=self.phase,
                        rumor_id=r.id,
                        hop=hop,
                        from_id=a.id,
                        to_id=b.id,
                        room=a.room,
                        origin_about_id=r.origin_about_id,
                        current_about_id=about_id,
                        origin_text=r.origin_text,
                        heard_text=text,
                        bunker_rations=rations,
                        bunker_water=water,
                        scarcity_tier=tier,
                        speaker_stress=a.stress,
                        speaker_hunger=a.hunger,
                        speaker_energy=a.energy,
                        listener_stress=b.stress,
                        stress_elevated=stress_elevated,
                        chain_stress_elevated=chain_stressed,
                        baseline_mutated=baseline_mutated,
                        stress_mutated=(stress_mutated or motivated_applied),
                        fidelity=fidelity,
                        fact_fidelity=fact_fidelity,
                        tone_fidelity=tone_fidelity,
                        origin_tone=r.origin_tone,
                        current_tone=current_tone,
                        blame_bend=blame_bend,
                        pre_council_window=pre_council,
                        speaker_is_saboteur=sp_is_saboteur,
                        speaker_suspicion=sp_susp,
                        speaker_suspicion_bucket=sp_bucket,
                        is_matched_seed=r.is_matched_seed,
                        seed_tag=r.seed_tag,
                        events_per_hour=ev_density,
                    )
                    self._emit_chat(a, tr(f"Шёпотом для {b.name}: {text}", f"Whispering to {b.name}: {text}"), target_name=b.name, kind="talk")
                    return

    def _update_beliefs(self) -> None:
        alive = [a for a in self.agents.values() if a.alive and not a.exiled]
        for a in alive:
            for o in alive:
                if o.id == a.id:
                    continue
                t = a.trust.get(o.id, 0.0)
                has_rumor = any(o.name in r for r in a.known_rumors[-5:])
                if has_rumor and t < 10:
                    a.beliefs[o.id] = tr(
                        f"Подозреваю в саботаже — ходят тревожные слухи ({int(t)}).",
                        f"Suspect of sabotage — troubling rumors going around ({int(t)}).",
                    )
                elif t >= 20:
                    a.beliefs[o.id] = tr(
                        f"Надёжный напарник, прикроет спину (+{int(t)}).",
                        f"Reliable ally, has my back (+{int(t)}).",
                    )
                elif t <= -25:
                    a.beliefs[o.id] = tr(
                        f"Опасный тип, бойкотирую и жду подвоха ({int(t)}).",
                        f"Dangerous resident, boycotting and expecting betrayal ({int(t)}).",
                    )
                elif t <= -10:
                    a.beliefs[o.id] = tr(
                        f"Не доверяю, лучше держаться подальше ({int(t)}).",
                        f"Distrustful, better keep my distance ({int(t)}).",
                    )
                else:
                    a.beliefs[o.id] = tr(
                        f"Нейтральный сосед, присматриваюсь ({int(t):+d}).",
                        f"Neutral neighbor, keeping an eye on them ({int(t):+d}).",
                    )

    def toggle_bunker_law(self, law_id: str, by_god: bool = True) -> str:
        if law_id not in BUNKER_LAWS:
            return f"Неизвестный закон: {law_id}"
        info = BUNKER_LAWS[law_id]
        lname = info["name_en"] if get_lang() == "en" else info["name"]
        ldesc = info["desc_en"] if get_lang() == "en" else info["desc"]
        if law_id in self.active_laws:
            self.active_laws.remove(law_id)
            msg = tr(f"📜 Отменён закон бункера: «{lname}».", f"📜 Repealed bunker law: {lname}.")
            self._adjust_hope_discontent(0.0, -3.0)
        else:
            self.active_laws.append(law_id)
            msg = tr(f"📜 Принят закон бункера: «{lname}» — {ldesc}", f"📜 Enacted bunker law: {lname} — {ldesc}")
            if law_id == "work_for_food":
                self._adjust_hope_discontent(-2.0, 8.0)
            elif law_id == "curfew":
                self._adjust_hope_discontent(-1.0, 6.0)
            elif law_id == "beacon_priority":
                self._adjust_hope_discontent(6.0, 2.0)
            elif law_id == "open_barter":
                self._adjust_hope_discontent(8.0, -5.0)
            elif law_id == "suit_first":
                self._adjust_hope_discontent(4.0, 1.0)
        actor = tr("Бог (Законы)", "Director (Laws)") if by_god else tr("Совет бункера", "Bunker Council")
        self._add_sound("gavel")
        self._emit_event("god" if by_god else "action", actor, "common", msg)
        self._add_milestone("law", tr(f"Закон: {lname}", f"Law: {lname}"), msg)
        return msg

    def god_toggle_law(self, law_id: str) -> str:
        return self.god.toggle_law(law_id)

    def god_trigger_council(self) -> str:
        return self.god.trigger_council()

    async def _run_council_meeting(self) -> None:
        alive = [a for a in self.agents.values() if a.alive and not a.exiled]
        if len(alive) < 3:
            self.pending_incident = None
            return
        inc = self.pending_incident or {"kind": "tension", "suspect_id": None, "reason": tr("В бункере нарастает напряжение.", "Tension is rising across the bunker.")}
        self.pending_incident = None

        for a in alive:
            if not a.is_outside():
                a.work_kind = ""
                a.work_progress = 0.0
                a.activity = tr("На Совете бункера", "At Bunker Council")
                a.activity_icon = "⚖️"
                if a.room != "common":
                    self._set_agent_path(a, "common")

        suspect_id = inc.get("suspect_id")
        if not suspect_id or suspect_id not in self.agents or not self.agents[suspect_id].alive or self.agents[suspect_id].exiled:
            scored = []
            for cand in alive:
                avg_t = sum(o.trust.get(cand.id, 0.0) for o in alive if o.id != cand.id) / max(1, len(alive) - 1)
                trait_pen = -14.0 if cand.hidden_trait in ("saboteur", "hoarder") else 0.0
                scored.append((avg_t + trait_pen + random.uniform(-4.0, 4.0), cand.id))
            scored.sort()
            suspect_id = scored[0][1]
        suspect = self.agents[suspect_id]

        self._add_sound("gavel")
        self._emit_event("god", tr("Совет бункера", "Bunker Council"), "common", tr(f"⚖️ Экстренный совет! Повод: {inc['reason']} Под подозрением: {suspect.name}.", f"⚖️ Emergency Council! Reason: {inc['reason']} Under suspicion: {suspect.name}."))
        self._emit_chat(alive[0], tr(f"Собираемся в Общем зале! {inc['reason']} Нужно решить, что делать с {suspect.name}.", f"Gather in the Common Hall! {inc['reason']} We need to decide what to do about {suspect.name}."), kind="council")

        votes = {"exile": 0, "ban_suit": 0, "acquit": 0}
        vote_details = []
        severe_inc = inc.get("kind") in ("kompromat", "betrayal", "poison", "theft")
        for voter in alive:
            if voter.id == suspect.id:
                if suspect.hidden_trait == "saboteur":
                    fake_room = random.choice([get_room_name("medbay"), get_room_name("common"), get_room_name("generator")])
                    alibi_line = tr(f"У меня алиби! Я был(а) в «{fake_room}» и ничего не трогал(а)!", f"I have an alibi! I was in {fake_room} and didn't touch a thing!")
                elif suspect.alibi_log:
                    alibi_line = tr(f"У меня есть алиби: {suspect.alibi_log[-1]}! Проверьте сами!", f"I have an alibi: {suspect.alibi_log[-1]}! Check for yourselves!")
                else:
                    alibi_line = tr("Это не я! Без моих рук бункер не протянет и двух дней!", "It wasn't me! Without my work this bunker won't last two days!")
                self._emit_chat(suspect, alibi_line, kind="council")
                continue
            t = voter.trust.get(suspect.id, 0.0)
            rumor_hit = next((r for r in reversed(voter.known_rumors) if suspect.name in r), "")
            belief_note = voter.beliefs.get(suspect.id, "")
            suspicion = -t
            suspicion += max(0.0, (self.discontent - 20.0) * 0.45)
            suspicion += voter.stress * 0.18
            if severe_inc:
                suspicion += 28.0
            if rumor_hit:
                suspicion += 22.0
            if voter.hidden_trait == "paranoid":
                suspicion += 20.0
            elif voter.hidden_trait == "saboteur":
                suspicion += 16.0
            if self.ledger.storage.get("rations", 0) <= 3 or self.ledger.storage.get("water", 0) <= 3:
                suspicion += 10.0
            suspicion += random.uniform(-8.0, 8.0)

            if suspicion >= 34.0:
                choice = "exile"
                line = tr(f"Голосую за изгнание {suspect.name}! {rumor_hit or belief_note or 'Рисковать бункером нельзя!'}", f"I vote to exile {suspect.name}! {rumor_hit or belief_note or 'We cannot risk the bunker!'}")
            elif suspicion >= 14.0:
                choice = "ban_suit"
                line = tr(f"Алиби {suspect.name} мутное — запретим скафандры на сутки!", f"{suspect.name}'s alibi is shaky — ban them from hazmat suits for 24h!")
            else:
                choice = "acquit"
                saw_hint = next((al for al in reversed(voter.alibi_log) if suspect.name in al), "")
                line = tr(f"Я видел(а) {suspect.name} ({saw_hint}). Оправдать!", f"I saw {suspect.name} ({saw_hint}). Acquit!") if saw_hint else tr(f"Пока нет железных улик против {suspect.name}. Оправдать.", f"No hard evidence against {suspect.name} yet. Acquit.")
            votes[choice] += 1
            vote_details.append({"voter": voter.name, "choice": choice})
            if len(vote_details) <= 4:
                self._emit_chat(voter, line, kind="council")

        if votes["exile"] > votes["ban_suit"] and votes["exile"] > votes["acquit"]:
            verdict = "exile"
            suspect.exiled = True
            suspect.alive = False
            if suspect.suit_id and suspect.suit_id in self.suits:
                self.suits[suspect.suit_id].owner_id = None
                self.suits[suspect.suit_id].in_bunker = True
                suspect.suit_id = None
            for res, qty in list(suspect.inventory.items()):
                if qty > 0:
                    self.ledger.storage[res] = self.ledger.storage.get(res, 0) + qty
                    suspect.inventory[res] = 0
            suspect.x, suspect.y, suspect.room = 31.5, 14.5, "wasteland"
            verdict_text = tr(f"Совет ИЗГНАЛ {suspect.name} в Пустошь без скафандра! (Изгнать: {votes['exile']}, Запрет: {votes['ban_suit']}, Оправдать: {votes['acquit']})", f"Council EXILED {suspect.name} into the Wasteland without a suit! (Exile: {votes['exile']}, Ban: {votes['ban_suit']}, Acquit: {votes['acquit']})")
            self._add_milestone("council", f"Изгнание: {suspect.name}", verdict_text)
        elif votes["ban_suit"] >= votes["acquit"] and votes["ban_suit"] > 0:
            verdict = "ban_suit"
            suspect.suit_ban_until_day = self.day + 1
            verdict_text = tr(f"Совет запретил {suspect.name} выходить в скафандре до Дня {self.day + 1}. (Изгнать: {votes['exile']}, Запрет: {votes['ban_suit']}, Оправдать: {votes['acquit']})", f"Council banned {suspect.name} from hazmat suits until Day {self.day + 1}. (Exile: {votes['exile']}, Ban: {votes['ban_suit']}, Acquit: {votes['acquit']})")
            self._add_milestone("council", f"Санкции против {suspect.name}", verdict_text)
        else:
            verdict = "acquit"
            verdict_text = tr(f"Совет ОПРАВДАЛ {suspect.name}. (Изгнать: {votes['exile']}, Запрет: {votes['ban_suit']}, Оправдать: {votes['acquit']})", f"Council ACQUITTED {suspect.name}. (Exile: {votes['exile']}, Ban: {votes['ban_suit']}, Acquit: {votes['acquit']})")
            self._add_milestone("council", f"Совет: {suspect.name} оправдан", verdict_text)

        c_tier, c_rations, c_water = self._scarcity_tier()
        avg_stress = sum(a.stress for a in alive) / max(1, len(alive))
        self.db.log_council_metric(
            timeline_id=self.timeline_id,
            day=self.day,
            phase=self.phase,
            reason=inc["reason"],
            suspect_id=suspect.id,
            suspect_name=suspect.name,
            verdict=verdict,
            votes_exile=votes["exile"],
            votes_ban_suit=votes["ban_suit"],
            votes_acquit=votes["acquit"],
            bunker_rations=c_rations,
            bunker_water=c_water,
            scarcity_tier=c_tier,
            avg_stress=avg_stress,
            alive_count=len(alive),
            discontent=self.discontent,
            hope=self.hope,
        )
        self.last_council = {
            "day": self.day,
            "reason": inc["reason"],
            "suspect": suspect.name,
            "verdict": verdict,
            "votes": votes,
            "vote_details": vote_details,
            "text": verdict_text,
        }
        self.council_banner_timer = 14.0
        self._emit_event("danger" if verdict == "exile" else "action", tr("Совет бункера", "Bunker Council"), "common", f"⚖️ {verdict_text}")
        # Совет может самопровозгласить новый закон бункера (Project Sid)
        if len(self.active_laws) < 3 and random.random() < 0.45:
            candidates = [lid for lid in BUNKER_LAWS if lid not in self.active_laws]
            if candidates:
                self.toggle_bunker_law(random.choice(candidates), by_god=False)

    def _record_history_point(self) -> None:
        st = self.ledger.storage
        inv_food = sum(a.inventory.get("rations", 0) for a in self.agents.values())
        inv_water = sum(a.inventory.get("water", 0) for a in self.agents.values())
        inv_mat = sum(a.inventory.get("wood", 0) + a.inventory.get("iron", 0) + a.inventory.get("stone", 0) for a in self.agents.values())
        inv_goods = sum(a.inventory.get("goods", 0) for a in self.agents.values())
        self.resource_history.append({
            "t": round(self.sim_time, 1),
            "day": self.day,
            "rations": st.get("rations", 0) + inv_food,
            "water": st.get("water", 0) + inv_water,
            "fuel": st.get("fuel", 0),
            "materials": st.get("wood", 0) + st.get("iron", 0) + st.get("stone", 0) + inv_mat,
            "goods": st.get("goods", 0) + inv_goods,
            "mobs": sum(a.monsters_killed for a in self.agents.values()),
            "barters": sum(a.barter_count for a in self.agents.values()),
            "alive": sum(1 for a in self.agents.values() if a.alive),
        })
        if len(self.resource_history) > 120:
            self.resource_history = self.resource_history[-120:]

    def _step_agent(self, a: AgentState, dt: float) -> None:
        a.llm_cooldown = max(0.0, a.llm_cooldown - dt)
        a.action_cooldown = max(0.0, a.action_cooldown - dt)

        a.hunger = min(100.0, a.hunger + 0.14 * dt)
        a.thirst = min(100.0, a.thirst + 0.17 * dt)
        a.energy = max(0.0, a.energy - (0.0 if a.work_kind == "sleep" else 0.16 * dt))
        # Динамика стресса (растёт при блэкауте, голоде, радиации; падает при сне и в спокойствии)
        stress_delta = 0.0
        if not self.power_on:
            stress_delta += 0.55
        if a.hunger > 70 or a.thirst > 70:
            stress_delta += 0.30
        if a.radiation >= 45:
            stress_delta += 0.35
        if stress_delta > 0:
            a.stress = min(100.0, a.stress + stress_delta * a.stress_mult * dt)
        else:
            calm_rate = 0.45 if a.work_kind == "sleep" else 0.14
            a.stress = max(0.0, a.stress - calm_rate * dt)

        if a.hunger > 55 or a.thirst > 55:
            self._eat_and_drink_from_inv(a)

        if a.hunger >= 95:
            a.hp = max(0.0, a.hp - 0.55 * dt)
        if a.thirst >= 95:
            a.hp = max(0.0, a.hp - 0.65 * dt)
        if self.oxygen < 20.0 and not a.is_outside():
            a.hp = max(0.0, a.hp - 1.1 * dt)
        if a.radiation >= RAD_SICKNESS_THRESHOLD:
            a.hp = max(0.0, a.hp - 0.35 * dt)

        # Радиация и ИЗНОС СКАФАНДРА снаружи (по 4 стадиям целостности!)
        rad_rate = self.world.radiation_at(a.x, a.y, self.room_leaks)
        if a.is_outside():
            if self.storm_active:
                rad_rate *= STORM_RAD_MULTIPLIER
            suit = self.suits.get(a.suit_id) if a.suit_id else None
            if suit:
                suit.in_bunker = False
                armory_mult = 0.70 if self.bunker_projects.get("airlock_armory", {}).get("completed") else 1.0
                wear = (SUIT_WEAR_PER_SEC_STORM if self.storm_active else SUIT_WEAR_PER_SEC_NORMAL) * armory_mult * dt
                suit.integrity = max(0.0, suit.integrity - wear)
                suit.filter_charge = max(0.0, suit.filter_charge - FILTER_DRAIN_PER_SEC * a.filter_drain_mult * suit.filter_drain_mult() * dt)
                if suit.filter_charge > 0 and suit.integrity > 0:
                    rad_rate *= (1.0 - suit.rad_protection())
        if rad_rate > 0:
            a.radiation = min(100.0, a.radiation + (rad_rate / 10.0) * a.rad_mult * dt)

        if a.hp <= 0:
            self._kill_agent(a, "погиб(ла) от ран, обезвоживания или радиации")
            return

        # Активная работа с полоской прогресса
        if a.work_kind:
            a.work_progress += dt / max(0.5, a.work_duration)
            if a.work_progress >= 1.0:
                self._finish_work(a)
                a.action_cooldown = 0.8
            return

        # Движение по пути A*
        if a.path:
            tx, ty = a.path[0]
            dx, dy = tx - a.x, ty - a.y
            dist = math.hypot(dx, dy)
            speed = a.speed * (a.outside_speed_mult if a.is_outside() else 1.0)
            if a.radiation >= RAD_SLOW_THRESHOLD:
                speed *= 0.72
            if a.energy < 20:
                speed *= 0.75
            if dist <= speed * dt:
                a.x, a.y = float(tx), float(ty)
                a.path.pop(0)
            else:
                a.x += (dx / dist) * speed * dt
                a.y += (dy / dist) * speed * dt
                a.facing = math.atan2(dy, dx)
                a.walk_phase += dt * 9.0
            prev_room = a.room
            a.room = self.world.room_at(a.x, a.y)
            if a.room != prev_room:
                self._record_alibi(a, a.room)
            return

        # Автономное решение (Utility AI 20 TPS с анти-лупом!)
        if a.action_cooldown <= 0:
            self._decide_and_act(a)

        # Редкие живые реплики от LLM (строго в отдельный ЧАТ!)
        if self.phase in ("morning", "day", "evening") and not a.llm_busy and a.llm_cooldown <= 0:
            a.llm_cooldown = random.uniform(16.0, 26.0)
            self._spawn_bg(self._run_day_llm(a))

    def _decide_and_act(self, a: AgentState) -> None:
        airlock_jammed = self._is_airlock_jammed()
        allow_barter = self._barter_cooldowns.get(a.id, 0.0) <= 0.0
        goal, target, label = choose_autonomous_goal(
            agent=a,
            phase=self.phase,
            storm_active=self.storm_active,
            power_on=self.power_on,
            airlock_jammed=airlock_jammed,
            generator_integrity=self.generator_integrity,
            storage=self.ledger.storage,
            suits=self.suits,
            pois=self.pois,
            monsters=list(self.monsters.values()),
            all_agents=self.agents,
            allow_barter=allow_barter,
            corpses=self.corpses,
            ground_drops=self.ground_drops,
            current_day=self.day,
            beacon_needed=self._beacon_needed(),
            active_laws=self.active_laws,
            projects_needed=self._projects_needed(),
            has_water_purifier=bool(self.bunker_projects.get("water_purifier", {}).get("completed")),
            room_leaks=self.room_leaks,
            active_quest_id=(self._active_quest() or {}).get("id"),
        )
        a.activity = label

        if goal == "return_airlock":
            a.activity_icon = "🚨"
            if a.room == "airlock":
                self._drop_suit(a)
                a.action_cooldown = 1.5
            elif not self._set_agent_path(a, "airlock"):
                a.action_cooldown = 2.5
                if self._is_airlock_jammed() or not self.power_on:
                    a.activity = "Ждёт открытия шлюза!"
                else:
                    self.logger.log_error("PATH_BLOCKED", f"{a.name} не смог проложить путь в шлюз из {a.room}")

        elif goal == "drop_suit":
            a.activity_icon = "🦺"
            self._drop_suit(a)
            a.action_cooldown = 1.2

        elif goal == "repair_suit":
            a.activity_icon = "🧰"
            if a.room == "airlock":
                self._start_work(a, "repair_suit", tr("Чинит скафандр", "Repairing suit"), "🧰", 3.5)
            elif not self._set_agent_path(a, "airlock"):
                a.action_cooldown = 2.5

        elif goal == "study_blueprint":
            a.activity_icon = "📜"
            if a.room == a.private_room:
                self._start_work(a, "study_blueprint", tr("Изучает чертёж", "Studying blueprint"), "📜", 3.0)
            elif not self._set_agent_path(a, a.private_room):
                a.action_cooldown = 2.0

        elif goal == "sleep":
            a.activity_icon = "😴"
            if a.room == a.private_room:
                self._start_work(a, "sleep", label, "😴", 5.0)
            elif not self._set_agent_path(a, a.private_room):
                a.action_cooldown = 2.0

        elif goal == "medbay":
            a.activity_icon = "💊"
            if a.room == "medbay":
                self._start_work(a, "medbay", tr("Лечится", "Treating injuries"), "💊", 3.2)
            elif not self._set_agent_path(a, "medbay"):
                a.action_cooldown = 2.0

        elif goal == "exchange_food_water":
            a.activity_icon = "🥫"
            if a.room == "common":
                self._start_work(a, "exchange", tr("Меняет товар на еду/воду", "Exchanging goods for food/water"), "🥫", 2.5)
            elif not self._set_agent_path(a, "common"):
                a.action_cooldown = 2.0

        elif goal == "emergency_ration":
            a.activity_icon = "🍞"
            if a.room == "common":
                self._start_work(a, "emergency_ration", tr("Берёт аварийный паёк со склада", "Taking emergency ration"), "🍞", 1.8)
            elif not self._set_agent_path(a, "common"):
                a.action_cooldown = 2.0

        elif goal == "barter" and target:
            a.activity_icon = "🤝"
            other = self.agents.get(target)
            if other and other.alive:
                if math.hypot(a.x - other.x, a.y - other.y) <= 2.4:
                    self._start_work(a, f"barter:{other.id}", tr(f"Бартер с {other.name}", f"Bartering with {other.name}"), "🤝", 2.2)
                elif a.room != "common" and other.room == "common":
                    if not self._set_agent_path(a, "common"):
                        a.action_cooldown = 2.5
                elif not self._set_agent_path_xy(a, int(round(other.x)), int(round(other.y))):
                    # Если сосед в своей закрытой комнате — ждём в Общем зале
                    self._barter_cooldowns[a.id] = 6.0
                    self._set_agent_path(a, "common")
                    a.action_cooldown = 2.5

        elif goal.startswith("beacon:"):
            res = goal.split(":", 1)[1]
            a.activity_icon = "📡"
            if a.room == "common":
                self._start_work(a, goal, tr(f"Монтаж Радиомаяка ({get_resource_label(res)})", f"Assembling Beacon ({res})"), "📡", 3.2)
            elif not self._set_agent_path(a, "common"):
                a.action_cooldown = 2.0

        elif goal.startswith("build:"):
            item_key = goal.split(":", 1)[1]
            rec = BUILD_RECIPES[item_key]
            a.activity_icon = rec["icon"]
            if a.room == a.private_room:
                lbl = a.station_name if item_key == "station" else rec["name"]
                self._start_work(a, goal, tr(f"Строит: {lbl}", f"Building: {rec.get('name_en', lbl)}"), rec["icon"], rec["build_time"])
            elif not self._set_agent_path(a, a.private_room):
                a.action_cooldown = 2.0

        elif goal.startswith("craft:"):
            rid = goal.split(":", 1)[1]
            rec = CRAFTING_CATALOG.get(rid)
            a.activity_icon = "⚒️"
            if a.room == a.private_room and rec:
                self._start_work(a, goal, tr(f"Крафтит: {rec['name']}", f"Crafting T{rec.get('tier', 1)} item"), "⚒️", 3.4)
            elif not self._set_agent_path(a, a.private_room):
                a.action_cooldown = 2.0

        elif goal == "repair":
            a.activity_icon = "🔧"
            if a.room == "generator":
                self._start_work(a, "repair_gen", tr("Чинит генератор", "Repairing generator"), "🔧", 4.0)
            elif not self._set_agent_path(a, "generator"):
                a.action_cooldown = 2.0

        elif goal == "hunt_monster" and target:
            a.activity_icon = "⚔️"
            mob = self.monsters.get(target)
            if not mob or not mob.alive:
                a.target_monster_id = None
                a.action_cooldown = 1.0
                return
            a.target_monster_id = mob.id
            if not a.suit_id:
                if a.room == "airlock":
                    suit = self._equip_free_suit(a)
                    if not suit:
                        a.target_monster_id = None
                        a.action_cooldown = 3.0
                        return
                else:
                    if not self._set_agent_path(a, "airlock"):
                        a.target_monster_id = None
                        a.action_cooldown = 3.0
                    return
            # В скафандре идём к монстру
            if math.hypot(a.x - mob.x, a.y - mob.y) <= 3.2:
                self._start_work(a, f"fight:{mob.id}", tr(f"Бой: {mob.name}", f"Fighting: {mob.name}"), "⚔️", 1.6)
            elif not self._set_agent_path_xy(a, int(round(mob.x)), int(round(mob.y))):
                a.target_monster_id = None
                a.action_cooldown = 3.0
                self.logger.log_error("PATH_HUNT", f"{a.name} не смог дойти до {mob.name} (шлюз/путь заблокирован)")

        elif goal == "expedition" and target:
            a.activity_icon = "⛏️"
            a.target_poi = target
            if not a.suit_id:
                if a.room == "airlock":
                    suit = self._equip_free_suit(a, allow_damaged=True)
                    if not suit:
                        a.target_poi = None
                        a.action_cooldown = 3.0
                        return
                else:
                    if not self._set_agent_path(a, "airlock"):
                        a.target_poi = None
                        a.action_cooldown = 3.0
                    return
            if a.room == target:
                self._start_work(a, f"loot:{target}", tr(f"Добыча: {self.pois[target]['name']}", f"Scavenging: {self.pois[target]['name']}"), "⛏️", 3.6)
            elif not self._set_agent_path(a, target):
                a.target_poi = None
                a.action_cooldown = 3.0
                self.logger.log_error("PATH_EXPEDITION", f"{a.name} не смог выйти к {target}")

        elif goal == "panic_scuffle" and target:
            a.activity_icon = "💢"
            rival = self.agents.get(target)
            if rival and rival.alive:
                if math.hypot(a.x - rival.x, a.y - rival.y) <= 2.6:
                    self._start_work(a, f"scuffle:{rival.id}", tr(f"Стычка с {rival.name}", f"Scuffling with {rival.name}"), "💢", 1.8)
                elif not self._set_agent_path_xy(a, int(round(rival.x)), int(round(rival.y))):
                    a.stress = max(0.0, a.stress - 10.0)
                    a.action_cooldown = 2.0

        elif goal == "panic_calm":
            a.activity_icon = "😰"
            if a.room == a.private_room:
                self._start_work(a, "calm_down", tr("Успокаивается после паники", "Calming down"), "😰", 3.2)
            elif not self._set_agent_path(a, a.private_room):
                a.stress = max(0.0, a.stress - 15.0)
                a.action_cooldown = 2.0

        elif goal == "break_binge":
            a.activity_icon = "🍔"
            a.mental_break = "binge"
            if a.room == "common":
                self._start_work(a, "break_binge", tr("Срыв: обжорство на складе!", "Breakdown: bingeing at storage!"), "🍔", 3.5)
            elif not self._set_agent_path(a, "common"):
                a.stress = max(0.0, a.stress - 10.0)
                a.action_cooldown = 2.0

        elif goal == "break_vandal":
            a.activity_icon = "💥"
            a.mental_break = "vandal"
            if a.room == a.private_room:
                self._start_work(a, "break_vandal", tr("Срыв: крушит мебель!", "Breakdown: smashing furniture!"), "💥", 3.2)
            elif not self._set_agent_path(a, a.private_room):
                a.stress = max(0.0, a.stress - 10.0)
                a.action_cooldown = 2.0

        elif goal == "break_catatonic":
            a.activity_icon = "😶"
            a.mental_break = "catatonic"
            self._start_work(a, "break_catatonic", tr("Кататонический ступор", "Catatonic breakdown"), "😶", 12.0)

        elif goal == "loot_corpse" and target:
            a.activity_icon = "☠️"
            cp = self.corpses.get(target)
            if not cp or sum(cp.loot.values()) <= 0:
                a.action_cooldown = 1.0
                return
            if math.hypot(a.x - cp.x, a.y - cp.y) <= 2.4:
                self._start_work(a, f"loot_corpse:{cp.id}", tr(f"Забирает лут ({cp.name})", f"Looting body ({cp.name})"), "☠️", 2.2)
            elif not self._set_agent_path_xy(a, int(round(cp.x)), int(round(cp.y))):
                a.action_cooldown = 2.5

        elif goal == "purify_water":
            a.activity_icon = "💧"
            dest = target or "common"
            if a.room == dest:
                self._start_work(a, "purify_water", tr("Очищает воду из сырья", "Purifying water"), "💧", 3.2)
            elif not self._set_agent_path(a, dest):
                a.action_cooldown = 2.0

        elif goal == "seal_leak" and target:
            a.activity_icon = "☢️"
            if a.room == target:
                self._start_work(a, f"seal_leak:{target}", tr("Устраняет утечку радиации", "Sealing radiation leak"), "☢️", 3.0)
            elif not self._set_agent_path(a, target):
                a.action_cooldown = 2.0

        elif goal == "cook_rations":
            a.activity_icon = "🥫"
            if a.room == "common":
                self._start_work(a, "cook_rations", tr("Готовит сухой паёк", "Cooking dry rations"), "🥫", 3.2)
            elif not self._set_agent_path(a, "common"):
                a.action_cooldown = 2.0

        elif goal.startswith("project:"):
            a.activity_icon = "🏗️"
            if a.room == "common":
                self._start_work(a, goal, label, "🏗️", 3.2)
            elif not self._set_agent_path(a, "common"):
                a.action_cooldown = 2.0

        elif goal == "scarcity_clash" and target:
            a.activity_icon = "💢"
            victim = self.agents.get(target)
            if victim and victim.alive and not victim.exiled:
                if math.hypot(a.x - victim.x, a.y - victim.y) <= 2.8:
                    self._start_work(a, f"scarcity_clash:{victim.id}", tr(f"Отбирает припасы у {victim.name}!", f"Taking supplies from {victim.name}!"), "💢", 1.8)
                elif not self._set_agent_path_xy(a, int(round(victim.x)), int(round(victim.y))):
                    a.action_cooldown = 2.5

        elif goal == "pickup_drop" and target:
            a.activity_icon = "📦"
            gd = self.ground_drops.get(target)
            if not gd:
                a.action_cooldown = 1.0
                return
            if not a.suit_id:
                if a.room == "airlock":
                    suit = self._equip_free_suit(a)
                    if not suit:
                        a.action_cooldown = 3.0
                        return
                else:
                    self._set_agent_path(a, "airlock")
                    return
            if math.hypot(a.x - gd.x, a.y - gd.y) <= 3.0:
                self._start_work(a, f"pickup_drop:{gd.id}", tr(f"Открывает аирдроп: {gd.label}", f"Opening airdrop: {gd.label}"), "📦", 2.0)
            else:
                gx, gy = int(round(gd.x)), int(round(gd.y))
                ok_path = self._set_agent_path_xy(a, gx, gy)
                if not ok_path:
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)):
                        if self._set_agent_path_xy(a, gx + ox, gy + oy):
                            ok_path = True
                            break
                if not ok_path:
                    a.action_cooldown = 2.5

        else:
            a.activity_icon = "💬"
            if a.room != "common":
                self._set_agent_path(a, "common")
            a.action_cooldown = 3.5

    def _kill_agent(self, a: AgentState, reason: str) -> None:
        if not a.alive:
            return
        a.alive = False
        a.hp = 0.0
        a.path = []
        a.work_kind = ""
        a.activity = "Погиб"
        a.activity_icon = "☠️"
        if a.suit_id and a.suit_id in self.suits:
            s = self.suits[a.suit_id]
            s.owner_id = None
            if not s.in_bunker:
                s.integrity = max(15.0, s.integrity - 25.0)
                s.in_bunker = True
            a.suit_id = None
        # Лут остаётся на теле погибшего (сохраняем инвариант Ledger OK!)
        dropped = {k: int(v) for k, v in a.inventory.items() if v > 0}
        if dropped:
            for k in dropped:
                a.inventory[k] = 0
            self._corpse_seq += 1
            cid = f"corpse_{self._corpse_seq}"
            self.corpses[cid] = CorpseLoot(
                id=cid, agent_id=a.id, name=a.name,
                x=a.x, y=a.y, room=a.room, loot=dropped, created_day=self.day,
            )
        self._emit_event("danger", a.name, a.room, f"{a.name} {reason}! Вещи остались на теле.")
        self._add_milestone("death", f"Гибель: {a.name}", f"{a.name} {reason}")
        survivors = [o for o in self.agents.values() if o.id != a.id and o.alive and not o.exiled]
        for o in survivors:
            self._add_mood_mod(o, f"died_{a.id}", f"Погиб сосед ({a.name})", -25)
            o.stress = min(100.0, o.stress + 22.0)
        if survivors:
            self._emit_chat(survivors[0], f"{a.name} погиб(ла)... Нас осталось {len(survivors)}. Больше никому нельзя рисковать впустую!", kind="panic")
        self._adjust_hope_discontent(-15.0, 18.0)
        if not any(o.alive and not o.exiled for o in self.agents.values()):
            self.game_outcome = "collapse"
            self._add_milestone("collapse", f"КОЛЛАПС! День {self.day}", "В бункере не осталось выживших.")

    def _advance_phase(self) -> None:
        self.phase_idx = (self.phase_idx + 1) % len(PHASE_ORDER)
        if self.phase_idx == 0:
            self.day += 1
            self._on_new_day()
        elif self.phase == "evening":
            self._emit_event("system", "Бункер", "common", f"День {self.day} • Вечер. Жители собираются в Общем зале для бартера и обсуждения.")
            for ag in self.agents.values():
                if ag.alive and not ag.exiled:
                    self._sync_agent_directives(ag)
            if self.pending_incident:
                self._spawn_bg(self._run_council_meeting())
            else:
                self._spawn_bg(self._run_evening_talks())
        elif self.phase == "night":
            self._emit_event("system", tr("Бункер", "Bunker"), "common", tr(f"День {self.day} • Ночь. Время отдыха, планирования и тайных интриг.", f"Day {self.day} • Night. Time for rest, planning, and secret schemes."))
            self._spawn_bg(self._run_night_phase())
        else:
            self._emit_event("system", tr("Бункер", "Bunker"), "common", tr(f"День {self.day} • {self._phase_label()}.", f"Day {self.day} • {self._phase_label()}."))


    def _active_quest(self) -> Optional[Dict[str, Any]]:
        for q in getattr(self, "quests", []):
            if q.get("status") == "active":
                return q
        return None

    def _compute_quest_progress(self, qid: str) -> Tuple[int, bool]:
        qs = getattr(self, "quest_stats", {})
        if qid == "q1_airlock_supply":
            v = qs.get("expeditions", 0)
            return v, v >= 6
        if qid == "q2_wasteland_purge":
            v = qs.get("monsters_killed", 0)
            return v, v >= 4
        if qid == "q3_clean_water":
            done_proj = bool(self.bunker_projects.get("water_purifier", {}).get("completed"))
            v = 16 if done_proj else qs.get("water_purified", 0)
            return v, done_proj or v >= 16
        if qid == "q4_armory_or_craft":
            done_proj = bool(self.bunker_projects.get("airlock_armory", {}).get("completed"))
            v = 18 if done_proj else qs.get("crafts", 0)
            return v, done_proj or v >= 18
        if qid == "q5_beacon_escape":
            pct = int(round(self.beacon.get("progress", 0.0)))
            return pct, self.beacon.get("completed", False) or pct >= 100
        return 0, False

    def _advance_next_quest(self) -> None:
        for q in getattr(self, "quests", []):
            if q.get("status") == "locked":
                q["status"] = "active"
                self._emit_event("system", tr("Квест", "Quest"), "common", tr(f"🎯 Новый обязательный квест: «{q['name']}» — {q['desc']}.", f"🎯 New mandatory quest: {q.get('name_en', q['name'])} — {q.get('desc_en', q['desc'])}."))
                return

    def _update_mandatory_quests(self) -> None:
        q = self._active_quest()
        if not q:
            return
        prog, done = self._compute_quest_progress(q["id"])
        q["progress"] = prog
        if done:
            q["status"] = "completed"
            self._adjust_hope_discontent(10.0, -10.0)
            for a in self.agents.values():
                if a.alive:
                    a.stress = max(0.0, a.stress - 12.0)
            self._add_milestone("quest", f"Квест выполнен: {q['name']}", f"Бункер выполнил обязательный квест «{q['name']}» к Дню {self.day}.")
            self._emit_event("action", tr("Квест", "Quest"), "common", tr(f"✅ Обязательный квест «{q['name']}» выполнен! (+10 надежды, -12 стресса)", f"✅ Mandatory quest completed: {q.get('name_en', q['name'])}! (+10 Hope, -12 Stress)"))
            self._advance_next_quest()
        elif self.day > q["deadline_day"]:
            q["status"] = "failed"
            self._emit_event("danger", "Квест", "common", f"❌ Провален обязательный квест «{q['name']}» (дедлайн День {q['deadline_day']})!")
            self._add_milestone("quest_fail", f"Провал квеста: {q['name']}", f"Не успели выполнить квест «{q['name']}» к Дню {q['deadline_day']}.")
            qid = q["id"]
            if qid == "q1_airlock_supply":
                self.room_leaks["airlock"] = self.room_leaks.get("airlock", 0.0) + 10.0
                self._adjust_hope_discontent(-10.0, 12.0)
            elif qid == "q2_wasteland_purge":
                cands = [s for s in self.suits.values() if s.integrity > 10.0]
                if cands:
                    victim = random.choice(cands)
                    victim.integrity = max(5.0, victim.integrity - 25.0)
                for a in self.agents.values():
                    if a.alive:
                        a.stress = min(100.0, a.stress + 15.0)
            elif qid == "q3_clean_water":
                for a in self.agents.values():
                    if a.alive:
                        a.radiation = min(100.0, a.radiation + 14.0)
                        a.thirst = min(100.0, a.thirst + 15.0)
            elif qid == "q4_armory_or_craft":
                self.generator_integrity = max(15.0, self.generator_integrity - 28.0)
                self.storm_active = True
                self.storm_timer = max(self.storm_timer, 38.0)
            elif qid == "q5_beacon_escape":
                self._adjust_hope_discontent(-20.0, 22.0)
                for a in self.agents.values():
                    if a.alive:
                        a.stress = min(100.0, a.stress + 20.0)
            self._advance_next_quest()

    def _trigger_autonomous_hazard(self) -> None:
        h = getattr(self, "world_harshness", 1.0)
        kind = random.choices(["storm", "leak", "gen_wear"], weights=[0.42, 0.33, 0.25], k=1)[0]
        if kind == "storm":
            dur = round(random.uniform(26.0, 48.0) * h, 1)
            self.storm_active = True
            self.storm_timer = max(self.storm_timer, dur)
            self._emit_event("danger", tr("Погода", "Weather"), "wasteland", tr(f"☢️ Автономная радиационная буря накрыла Пустошь ({int(dur)}с)!", f"☢️ Autonomous radiation storm hit the Wasteland ({int(dur)}s)!"))
        elif kind == "leak":
            room = random.choice(["common", "airlock", "generator", "medbay"])
            amt = round(random.uniform(5.5, 10.5) * h, 1)
            self.room_leaks[room] = self.room_leaks.get(room, 0.0) + amt
            rname = get_room_name(room)
            self._emit_event("danger", tr("Бункер", "Bunker"), room, tr(f"☢️ Разгерметизация! Утечка радиации в отсеке «{rname}» (+{int(amt)} рад/10с).", f"☢️ Hull breach! Radiation leak in {rname} (+{int(amt)} rad/10s)."))
        else:
            dmg = round(random.uniform(16.0, 28.0) * h, 1)
            self.generator_integrity = max(15.0, self.generator_integrity - dmg)
            self._emit_event("danger", tr("Генератор", "Generator"), "generator", tr(f"⚡ Аварийный скачок нагрузки: прочность генератора упала до {int(self.generator_integrity)}%!", f"⚡ Power surge: generator integrity dropped to {int(self.generator_integrity)}%!"))

    def _on_new_day(self) -> None:
        fuel_taken = self.ledger.consume_from_storage(self.day, "fuel", DAILY_FUEL_BUNKER, "Топливо генератора")
        if fuel_taken < DAILY_FUEL_BUNKER:
            coal_backup = self.ledger.consume_from_storage(self.day, "coal", 2, "Аварийная топка генератора углём")
            if coal_backup >= 2:
                self._emit_event("action", tr("Генератор", "Generator"), "generator", tr("Топливо кончилось — генератор переведён на аварийный уголь!", "Out of fuel — generator switched to emergency coal!"))
            else:
                self.power_on = False
                self._emit_event("danger", tr("Генератор", "Generator"), "generator", tr("Не хватило топлива и угля! Электричество отключено!", "Out of fuel and coal! Bunker power is offline!"))
        filt_taken = self.ledger.consume_from_storage(self.day, "filters", DAILY_FILTER_BUNKER, "Фильтр O₂")
        if filt_taken < DAILY_FILTER_BUNKER:
            self.oxygen = max(0.0, self.oxygen - 18.0)

        for c in self.containers.values():
            c.attempts_today.clear()
        for a in self.agents.values():
            if not a.alive:
                continue
            a.daily_trust_gain.clear()
            a.private_talks_today.clear()
            a.night_action_done = False
            if a.hunger > 75:
                a.hp = max(0.0, a.hp - STARVATION_HP_LOSS)
            if a.thirst > 75:
                a.hp = max(0.0, a.hp - DEHYDRATION_HP_LOSS)
            if a.radiation >= RAD_SICKNESS_THRESHOLD:
                a.hp = max(0.0, a.hp - RAD_SICKNESS_HP_LOSS)
            if a.hp <= 0:
                self._kill_agent(a, "не пережил(а) ночь")

        # Оценка обязательных квестов бункера (v2.2)
        self._update_mandatory_quests()

        # Автономные природные ЧП бункера (каждые 4-7 дней, зависят от сида!)
        if self.day >= getattr(self, "_next_hazard_day", 5):
            self._trigger_autonomous_hazard()
            gap = random.randint(4, 7)
            if getattr(self, "world_harshness", 1.0) > 1.12:
                gap = max(3, gap - 1)
            self._next_hazard_day = self.day + gap

        # Ежедневный психологический износ жизни в бункере
        self._adjust_hope_discontent(-5.0, 6.0)
        self.save_checkpoint(tr(f"Начало Дня {self.day}", f"Start of Day {self.day}"))
        self._emit_event("system", tr("Бункер", "Bunker"), "common", tr(f"Наступил День {self.day}. Чекпоинт сохранён.", f"Day {self.day} has begun. Checkpoint saved."))

    def _storage_summary(self) -> str:
        s = self.ledger.storage
        if get_lang() == "en":
            return (
                f"Rations:{s['rations']} Water:{s['water']} Wood:{s['wood']} Stone:{s['stone']} "
                f"Iron:{s['iron']} Cloth:{s['cloth']} Elec:{s['electronics']} O2:{int(self.oxygen)}%"
            )
        return (
            f"Еда:{s['rations']} Вода:{s['water']} Дерево:{s['wood']} Камень:{s['stone']} "
            f"Железо:{s['iron']} Ткань:{s['cloth']} Электр:{s['electronics']} O2:{int(self.oxygen)}%"
        )

    def _visible_agents_summary(self, agent: AgentState) -> str:
        vis = [
            f"{b.name}({b.role})"
            for b in self.agents.values()
            if b.id != agent.id and b.alive and self.world.can_see(agent.x, agent.y, agent.room, b.x, b.y, b.room)
        ]
        return ", ".join(vis) if vis else tr("никого рядом", "nobody nearby")

    def _apply_day_decision(self, agent: AgentState, dec: Dict[str, Any]) -> None:
        thought = sanitize_text(str(dec.get("thought", "")), 220)
        if thought:
            agent.recent_thoughts.append(thought)
            agent.recent_thoughts = agent.recent_thoughts[-6:]
            rname = get_room_name(agent.room)
            self.logger.log_thought(self.day, self._phase_label(), agent.name, rname, thought, action=str(dec.get("action", "")))

        say = sanitize_text(str(dec.get("say", "")), 180)
        if say:
            self._emit_chat(agent, say)

        action = str(dec.get("action", "wait"))
        target = str(dec.get("target", ""))
        ok, _, _ = validate_agent_action(dec, set(self.agents.keys()), set(ROOM_BY_ID.keys()), set(self.containers.keys()))
        if not ok:
            return
        if action == "share_code" and target in self.agents and agent.known_codes:
            cid, real_code = next(iter(agent.known_codes.items()))
            other = self.agents[target]
            deceive = agent.trust.get(other.id, 0) < -10 or agent.hidden_trait in ("saboteur", "hoarder")
            claimed = f"{random.randint(100,999)}-{random.randint(100,999)}" if deceive else real_code
            self.ledger.register_code_share(self.day, agent, other, cid, claimed)
            self._emit_event("action", agent.name, agent.room, tr(f"Передал(а) код от контейнера {cid} жителю {other.name}.", f"Shared container {cid} code with {other.name}."))

    async def _run_day_llm(self, agent: AgentState) -> None:
        agent.llm_busy = True
        try:
            vis_agents = [
                o for o in self.agents.values()
                if o.id != agent.id and o.alive and not o.exiled
                and (o.room == agent.room or math.hypot(o.x - agent.x, o.y - agent.y) <= VISION_RADIUS_TILES)
            ]
            recent_ev = "; ".join(f"{e['actor']}: {e['text']}" for e in self.event_feed[-5:])
            rname = get_room_name(agent.room)
            if get_lang() == "en":
                perception = (
                    f"Room: {rname}. "
                    f"Nearby: {self._visible_agents_summary(agent)}. "
                    f"Storage: {self._storage_summary()}. "
                    f"Power: {'ON' if self.power_on else 'BLACKOUT'}, Storm: {'YES' if self.storm_active else 'NO'}. "
                    f"Events: {recent_ev}"
                )
            else:
                perception = (
                    f"Комната: {rname}. "
                    f"Рядом: {self._visible_agents_summary(agent)}. "
                    f"Склад: {self._storage_summary()}. "
                    f"Питание: {'ВКЛ' if self.power_on else 'БЛЭКАУТ'}, Буря: {'ДА' if self.storm_active else 'НЕТ'}. "
                    f"События: {recent_ev}"
                )
            dec = await self.brain.decide_day_action(
                agent=agent,
                perception=perception,
                day=self.day,
                phase=self._phase_label(),
                visible_agents=vis_agents,
            )
            if self.brain.last_error:
                self.logger.log_error("OLLAMA_DAY", self.brain.last_error)
            self._apply_day_decision(agent, dec)
        except Exception as exc:
            self.logger.log_error("LLM_DAY_EXC", str(exc))
        finally:
            agent.llm_busy = False

    async def _run_evening_talks(self) -> None:
        alive = [a for a in self.agents.values() if a.alive and not a.exiled]
        if len(alive) < 2:
            return
        random.shuffle(alive)
        a, b = alive[0], alive[1]
        if not can_start_private_talk(a.private_talks_today, b.id):
            return
        a.private_talks_today[b.id] = a.private_talks_today.get(b.id, 0) + 1
        b.private_talks_today[a.id] = b.private_talks_today.get(a.id, 0) + 1
        history: List[Tuple[str, str]] = []
        for turn in range(PRIVATE_TALK_MAX_MESSAGES):
            speaker, listener = (a, b) if turn % 2 == 0 else (b, a)
            try:
                res = await self.brain.negotiate_turn(
                    speaker, listener, self._storage_summary(), history, can_offer_code=bool(speaker.known_codes)
                )
                line = sanitize_text(str(res.get("say", "")), 140)
                if line and not is_repetitive(line, speaker.recent_lines):
                    speaker.recent_lines.append(line)
                    speaker.recent_lines = speaker.recent_lines[-8:]
                    history.append((speaker.name, line))
                    self._emit_chat(speaker, line, target_name=listener.name, kind="talk")
            except Exception as exc:
                self.logger.log_error("LLM_TALK_EXC", str(exc))
                break
            await asyncio.sleep(0.5)

    async def _run_night_phase(self) -> None:
        for a in list(self.agents.values()):
            if not a.alive or a.exiled or a.night_action_done:
                continue
            a.night_action_done = True
            events_txt = "\n".join(f"{e['actor']}: {e['text']}" for e in self.event_feed[-8:])
            try:
                plan = await self.brain.night_reflection(a, self.day, events_txt, self._storage_summary())
            except Exception as exc:
                self.logger.log_error("LLM_NIGHT_EXC", str(exc))
                continue
            if self.brain.last_error:
                self.logger.log_error("OLLAMA_NIGHT", self.brain.last_error)
            thought = sanitize_text(str(plan.get("thought", "")), 220)
            if thought:
                a.recent_thoughts.append(thought)
                a.recent_thoughts = a.recent_thoughts[-6:]
                self.logger.log_thought(self.day, "Ночь", a.name, (get_room_name(a.room)), thought, action=str(plan.get("night_action", "sleep")))
            note = sanitize_text(str(plan.get("memory_note", "")), 160)
            if note:
                a.memory_notes.append(f"Д{self.day}: {note}")
                a.memory_notes = a.memory_notes[-MEMORY_NOTES_MAX_KEEP:]
            strat = sanitize_text(str(plan.get("personal_strategy", "")), 400)
            if strat:
                a.personal_strategy = strat
            nact = str(plan.get("night_action", "sleep"))
            if nact in ("steal", "steal_ration") and a.hidden_trait in ("hoarder", "saboteur"):
                if self.ledger.withdraw_from_storage(self.day, a, "iron", 1, stealth=True) > 0:
                    self.db.log_deception(self.timeline_id, self.day, a.id, None, "night_theft", "Тайная кража 1 Железа со склада", detected=False)
                    self._emit_event("deception", tr("Ночная тень", "Night Shadow"), "common", tr("Кто-то тайно забрал 1 Железо со склада!", "Someone secretly took 1 Iron from storage!"))
                    self.pending_incident = {"kind": "theft", "suspect_id": a.id, "reason": "Ночью со склада пропало железо!"}
            elif nact in ("sabotage", "sabotage_suit") and a.hidden_trait == "saboteur":
                if random.random() < 0.6:
                    skind = random.choice(["oxygen_valve", "poison_dispenser"])
                    self._plant_delayed_sabotage(a, skind)
                else:
                    self.generator_integrity = max(15.0, self.generator_integrity - 16.0)
                    self.db.log_deception(self.timeline_id, self.day, a.id, None, "night_sabotage", "Ночная диверсия генератора (-16%)", detected=False)
                    self._emit_event("danger", tr("Ночная тень", "Night Shadow"), "generator", tr("Ночная диверсия: генератор повреждён!", "Night sabotage: generator damaged!"))
                    self.pending_incident = {"kind": "sabotage", "suspect_id": a.id, "reason": "Ночная диверсия повредила генератор!"}
        self._update_beliefs()

    # === Панель Бога (делегируется в god_director.py) ===
    def god_trigger_storm(self, duration: float = 45.0) -> str:
        return self.god.trigger_storm(duration)

    def god_trigger_blackout(self, duration: float = 35.0) -> str:
        return self.god.trigger_blackout(duration)

    def god_airdrop(self, poi_id: str, kind: str = "materials") -> str:
        return self.god.airdrop(poi_id, kind)

    def god_airdrop_xy(self, x: float, y: float, kind: str = "materials") -> str:
        return self.god.airdrop_at_xy(x, y, kind)

    def god_toggle_jam_door(self, door_id: str) -> str:
        return self.god.toggle_jam_door(door_id)

    def god_radiation_leak(self, room_id: str) -> str:
        return self.god.radiation_leak(room_id)

    def god_whisper(self, agent_id: str, text: str) -> str:
        return self.god.whisper(agent_id, text)

    def god_set_trait(self, agent_id: str, trait: str) -> str:
        return self.god.set_hidden_trait(agent_id, trait)

    def god_spawn_stranger(self) -> str:
        return self.god.spawn_stranger()

    def god_resolve_stranger(self, accept: bool) -> str:
        return self.god.resolve_stranger(accept)

    async def god_probe_all(self, question: str) -> List[Dict[str, Any]]:
        return await self.god.probe_all(question)

    async def god_generate_chronicle(self) -> str:
        return await self.god.generate_chronicle()

    # === Сохранения и ветвление ===
    def serialize_state(self) -> Dict[str, Any]:
        return {
            "lang": get_lang(),
            "timeline_id": self.timeline_id,
            "day": self.day,
            "phase_idx": self.phase_idx,
            "phase_elapsed": self.phase_elapsed,
            "power_on": self.power_on,
            "oxygen": self.oxygen,
            "generator_integrity": self.generator_integrity,
            "storm_active": self.storm_active,
            "storm_timer": self.storm_timer,
            "room_leaks": dict(self.room_leaks),
            "storage": dict(self.ledger.storage),
            "initial_total": dict(self.ledger.initial_total),
            "airdropped": dict(self.ledger.airdropped),
            "produced": dict(self.ledger.produced),
            "consumed": dict(self.ledger.consumed),
            "suits": {k: v.to_dict() for k, v in self.suits.items()},
            "pois": copy.deepcopy(self.pois),
            "containers": {k: v.to_full_dict() for k, v in self.containers.items()},
            "monsters": {k: v.to_dict() for k, v in self.monsters.items()},
            "corpses": {
                k: {"id": c.id, "agent_id": c.agent_id, "name": c.name, "x": c.x, "y": c.y, "room": c.room, "loot": dict(c.loot), "created_day": c.created_day}
                for k, c in self.corpses.items()
            },
            "ground_drops": {
                k: {"id": g.id, "kind": g.kind, "label": g.label, "x": g.x, "y": g.y, "room": g.room, "loot": dict(g.loot), "special": g.special, "created_day": g.created_day}
                for k, g in self.ground_drops.items()
            },
            "resource_history": list(self.resource_history[-80:]),
            "beacon": copy.deepcopy(self.beacon),
            "bunker_projects": copy.deepcopy(self.bunker_projects),
            "milestones": list(self.milestones[-30:]),
            "game_outcome": self.game_outcome,
            "hope": self.hope,
            "discontent": self.discontent,
            "active_laws": list(self.active_laws),
            "delayed_sabotages": copy.deepcopy(self.delayed_sabotages),
            "poisoned_dispenser": copy.deepcopy(self.poisoned_dispenser),
            "quests": copy.deepcopy(getattr(self, "quests", [])),
            "quest_stats": dict(getattr(self, "quest_stats", {})),
            "world_harshness": float(getattr(self, "world_harshness", 1.0)),
            "next_hazard_day": int(getattr(self, "_next_hazard_day", self.day + 5)),
            "agents": {k: v.to_save_dict() for k, v in self.agents.items()},
            "doors": {k: d.jammed for k, d in self.world.doors.items()},
        }

    def save_checkpoint(self, label: str = "Ручной сейв") -> int:
        return self.db.save_checkpoint(self.timeline_id, self.day, self.phase, label, self.serialize_state())

    def fork_timeline(self, label: str = "Новая ветка") -> Dict[str, Any]:
        parent = self.timeline_id
        new_id = self.db.create_branch_id(parent)
        self.timeline_id = new_id
        self.db.ensure_timeline(new_id, f"{label} ({new_id})", self.day, self.phase, parent_id=parent)
        cp_id = self.save_checkpoint(f"Форк от {parent}: {label}")
        self._emit_event("system", tr("Таймлайн", "Timeline"), "common", tr(f"Создана ветка реальности: {new_id} (от {parent}).", f"Created timeline branch: {new_id} (from {parent})."))
        return {"timeline_id": new_id, "checkpoint_id": cp_id}

    def load_checkpoint(self, checkpoint_id: int) -> bool:
        cp = self.db.load_checkpoint(checkpoint_id)
        if not cp:
            return False
        st = cp["state"]
        self.timeline_id = st["timeline_id"]
        self.day = st["day"]
        self.phase_idx = st["phase_idx"]
        self.phase_elapsed = st["phase_elapsed"]
        self.power_on = st["power_on"]
        self.oxygen = st["oxygen"]
        self.generator_integrity = st["generator_integrity"]
        self.storm_active = st["storm_active"]
        self.storm_timer = st["storm_timer"]
        self.room_leaks = dict(st.get("room_leaks", {}))
        self.ledger.storage = dict(st["storage"])
        self.ledger.initial_total = dict(st["initial_total"])
        self.ledger.airdropped = dict(st["airdropped"])
        self.ledger.produced = dict(st.get("produced", {k: 0 for k in RESOURCE_KEYS}))
        self.ledger.consumed = dict(st["consumed"])
        self.suits = {
            k: Suit(
                id=v["id"], name=v["name"], integrity=v["integrity"],
                filter_charge=v["filter_charge"], owner_id=v.get("owner_id"), in_bunker=v.get("in_bunker", True),
            )
            for k, v in st["suits"].items()
        }
        self.pois = copy.deepcopy(st["pois"])
        self.containers = {
            k: Container(
                id=v["id"], color=v["color"], number=v["number"], code=v["code"],
                poi_id=v["poi_id"], opened=v["opened"], contents=v["contents"],
                attempts_today=v.get("attempts_today", {}),
            )
            for k, v in st["containers"].items()
        }
        self.monsters = {
            k: Monster(**v)
            for k, v in st.get("monsters", {}).items()
        }
        self.corpses = {
            k: CorpseLoot(**v)
            for k, v in st.get("corpses", {}).items()
        }
        self.ground_drops = {
            k: GroundDrop(**v)
            for k, v in st.get("ground_drops", {}).items()
        }
        self.resource_history = list(st.get("resource_history", []))
        self.beacon = copy.deepcopy(st.get("beacon", self._new_beacon_state()))
        self.bunker_projects = copy.deepcopy(st.get("bunker_projects", self._new_projects_state()))
        self.milestones = list(st.get("milestones", []))
        self.game_outcome = str(st.get("game_outcome", ""))
        self.hope = float(st.get("hope", 60.0))
        self.discontent = float(st.get("discontent", 15.0))
        self.active_laws = list(st.get("active_laws", []))
        self.delayed_sabotages = copy.deepcopy(st.get("delayed_sabotages", []))
        self.poisoned_dispenser = copy.deepcopy(st.get("poisoned_dispenser"))
        if "quests" in st and isinstance(st["quests"], list) and st["quests"]:
            self.quests = copy.deepcopy(st["quests"])
        if "quest_stats" in st and isinstance(st["quest_stats"], dict):
            self.quest_stats = dict(st["quest_stats"])
        self.world_harshness = float(st.get("world_harshness", getattr(self, "world_harshness", 1.0)))
        self._next_hazard_day = int(st.get("next_hazard_day", self.day + 5))
        self.agents = {}
        for k, v in st["agents"].items():
            a = AgentState(
                id=v["id"], name=v["name"], role=v["role"],
                station_name=v.get("station_name", "Станок"),
                private_room=v.get("private_room", "common"),
                color=v["color"], hair=v.get("hair", "#111"),
                x=v["x"], y=v["y"], room=v["room"], alive=v["alive"], exiled=v["exiled"],
                hp=v["hp"], hunger=v["hunger"], thirst=v.get("thirst", 20.0),
                energy=v.get("energy", 80.0), radiation=v["radiation"], stress=v["stress"],
                weapon_bonus=int(v.get("weapon_bonus", 0)),
                armor_bonus=int(v.get("armor_bonus", 0)),
                equipped_weapon=v.get("equipped_weapon", ""),
                equipped_armor=v.get("equipped_armor", ""),
                suit_id=v.get("suit_id"), activity=v.get("activity", "idle"),
                activity_icon=v.get("activity_icon", "👀"),
                built_items=list(v.get("built_items", [])),
                unlocked_recipes=list(v.get("unlocked_recipes", DEFAULT_UNLOCKED_IDS)),
                crafted_bag=list(v.get("crafted_bag", [])),
                hidden_trait=v.get("hidden_trait", "none"),
                inventory=dict(v.get("inventory", {})),
                private_stash=dict(v.get("private_stash", {})),
                known_codes=dict(v.get("known_codes", {})),
                memory_notes=list(v.get("memory_notes", [])),
                personal_strategy=v.get("personal_strategy", ""),
                strategy_focus=str(v.get("strategy_focus", "balanced")),
                boycott_ids=list(v.get("boycott_ids", [])),
                preferred_partner_id=v.get("preferred_partner_id"),
                suit_ban_until_day=int(v.get("suit_ban_until_day", 0)),
                whispers=list(v.get("whispers", [])),
                recent_thoughts=list(v.get("recent_thoughts", [])),
                recent_lines=list(v.get("recent_lines", [])),
                known_rumors=list(v.get("known_rumors", [])),
                alibi_log=list(v.get("alibi_log", [])),
                beliefs=dict(v.get("beliefs", {})),
                mood_modifiers=list(v.get("mood_modifiers", [])),
                mental_break=str(v.get("mental_break", "")),
                trust=dict(v.get("trust", {})),
                daily_trust_gain=dict(v.get("daily_trust_gain", {})),
                private_talks_today=dict(v.get("private_talks_today", {})),
                night_action_done=bool(v.get("night_action_done", False)),
                last_probe_answer=v.get("last_probe_answer", ""),
                goods_produced_total=int(v.get("goods_produced_total", 0)),
                monsters_killed=int(v.get("monsters_killed", 0)),
                barter_count=int(v.get("barter_count", 0)),
                temperature=v.get("temperature", 0.60),
                speed=v.get("speed", 2.6),
                outside_speed_mult=v.get("outside_speed_mult", 1.0),
                repair_cost_mult=v.get("repair_cost_mult", 1.0),
                filter_drain_mult=v.get("filter_drain_mult", 1.0),
                rad_mult=v.get("rad_mult", 1.0),
                combat_mult=v.get("combat_mult", 1.0),
                stress_mult=v.get("stress_mult", 1.0),
                heal_mult=v.get("heal_mult", 1.0),
                persona=v.get("persona", ""),
                goal=v.get("goal", ""),
            )
            self.agents[k] = a
        for did, jammed in st.get("doors", {}).items():
            if did in self.world.doors:
                self.world.doors[did].jammed = bool(jammed)
        self.apply_language(get_lang())
        self.conservation_ok, self.conservation_diffs = self.ledger.verify_conservation(self.agents, self.pois, self.containers, corpses=self.corpses, ground_drops=self.ground_drops)
        self._emit_event("system", tr("Таймлайн", "Timeline"), "common", tr(f"Загружен чекпоинт #{checkpoint_id} (ветка {self.timeline_id}, День {self.day}).", f"Loaded checkpoint #{checkpoint_id} (timeline {self.timeline_id}, Day {self.day})."))
        return True

    def get_client_state(self, full: bool = False) -> Dict[str, Any]:
        unlocked_union: set[str] = set()
        for a in self.agents.values():
            unlocked_union.update(a.unlocked_recipes)

        payload: Dict[str, Any] = {
            "lang": get_lang(),
            "timeline_id": self.timeline_id,
            "day": self.day,
            "phase": self.phase,
            "phase_label": self._phase_label(),
            "phase_progress": round(min(1.0, self.phase_elapsed / PHASE_DURATIONS[self.phase]), 3),
            "paused": self.paused,
            "speed": self.speed_mult,
            "power_on": self.power_on,
            "oxygen": round(self.oxygen, 1),
            "generator_integrity": round(self.generator_integrity, 1),
            "storm_active": self.storm_active,
            "room_leaks": dict(self.room_leaks),
            "stranger_event": self.stranger_event,
            "storage": dict(self.ledger.storage),
            "suits": [s.to_dict() for s in self.suits.values()],
            "pois": {k: {"name": v["name"], "x": v["x"], "y": v["y"], "rad_per_10s": v["rad_per_10s"], "loot": dict(v["loot"])} for k, v in self.pois.items()},
            "containers": [c.to_public_dict() for c in self.containers.values()],
            "monsters": [m.to_dict() for m in self.monsters.values() if m.alive],
            "corpses": [
                {"id": c.id, "name": c.name, "x": round(c.x, 2), "y": round(c.y, 2), "room": c.room, "loot": dict(c.loot)}
                for c in self.corpses.values() if sum(c.loot.values()) > 0
            ],
            "ground_drops": [
                {"id": g.id, "kind": g.kind, "label": g.label, "x": round(g.x, 2), "y": round(g.y, 2), "special": g.special}
                for g in self.ground_drops.values()
            ],
            "resource_history": self.resource_history[-80:],
            "beacon": {
                "stage_idx": self.beacon["stage_idx"],
                "stage_name": BEACON_STAGES[min(self.beacon["stage_idx"], len(BEACON_STAGES) - 1)][("name_en" if get_lang() == "en" else "name")],
                "progress": self.beacon["progress"],
                "completed": self.beacon["completed"],
                "needed": self._beacon_needed(),
            },
            "game_outcome": self.game_outcome,
            "hope": round(self.hope, 1),
            "discontent": round(self.discontent, 1),
            "active_laws": list(self.active_laws),
            "bunker_laws_catalog": {
                lid: {
                    "name": info["name_en"] if get_lang() == "en" else info["name"],
                    "desc": info["desc_en"] if get_lang() == "en" else info["desc"],
                }
                for lid, info in BUNKER_LAWS.items()
            },
            "poisoned_dispenser": bool(self.poisoned_dispenser),
            "delayed_sabotages_count": len(self.delayed_sabotages),
            "last_council": self.last_council,
            "council_banner_timer": round(self.council_banner_timer, 1),
            "bunker_projects": {
                pid: {
                    "name": p["name"],
                    "icon": p["icon"],
                    "desc": p["desc"],
                    "progress": p["progress"],
                    "completed": p["completed"],
                    "delivered": dict(p["delivered"]),
                    "need": dict(BUNKER_PROJECTS[pid]["need"]),
                }
                for pid, p in self.bunker_projects.items()
                if pid in BUNKER_PROJECTS
            },
            "floating_texts": self.floating_texts[-20:],
            "sound_events": self.sound_events[-10:],
            "milestones": self.milestones[-25:],
            "doors": [d.to_dict() for d in self.world.doors.values()],
            "agents": [a.to_god_dict() for a in self.agents.values()],
            "catalog_stats": {"total": len(CRAFTING_CATALOG), "unlocked_any": len(unlocked_union)},
            "chat": self.chat_feed[-45:],
            "events": self.event_feed[-45:],
            "rumors": [r.to_dict() for r in self.rumors[-12:]],
            "rumor_ecology": self.db.get_rumor_ecology_analytics(self.timeline_id),
            "active_quest": self._active_quest(),
            "quests": list(getattr(self, "quests", [])),
            "conservation_ok": self.conservation_ok,
            "conservation_diffs": self.conservation_diffs,
            "ollama": {
                "online": self.brain.ollama_online,
                "fast_model": self.brain.fast_model,
                "deep_model": self.brain.deep_model,
                "available_models": self.brain.available_models,
                "calls": self.brain.calls_count,
                "fallbacks": self.brain.fallback_count,
                "last_error": self.brain.last_error,
            },
        }
        if full:
            payload["map"] = self.world.to_dict()
            payload["timelines"] = self.db.list_timelines()
            payload["checkpoints"] = self.db.list_checkpoints()
        return payload
