"""Карта 52×30 (v2): 6 личных комнат (доступ только владельцу), Общий зал • Бартер и Раздатчик, Генераторная, Медблок, Шлюз (ремонт скафандра за ресурсы) и Пустошь с жилами дерева, камня, железа и руинами."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from config import MAP_H, MAP_W, VISION_RADIUS_TILES

TILE_BUNKER_FLOOR = 0
TILE_WALL = 1
TILE_WASTELAND = 2
TILE_DOOR = 3
TILE_AIRLOCK = 4
TILE_RUINS_FLOOR = 5
TILE_PRIVATE_FLOOR = 6


@dataclass
class RoomDef:
    id: str
    name: str
    x1: int
    y1: int
    x2: int
    y2: int
    zone: str  # "bunker" | "private" | "airlock" | "wasteland"
    color: str
    rad_per_10s: float = 0.0
    anchor: Tuple[int, int] = (0, 0)
    owner_id: Optional[str] = None

    def contains(self, x: float, y: float) -> bool:
        return self.x1 <= x <= self.x2 + 0.99 and self.y1 <= y <= self.y2 + 0.99


@dataclass
class DoorDef:
    id: str
    name: str
    x: int
    y: int
    is_airlock: bool = False
    owner_id: Optional[str] = None
    jammed: bool = False
    open: bool = True

    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "x": self.x,
            "y": self.y,
            "is_airlock": self.is_airlock,
            "owner_id": self.owner_id,
            "jammed": self.jammed,
            "open": self.open,
        }


# Компоновка 52×30 (без торгового зала — прямой бартер между жителями в Общем зале!):
# Верх (y=2..8):    room_eng (2..8), room_stalker (10..16), room_medic (18..24)
# Центр (y=10..19): generator (2..7), common (9..19), medbay (21..25), airlock (27..30)
# Низ (y=21..27):   room_hacker (2..8), room_qm (10..16), room_guard (18..24)
# Пустошь (x=33..50): Роща дерева, Супермаркет, Каменный карьер, Аптека, Железная жила, Конвой, Военный блокпост
ROOMS: List[RoomDef] = [
    # 6 личных комнат (жильё + рабочая зона, изначально ГОЛЫЙ БЕТОН)
    RoomDef("room_eng", "Комната Виктора", 2, 2, 8, 8, "private", "#231e19", 0.0, (5, 5), owner_id="eng"),
    RoomDef("room_stalker", "Комната Лисы", 10, 2, 16, 8, "private", "#182420", 0.0, (13, 5), owner_id="stalker"),
    RoomDef("room_medic", "Комната Алисы", 18, 2, 24, 8, "private", "#18222a", 0.0, (21, 5), owner_id="medic"),
    RoomDef("room_hacker", "Комната Кота", 2, 21, 8, 27, "private", "#211b2b", 0.0, (5, 24), owner_id="hacker"),
    RoomDef("room_qm", "Комната Марка", 10, 21, 16, 27, "private", "#281b20", 0.0, (13, 24), owner_id="quartermaster"),
    RoomDef("room_guard", "Комната Грома", 18, 21, 24, 27, "private", "#291a1a", 0.0, (21, 24), owner_id="guard"),

    # Общие отсеки бункера
    RoomDef("generator", "Генераторная", 2, 10, 7, 19, "bunker", "#292218", 0.0, (4, 14)),
    RoomDef("common", "Общий зал • Бартер и Еда", 9, 10, 19, 19, "bunker", "#1d232d", 0.0, (14, 14)),
    RoomDef("medbay", "Медблок", 21, 10, 25, 19, "bunker", "#17262d", 0.0, (23, 14)),

    # Шлюз и ремонт скафандров за ресурсы
    RoomDef("airlock", "Шлюз • Скафандры", 27, 12, 30, 17, "airlock", "#2e2318", 0.4, (28, 14)),

    # Пустошь: природные жилы (дерево, камень, железо, уголь, медь) + руины
    RoomDef("poi_forest", "Роща (Дерево)", 33, 2, 40, 7, "wasteland", "#222b1e", 2.5, (36, 4)),
    RoomDef("poi_market", "Супермаркет", 42, 2, 49, 7, "wasteland", "#312d25", 4.0, (45, 4)),
    RoomDef("poi_quarry", "Карьер (Камень)", 33, 10, 40, 15, "wasteland", "#2a2825", 4.5, (36, 12)),
    RoomDef("poi_pharmacy", "Аптека и Текстиль", 42, 10, 49, 15, "wasteland", "#23302f", 6.5, (45, 12)),
    RoomDef("poi_iron_vein", "Железная жила", 33, 18, 40, 23, "wasteland", "#2e2420", 7.0, (36, 20)),
    RoomDef("poi_convoy", "Свалка / Конвой", 33, 25, 40, 28, "wasteland", "#312621", 8.0, (36, 26)),
    RoomDef("poi_military", "Военный блокпост", 42, 18, 49, 27, "wasteland", "#2c2122", 11.5, (45, 22)),
]

ROOM_BY_ID: Dict[str, RoomDef] = {r.id: r for r in ROOMS}

ROOM_NAMES_EN: Dict[str, str] = {
    "room_eng": "Victor's Room",
    "room_stalker": "Fox's Room",
    "room_medic": "Alice's Room",
    "room_hacker": "Cat's Room",
    "room_qm": "Mark's Room",
    "room_guard": "Thunder's Room",
    "generator": "Generator",
    "common": "Common Hall • Barter & Food",
    "medbay": "Medbay",
    "airlock": "Airlock • Suits",
    "poi_forest": "Grove (Wood)",
    "poi_market": "Supermarket",
    "poi_quarry": "Quarry (Stone)",
    "poi_pharmacy": "Pharmacy & Textiles",
    "poi_iron_vein": "Iron Vein",
    "poi_convoy": "Scrapyard / Convoy",
    "poi_military": "Military Outpost",
    "wasteland": "Wasteland",
}

DOOR_NAMES_EN: Dict[str, str] = {
    "door_eng": "Victor's Door",
    "door_stalker": "Fox's Door",
    "door_medic": "Alice's Door",
    "door_hacker": "Cat's Door",
    "door_qm": "Mark's Door",
    "door_guard": "Thunder's Door",
    "door_gen": "Generator Entrance",
    "door_medbay": "Medbay Entrance",
    "door_airlock_in": "Inner Airlock",
    "door_airlock_out": "Outer Blast Hatch",
}


def get_room_name(room_id: str, lang: Optional[str] = None) -> str:
    from i18n import get_lang
    use_en = (lang or get_lang()) == "en"
    if use_en:
        if room_id in ROOM_NAMES_EN:
            return ROOM_NAMES_EN[room_id]
        return ROOM_BY_ID[room_id].name if room_id in ROOM_BY_ID else room_id
    if room_id == "wasteland":
        return "Пустошь"
    return ROOM_BY_ID[room_id].name if room_id in ROOM_BY_ID else room_id


def get_door_name(door_id: str, lang: Optional[str] = None) -> str:
    from i18n import get_lang
    use_en = (lang or get_lang()) == "en"
    if use_en and door_id in DOOR_NAMES_EN:
        return DOOR_NAMES_EN[door_id]
    for d in INITIAL_DOORS:
        if d.id == door_id:
            return d.name
    return door_id


INITIAL_DOORS: List[DoorDef] = [
    # Личные двери (доступ ТОЛЬКО владельцу!)
    DoorDef("door_eng", "Дверь Виктора", 5, 9, owner_id="eng"),
    DoorDef("door_stalker", "Дверь Лисы", 13, 9, owner_id="stalker"),
    DoorDef("door_medic", "Дверь Алисы", 22, 9, owner_id="medic"),
    DoorDef("door_hacker", "Дверь Кота", 5, 20, owner_id="hacker"),
    DoorDef("door_qm", "Дверь Марка", 13, 20, owner_id="quartermaster"),
    DoorDef("door_guard", "Дверь Грома", 22, 20, owner_id="guard"),

    # Общие двери бункера
    DoorDef("door_gen", "Вход в Генераторную", 8, 14),
    DoorDef("door_medbay", "Вход в Медблок", 20, 14),
    DoorDef("door_airlock_in", "Внутренний шлюз", 26, 14, is_airlock=True),
    DoorDef("door_airlock_out", "Внешний гермолюк", 31, 14, is_airlock=True),
]

INITIAL_POIS: Dict[str, Dict] = {
    "poi_forest": {
        "name": "Роща (Дерево)",
        "x": 36, "y": 4,
        "rad_per_10s": 2.5,
        "loot": {"wood": 16, "cloth": 5},
        "regen": {"wood": 2, "cloth": 1},
    },
    "poi_market": {
        "name": "Супермаркет",
        "x": 45, "y": 4,
        "rad_per_10s": 4.2,
        "loot": {"rations": 12, "water": 14, "cloth": 6, "filters": 4, "blueprint_scrap": 2},
        "regen": {},
    },
    "poi_quarry": {
        "name": "Карьер (Камень)",
        "x": 36, "y": 12,
        "rad_per_10s": 4.5,
        "loot": {"stone": 16, "coal": 12, "copper": 6},
        "regen": {"stone": 1, "coal": 2},
    },
    "poi_pharmacy": {
        "name": "Аптека и Текстиль",
        "x": 45, "y": 12,
        "rad_per_10s": 6.5,
        "loot": {"antirad": 7, "medkits": 4, "cloth": 7, "water": 4, "electronics": 4, "blueprint_scrap": 2},
        "regen": {},
    },
    "poi_iron_vein": {
        "name": "Железная жила",
        "x": 36, "y": 20,
        "rad_per_10s": 7.0,
        "loot": {"iron": 16, "copper": 9, "coal": 7},
        "regen": {"iron": 1, "coal": 1},
    },
    "poi_convoy": {
        "name": "Свалка / Конвой",
        "x": 36, "y": 26,
        "rad_per_10s": 8.0,
        "loot": {"scrap": 14, "fuel": 9, "electronics": 6, "iron": 6, "blueprint_scrap": 2},
        "regen": {},
    },
    "poi_military": {
        "name": "Военный блокпост",
        "x": 45, "y": 22,
        "rad_per_10s": 11.5,
        "loot": {"electronics": 7, "crystal": 5, "iron": 7, "rations": 3, "blueprint_scrap": 3},
        "regen": {},
    },
}


class WorldMap:
    def __init__(self) -> None:
        self.width = MAP_W
        self.height = MAP_H
        self.tiles: List[List[int]] = [[TILE_WASTELAND for _ in range(MAP_W)] for _ in range(MAP_H)]
        self.doors: Dict[str, DoorDef] = {}
        self._build_grid()

    def _build_grid(self) -> None:
        for y in range(1, 29):
            for x in range(1, 27):
                self.tiles[y][x] = TILE_WALL

        for y in range(11, 19):
            for x in range(26, 32):
                self.tiles[y][x] = TILE_WALL

        for r in ROOMS:
            if r.zone == "private":
                tile_type = TILE_PRIVATE_FLOOR
            elif r.zone == "bunker":
                tile_type = TILE_BUNKER_FLOOR
            elif r.zone == "airlock":
                tile_type = TILE_AIRLOCK
            else:
                tile_type = TILE_RUINS_FLOOR
            for y in range(r.y1, r.y2 + 1):
                for x in range(r.x1, r.x2 + 1):
                    self.tiles[y][x] = tile_type

        self.doors = {
            d.id: DoorDef(d.id, d.name, d.x, d.y, d.is_airlock, d.owner_id, d.jammed, d.open)
            for d in INITIAL_DOORS
        }
        for d in self.doors.values():
            self.tiles[d.y][d.x] = TILE_AIRLOCK if d.is_airlock else TILE_DOOR

        for ox, oy in ((32, 8), (41, 8), (41, 16), (32, 24)):
            self.tiles[oy][ox] = TILE_WALL

        for x in range(MAP_W):
            self.tiles[0][x] = TILE_WALL
            self.tiles[MAP_H - 1][x] = TILE_WALL
        for y in range(MAP_H):
            self.tiles[y][0] = TILE_WALL
            self.tiles[y][MAP_W - 1] = TILE_WALL

    def door_at(self, x: int, y: int) -> Optional[DoorDef]:
        for d in self.doors.values():
            if d.x == x and d.y == y:
                return d
        return None

    def is_walkable(
        self,
        x: int,
        y: int,
        power_on: bool = True,
        has_suit: bool = True,
        agent_id: Optional[str] = None,
    ) -> bool:
        if not (0 <= x < self.width and 0 <= y < self.height):
            return False
        t = self.tiles[y][x]
        if t == TILE_WALL:
            return False
        d = self.door_at(x, y)
        if d is not None:
            if d.jammed:
                return False
            if d.owner_id is not None and agent_id is not None and d.owner_id != agent_id:
                return False
            if d.is_airlock and not power_on:
                return False
            if d.id == "door_airlock_out" and not has_suit:
                return False
        return True

    def room_at(self, x: float, y: float) -> str:
        for r in ROOMS:
            if r.contains(x, y):
                return r.id
        if x >= 31:
            return "wasteland"
        return "common"

    def radiation_at(self, x: float, y: float, room_leaks: Dict[str, float]) -> float:
        rid = self.room_at(x, y)
        base = room_leaks.get(rid, 0.0)
        if rid in ROOM_BY_ID:
            return base + ROOM_BY_ID[rid].rad_per_10s
        if rid == "wasteland":
            return base + 2.5
        return base

    def can_see(self, ax: float, ay: float, a_room: str, bx: float, by: float, b_room: str) -> bool:
        if a_room == b_room:
            return True
        dist = math.hypot(ax - bx, ay - by)
        if (a_room == "wasteland" or a_room.startswith("poi_")) and (b_room == "wasteland" or b_room.startswith("poi_")):
            return dist <= VISION_RADIUS_TILES * 1.4
        return False

    def to_dict(self) -> Dict:
        return {
            "width": self.width,
            "height": self.height,
            "tiles": self.tiles,
            "rooms": [
                {
                    "id": r.id,
                    "name": get_room_name(r.id),
                    "x1": r.x1, "y1": r.y1, "x2": r.x2, "y2": r.y2,
                    "zone": r.zone,
                    "color": r.color,
                    "rad_per_10s": r.rad_per_10s,
                    "anchor": list(r.anchor),
                    "owner_id": r.owner_id,
                }
                for r in ROOMS
            ],
            "doors": [d.to_dict() for d in self.doors.values()],
        }
