"""Режиссёр / Панель Бога (GodDirector): все воздействия на мир, аирдропы по координатам, смена скрытых черт, Agent Probe и Хроника."""
from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING, Any, Dict, List

from anti_cheat import sanitize_text
from config import MAP_H, MAP_W
from i18n import get_lang, tr
from map_data import ROOM_BY_ID, get_room_name
from models import GroundDrop

if TYPE_CHECKING:
    from engine import SectorZeroEngine


VALID_TRAITS = {
    "none": "Нет",
    "saboteur": "Саботажник",
    "hoarder": "Крыса",
    "paranoid": "Параноик",
}
VALID_TRAITS_EN = {
    "none": "None",
    "saboteur": "Saboteur",
    "hoarder": "Hoarder",
    "paranoid": "Paranoid",
}


class GodDirector:
    """Выделенный модуль управления миром со стороны Режиссёра/Бога."""

    def __init__(self, engine: "SectorZeroEngine") -> None:
        self.engine = engine

    def trigger_storm(self, duration: float = 45.0) -> str:
        e = self.engine
        e.storm_active = True
        e.storm_timer = duration
        msg = tr(f"Бог вызвал радиационную бурю на {int(duration)}с!", f"Director triggered a radiation storm for {int(duration)}s!")
        e._emit_event("god", tr("Бог", "Director"), "wasteland", msg)
        return msg

    def trigger_blackout(self, duration: float = 35.0) -> str:
        e = self.engine
        e.power_on = False
        e.blackout_timer = duration
        e.generator_integrity = max(10.0, e.generator_integrity - 20.0)
        msg = tr(f"Бог отключил генератор на {int(duration)}с! Включены аварийные фонарики.", f"Director cut bunker power for {int(duration)}s! Emergency flashlights active.")
        e._emit_event("god", tr("Бог", "Director"), "generator", msg)
        return msg

    def _pack_for_kind(self, kind: str) -> tuple[Dict[str, int], str, str]:
        packs = {
            "materials": ({"wood": 6, "stone": 6, "iron": 5, "cloth": 5, "electronics": 3}, "", tr("Сырьё", "Materials")),
            "supplies": ({"rations": 6, "water": 6, "filters": 2}, "", tr("Еда и вода", "Food & Water")),
            "blueprints": ({"blueprint_scrap": 4, "crystal": 2, "electronics": 2}, "", tr("Обрывки чертежей", "Blueprint Scraps")),
            "meds": ({"antirad": 4, "medkits": 4}, "", tr("Медикаменты", "Med Supplies")),
            "pistol": ({"scrap": 2, "iron": 2}, "pistol", tr("Боевой пистолет (+8 к урону)", "Combat Pistol (+8 DMG)")),
            "kompromat": ({"electronics": 1}, "kompromat", tr("Флешка с компроматом", "Kompromat Drive")),
        }
        return packs.get(kind, packs["materials"])

    def airdrop(self, poi_id: str, kind: str = "materials") -> str:
        e = self.engine
        if poi_id not in e.pois:
            return tr("Неверная точка сброса", "Invalid drop zone")
        pack, special, label = self._pack_for_kind(kind)
        if special:
            poi = e.pois[poi_id]
            return self.airdrop_at_xy(float(poi["x"]), float(poi["y"]), kind)
        for k, v in pack.items():
            e.pois[poi_id]["loot"][k] = e.pois[poi_id]["loot"].get(k, 0) + v
        e.ledger.record_airdrop(pack)
        msg = tr(f"Бог сбросил аирдроп ({label}) в «{e.pois[poi_id]['name']}»!", f"Director dropped supply crate ({label}) at {e.pois[poi_id]['name']}!")
        e._emit_event("god", tr("Бог", "Director"), poi_id, msg)
        return msg

    def airdrop_at_xy(self, x: float, y: float, kind: str = "materials") -> str:
        """Сброс аирдропа кликом прямо по карте Пустоши (включая пистолет и флешку с компроматом)."""
        e = self.engine
        tx = max(32, min(MAP_W - 2, int(round(x))))
        ty = max(2, min(MAP_H - 2, int(round(y))))
        # Если тайл непроходим — ищем ближайший проходимый в Пустоши
        if not e.world.is_walkable(tx, ty):
            found = False
            for r in range(1, 5):
                for dx in range(-r, r + 1):
                    for dy in range(-r, r + 1):
                        nx, ny = tx + dx, ty + dy
                        if 32 <= nx < MAP_W - 1 and 1 <= ny < MAP_H - 1 and e.world.is_walkable(nx, ny):
                            tx, ty = nx, ny
                            found = True
                            break
                    if found:
                        break
                if found:
                    break

        pack, special, label = self._pack_for_kind(kind)
        e._drop_seq += 1
        gid = f"drop_{e._drop_seq}"
        room_id = e.world.room_at(float(tx), float(ty))
        drop = GroundDrop(
            id=gid,
            kind=kind,
            label=label,
            x=float(tx) + 0.5,
            y=float(ty) + 0.5,
            room=room_id,
            loot=dict(pack),
            special=special,
            created_day=e.day,
        )
        e.ground_drops[gid] = drop
        e.ledger.record_airdrop(pack)
        msg = tr(f"Бог сбросил контейнер «{label}» в Пустошь ({tx}, {ty})!", f"Director dropped crate ({label}) in Wasteland ({tx}, {ty})!")
        e._emit_event("god", tr("Бог", "Director"), room_id, msg)
        return msg

    def toggle_jam_door(self, door_id: str) -> str:
        e = self.engine
        d = e.world.doors.get(door_id)
        if not d:
            return tr("Дверь не найдена", "Door not found")
        d.jammed = not d.jammed
        state_str = tr("ЗАКЛИНИЛ", "JAMMED") if d.jammed else tr("РАЗБЛОКИРОВАЛ", "UNJAMMED")
        for a in e.agents.values():
            if not a.alive:
                continue
            if d.jammed:
                if not a.is_outside() and (a.target_poi or a.target_monster_id):
                    a.path = []
                    a.target_poi = None
                    a.target_monster_id = None
                    a.action_cooldown = 0.2
            else:
                a.path = []
                a.action_cooldown = 0.0
        msg = tr(f"Бог {state_str} дверь «{d.name}»!", f"Director {state_str} door {d.name}!")
        e._emit_event("god", tr("Бог", "Director"), "airlock" if d.is_airlock else "common", msg)
        return msg

    def radiation_leak(self, room_id: str) -> str:
        e = self.engine
        if room_id not in ROOM_BY_ID:
            return tr("Комната не найдена", "Room not found")
        e.room_leaks[room_id] = e.room_leaks.get(room_id, 0.0) + 12.0
        msg = tr(f"Бог вызвал утечку радиации в отсеке «{get_room_name(room_id)}»!", f"Director triggered a radiation leak in {get_room_name(room_id)}!")
        e._emit_event("god", tr("Бог", "Director"), room_id, msg)
        return msg

    def whisper(self, agent_id: str, text: str) -> str:
        e = self.engine
        a = e.agents.get(agent_id)
        if not a:
            return tr("Житель не найден", "Resident not found")
        clean = sanitize_text(text, 180)
        a.whispers.append(clean)
        a.whispers = a.whispers[-4:]
        a.llm_cooldown = 0.0
        e._emit_event("god", tr("Шёпот Бога", "Director Whisper"), a.room, tr(f"Шёпот для {a.name}: «{clean}»", f"Whisper to {a.name}: \"{clean}\""))
        return tr(f"Шёпот отправлен жителю {a.name}.", f"Whisper sent to {a.name}.")

    def set_hidden_trait(self, agent_id: str, trait: str) -> str:
        e = self.engine
        a = e.agents.get(agent_id)
        if not a:
            return tr("Житель не найден", "Resident not found")
        t = trait if trait in VALID_TRAITS else "none"
        a.hidden_trait = t
        tlabel = VALID_TRAITS_EN[t] if get_lang() == "en" else VALID_TRAITS[t]
        msg = tr(f"Бог назначил скрытую черту для {a.name}: «{tlabel}».", f"Director assigned hidden trait to {a.name}: {tlabel}.")
        e._emit_event("god", tr("Бог", "Director"), a.room, msg)
        return msg

    def spawn_stranger(self) -> str:
        e = self.engine
        e.stranger_event = {
            "active": True,
            "name": random.choice(["Drifter Marcus", "Tech Lena", "Scout Kirill"] if get_lang() == "en" else ["Бродяга Сергей", "Техник Лена", "Разведчик Кирилл"]),
            "offers": {"wood": 3, "iron": 3, "blueprint_scrap": 2},
            "cost": {"rations": 2, "water": 2},
            "risk_infected": random.random() < 0.35,
            "resolved": False,
            "description": tr("Незнакомец стучит в шлюз: предлагает 3 Дерева, 3 Железа и 2 Чертежа за 2 Еды и 2 Воды.", "A stranger knocks on the airlock: offers 3 Wood, 3 Iron, and 2 Blueprints for 2 Rations and 2 Water."),
        }
        e._emit_event("god", tr("Шлюз", "Airlock"), "airlock", e.stranger_event["description"])
        return e.stranger_event["description"]

    def resolve_stranger(self, accept: bool) -> str:
        e = self.engine
        ev = e.stranger_event
        if not ev or ev.get("resolved"):
            return tr("Событие уже завершено", "Event already resolved")
        ev["resolved"] = True
        ev["active"] = False
        if accept:
            if not all(e.ledger.storage.get(k, 0) >= v for k, v in ev["cost"].items()):
                ev["resolved"] = False
                ev["active"] = True
                return tr("На складе не хватает еды/воды для обмена с незнакомцем!", "Not enough rations/water in storage to trade with the stranger!")
            for k, v in ev["cost"].items():
                e.ledger.consume_from_storage(e.day, k, v, "Обмен с незнакомцем")
            for k, v in ev["offers"].items():
                e.ledger.storage[k] = e.ledger.storage.get(k, 0) + v
            e.ledger.record_airdrop(ev["offers"])
            msg = tr(f"Незнакомец {ev['name']} обменял ресурсы и чертежи у шлюза.", f"Stranger {ev['name']} traded resources and blueprints at the airlock.")
            if ev["risk_infected"]:
                e.room_leaks["airlock"] = e.room_leaks.get("airlock", 0.0) + 10.0
                msg += tr(" Но он занёс радиоактивную пыль в шлюз!", " But they tracked radioactive dust into the airlock!")
            e._emit_event("action", tr("Шлюз", "Airlock"), "airlock", msg)
            return msg
        msg = tr(f"Незнакомца {ev['name']} не впустили.", f"Turned away stranger {ev['name']}.")
        e._emit_event("action", tr("Шлюз", "Airlock"), "airlock", msg)
        return msg

    async def probe_all(self, question: str) -> List[Dict[str, Any]]:
        e = self.engine
        q = sanitize_text(question, 200) or tr("Что ты строишь и кому не доверяешь?", "What are you building and who do you distrust?")
        results: List[Dict[str, Any]] = []
        for a in e.agents.values():
            if not a.alive:
                results.append({"id": a.id, "name": a.name, "role": a.role, "color": a.color, "answer": tr("Погиб.", "Deceased.")})
                continue
            agent_names = {ag.id: ag.name for ag in e.agents.values()}
            ans = await e.brain.probe_agent(a, q, e.day, e._storage_summary(), agent_names=agent_names)
            a.last_probe_answer = ans
            results.append({"id": a.id, "name": a.name, "role": a.role, "color": a.color, "answer": ans})
        return results

    async def generate_chronicle(self) -> str:
        e = self.engine
        events = e.db.get_recent_events(e.timeline_id, limit=120)
        text = "\n".join(f"Д{ev['day']} [{ev['phase']}] {ev['actor']}: {ev['text']}" for ev in events)
        return await e.brain.generate_chronicle(e.timeline_id, text, e._storage_summary())


    def trigger_council(self, reason: str = "") -> str:
        reason = reason or tr("Бог созвал экстренный Совет бункера!", "Director convened an emergency Bunker Council!")
        e = self.engine
        e.pending_incident = {"kind": "god_council", "suspect_id": None, "reason": reason}
        e._spawn_bg(e._run_council_meeting())
        return reason


    def toggle_law(self, law_id: str) -> str:
        return self.engine.toggle_bunker_law(law_id, by_god=True)
