"""Каталог ровно из 1000 уникальных рецептов и предметов крафта для SECTOR ZERO v2.
Изначально открыто только 20 базовых рецептов; остальные 980 открываются через обрывки чертежей (blueprint_scrap),
которые выпадают с монстров в Пустоши и находятся в контейнерах/луте.
"""
from __future__ import annotations

import random
from typing import Any, Dict, List, Optional

# 10 категорий × 100 рецептов = ровно 1000 рецептов!
CATEGORIES = [
    ("furniture", "Мебель и база", "🛏"),
    ("tools", "Инструменты", "⛏"),
    ("weapons", "Оружие", "⚔️"),
    ("armor", "Защита и броня", "🛡"),
    ("suit_parts", "Запчасти скафандра", "🧰"),
    ("electronics", "Электроника", "🔌"),
    ("chemistry", "Медицина и химия", "🧪"),
    ("food_tech", "Еда и очистка воды", "🥫"),
    ("barter_goods", "Бартерные товары", "📦"),
    ("relics", "Модули и реликвии", "💎"),
]

# Стартовые рецепты (только 20 доступны в самом начале!)
STARTER_RECIPES: List[Dict[str, Any]] = [
    {"id": "rec_0001", "name_en": "Field Bed", "name": "Походная кровать", "category": "furniture", "tier": 1, "station": "hand",
     "ingredients": {"wood": 2, "cloth": 2}, "barter_value": 12, "effect": {"type": "furniture", "key": "bed"}},
    {"id": "rec_0002", "name_en": "Workbench", "name": "Рабочий верстак", "category": "furniture", "tier": 1, "station": "hand",
     "ingredients": {"wood": 3, "stone": 2}, "barter_value": 15, "effect": {"type": "furniture", "key": "workbench"}},
    {"id": "rec_0003", "name_en": "Personal Safe Locker", "name": "Личный сейф-шкаф", "category": "furniture", "tier": 1, "station": "workbench",
     "ingredients": {"iron": 2, "wood": 1}, "barter_value": 14, "effect": {"type": "furniture", "key": "locker"}},
    {"id": "rec_0004", "name_en": "Specialty Station", "name": "Специализированный станок", "category": "furniture", "tier": 2, "station": "workbench",
     "ingredients": {"iron": 3, "electronics": 2, "stone": 2}, "barter_value": 30, "effect": {"type": "furniture", "key": "station"}},
    {"id": "rec_0005", "name_en": "Stone Pickaxe", "name": "Каменная кирка", "category": "tools", "tier": 1, "station": "workbench",
     "ingredients": {"wood": 1, "stone": 2}, "barter_value": 9, "effect": {"type": "gather", "bonus": 1}},
    {"id": "rec_0006", "name_en": "Stone Axe", "name": "Каменный топор", "category": "tools", "tier": 1, "station": "workbench",
     "ingredients": {"wood": 1, "stone": 2}, "barter_value": 9, "effect": {"type": "gather", "bonus": 1}},
    {"id": "rec_0007", "name_en": "Iron Knife", "name": "Железный нож", "category": "weapons", "tier": 1, "station": "workbench",
     "ingredients": {"iron": 2, "wood": 1}, "barter_value": 14, "effect": {"type": "weapon", "atk": 4}},
    {"id": "rec_0008", "name_en": "Reinforced Club", "name": "Армированная дубинка", "category": "weapons", "tier": 1, "station": "workbench",
     "ingredients": {"wood": 2, "scrap": 2}, "barter_value": 12, "effect": {"type": "weapon", "atk": 3}},
    {"id": "rec_0009", "name_en": "Cloth Vest", "name": "Тканевый жилет", "category": "armor", "tier": 1, "station": "workbench",
     "ingredients": {"cloth": 3}, "barter_value": 11, "effect": {"type": "armor", "def": 2}},
    {"id": "rec_0010", "name_en": "Scrap Metal Shield", "name": "Щит из профнастила", "category": "armor", "tier": 1, "station": "workbench",
     "ingredients": {"scrap": 2, "wood": 2}, "barter_value": 13, "effect": {"type": "armor", "def": 3}},
    {"id": "rec_0011", "name_en": "Hazmat Suit Patch", "name": "Заплатка скафандра", "category": "suit_parts", "tier": 1, "station": "workbench",
     "ingredients": {"cloth": 2, "iron": 1}, "barter_value": 14, "effect": {"type": "goods", "yield": 2}},
    {"id": "rec_0012", "name_en": "Charcoal Filter", "name": "Угольный фильтр", "category": "food_tech", "tier": 1, "station": "workbench",
     "ingredients": {"coal": 2, "cloth": 1}, "barter_value": 11, "effect": {"type": "goods", "yield": 2}},
    {"id": "rec_0013", "name_en": "Canned Ration", "name": "Консервный паёк", "category": "food_tech", "tier": 1, "station": "workbench",
     "ingredients": {"wood": 1, "water": 1}, "barter_value": 10, "effect": {"type": "goods", "yield": 2}},
    {"id": "rec_0014", "name_en": "Copper Coil", "name": "Медная катушка", "category": "electronics", "tier": 1, "station": "workbench",
     "ingredients": {"copper": 2, "iron": 1}, "barter_value": 13, "effect": {"type": "goods", "yield": 2}},
    {"id": "rec_0015", "name_en": "Field Bandage", "name": "Полевой бинт", "category": "chemistry", "tier": 1, "station": "hand",
     "ingredients": {"cloth": 2}, "barter_value": 8, "effect": {"type": "goods", "yield": 1}},
    {"id": "rec_0016", "name_en": "Fastener Crate", "name": "Ящик крепежа", "category": "barter_goods", "tier": 1, "station": "workbench",
     "ingredients": {"scrap": 2, "wood": 1}, "barter_value": 12, "effect": {"type": "goods", "yield": 2}},
    {"id": "rec_0017", "name_en": "Iron Ingot", "name": "Слиток железа", "category": "barter_goods", "tier": 1, "station": "workbench",
     "ingredients": {"iron": 2, "coal": 1}, "barter_value": 15, "effect": {"type": "goods", "yield": 2}},
    {"id": "rec_0018", "name_en": "Stone Block", "name": "Каменный блок", "category": "furniture", "tier": 1, "station": "hand",
     "ingredients": {"stone": 2}, "barter_value": 7, "effect": {"type": "goods", "yield": 1}},
    {"id": "rec_0019", "name_en": "Wooden Planks", "name": "Деревянные доски", "category": "furniture", "tier": 1, "station": "hand",
     "ingredients": {"wood": 2}, "barter_value": 7, "effect": {"type": "goods", "yield": 1}},
    {"id": "rec_0020", "name_en": "Simple Flashlight", "name": "Простой фонарь", "category": "relics", "tier": 1, "station": "workbench",
     "ingredients": {"copper": 1, "coal": 1}, "barter_value": 10, "effect": {"type": "goods", "yield": 2}},
]


CATEGORIES_EN = {
    "furniture": "Furniture & Base",
    "tools": "Tools",
    "weapons": "Weapons",
    "armor": "Armor & Defense",
    "suit_parts": "Hazmat Suit Parts",
    "electronics": "Electronics",
    "chemistry": "Medicine & Chemistry",
    "food_tech": "Food & Water Tech",
    "barter_goods": "Barter Goods",
    "relics": "Modules & Relics",
}

_ADJECTIVES_EN = [
    "Makeshift", "Reinforced", "Armored", "Tempered", "Bunker",
    "Titanium", "Quartz", "Composite", "Tactical", "Experimental",
    "Cryogenic", "Plasma", "Magnetic", "Isotope", "Industrial",
    "Field", "Shielded", "Modular", "Precision", "Relic",
]

_NOUNS_BY_CAT_EN: Dict[str, List[str]] = {
    "furniture": ["Rack", "Lamp", "Heater", "Partition", "Table"],
    "tools": ["Pickaxe", "Cutter", "Multitool", "Welder", "Vein Scanner"],
    "weapons": ["Machete", "Crossbow", "Shotgun", "Taser", "Railgun"],
    "armor": ["Chestplate", "Helmet", "Exo-Shield", "Bracers", "Armor Plate"],
    "suit_parts": ["Airlock Valve", "Helmet Visor", "O₂ Regulator", "Suit Membrane", "Armored Cuff"],
    "electronics": ["Controller", "Capacitor", "Radio Module", "Memory Board", "Inverter"],
    "chemistry": ["Stimulant", "Antitoxin", "Coagulant", "Iodine Solution", "Bio-Gel"],
    "food_tech": ["Distiller", "Dry Ration", "Protein Bar", "Water Membrane", "Thermos"],
    "barter_goods": ["Gear Set", "Cable Spool", "Drill Set", "Optic Lens", "Power Supply"],
    "relics": ["Power Core", "Targeting Chip", "Crystal Buffer", "Stabilizer", "Sector Artifact"],
}

_ADJECTIVES = [
    "Кустарный", "Усиленный", "Армированный", "Закалённый", "Бункерный",
    "Титановый", "Кварцевый", "Композитный", "Тактический", "Экспериментальный",
    "Криогенный", "Плазменный", "Магнитный", "Изотопный", "Промышленный",
    "Полевой", "Экранированный", "Модульный", "Высокоточный", "Реликтовый",
]

_NOUNS_BY_CAT: Dict[str, List[str]] = {
    "furniture": ["стеллаж", "светильник", "обогреватель", "перегородка", "стол"],
    "tools": ["кирка", "резак", "мультитул", "сварщик", "сканер жил"],
    "weapons": ["мачете", "арбалет", "дробовик", "электрошок", "рельсотрон"],
    "armor": ["нагрудник", "шлем", "экзо-щиток", "наручи", "бронепластина"],
    "suit_parts": ["гермоклапан", "визор шлема", "регулятор O₂", "мембрана костюма", "бронеманжета"],
    "electronics": ["контроллер", "конденсатор", "радиомодуль", "плата памяти", "инвертор"],
    "chemistry": ["стимулятор", "антитоксин", "коагулянт", "раствор йода", "био-гель"],
    "food_tech": ["дистиллятор", "сухпай", "протеин-батон", "мембрана воды", "термос"],
    "barter_goods": ["набор шестерён", "катушка кабеля", "набор свёрл", "линза оптики", "блок питания"],
    "relics": ["ядро энергии", "чип наведения", "кристалл-буфер", "стабилизатор", "артефакт сектора"],
}

_TIER_MATERIALS: Dict[int, List[tuple[str, str]]] = {
    1: [("wood", "stone"), ("scrap", "cloth"), ("iron", "wood"), ("stone", "coal")],
    2: [("iron", "coal"), ("copper", "scrap"), ("iron", "cloth"), ("wood", "copper")],
    3: [("iron", "electronics"), ("copper", "coal"), ("stone", "electronics"), ("scrap", "iron")],
    4: [("electronics", "crystal"), ("iron", "crystal"), ("copper", "electronics"), ("cloth", "crystal")],
    5: [("crystal", "electronics"), ("crystal", "iron"), ("crystal", "copper"), ("crystal", "scrap")],
}


def build_crafting_catalog() -> Dict[str, Dict[str, Any]]:
    """Генерирует ровно 1000 уникальных рецептов крафта (20 базовых + 980 закрытых через обрывки чертежей)."""
    catalog: Dict[str, Dict[str, Any]] = {}
    used_names: set[str] = set()

    for r in STARTER_RECIPES:
        item = dict(r)
        item["unlocked_by_default"] = True
        catalog[item["id"]] = item
        used_names.add(item["name"])

    seq = len(STARTER_RECIPES) + 1
    cat_counts: Dict[str, int] = {c[0]: 0 for c in CATEGORIES}
    for r in catalog.values():
        cat_counts[r["category"]] += 1

    for cat_id, _cat_label, _cat_icon in CATEGORIES:
        nouns = _NOUNS_BY_CAT[cat_id]
        idx_in_cat = 0
        while cat_counts[cat_id] < 100:
            adj = _ADJECTIVES[idx_in_cat % len(_ADJECTIVES)]
            noun = nouns[(idx_in_cat // len(_ADJECTIVES)) % len(nouns)]
            adj_en = _ADJECTIVES_EN[idx_in_cat % len(_ADJECTIVES_EN)]
            noun_en = _NOUNS_BY_CAT_EN[cat_id][(idx_in_cat // len(_ADJECTIVES_EN)) % len(_NOUNS_BY_CAT_EN[cat_id])]
            mk = (idx_in_cat // (len(_ADJECTIVES) * len(nouns))) + 1
            tier = min(5, 1 + (idx_in_cat // 20))
            name = f"{adj} {noun}" if mk == 1 else f"{adj} {noun} Mk.{mk}"
            name_en = f"{adj_en} {noun_en}" if mk == 1 else f"{adj_en} {noun_en} Mk.{mk}"
            if name in used_names:
                name = f"{adj} {noun} #{seq}"
                name_en = f"{adj_en} {noun_en} #{seq}"
            used_names.add(name)

            mat_pair = _TIER_MATERIALS[tier][idx_in_cat % len(_TIER_MATERIALS[tier])]
            qty1 = 1 + (tier // 2)
            qty2 = 1 + ((idx_in_cat + tier) % 2)
            ingredients = {mat_pair[0]: qty1, mat_pair[1]: qty2}
            if tier >= 4:
                ingredients["coal"] = 1

            station = "hand" if (tier == 1 and idx_in_cat % 4 == 0) else ("workbench" if tier <= 3 else "station")
            barter_value = 8 + tier * 8 + (idx_in_cat % 5) * 2

            effect: Dict[str, Any]
            if cat_id == "weapons":
                effect = {"type": "weapon", "atk": 3 + tier * 3}
            elif cat_id == "armor":
                effect = {"type": "armor", "def": 2 + tier * 2}
            elif cat_id == "tools":
                effect = {"type": "gather", "bonus": tier}
            else:
                effect = {"type": "goods", "yield": 1 + tier}

            rid = f"rec_{seq:04d}"
            catalog[rid] = {
                "id": rid,
                "name": name,
                "name_en": name_en,
                "category": cat_id,
                "tier": tier,
                "station": station,
                "ingredients": ingredients,
                "barter_value": barter_value,
                "effect": effect,
                "unlocked_by_default": False,
            }
            seq += 1
            idx_in_cat += 1
            cat_counts[cat_id] += 1

    return catalog


CRAFTING_CATALOG: Dict[str, Dict[str, Any]] = build_crafting_catalog()
DEFAULT_UNLOCKED_IDS: List[str] = [rid for rid, r in CRAFTING_CATALOG.items() if r["unlocked_by_default"]]
LOCKED_RECIPE_IDS: List[str] = [rid for rid, r in CRAFTING_CATALOG.items() if not r["unlocked_by_default"]]


def unlock_random_recipes(unlocked: List[str], count: int = 2, max_tier: int = 5) -> List[Dict[str, Any]]:
    """Открывает `count` новых закрытых рецептов (с приоритетом младших тиров)."""
    known = set(unlocked)
    candidates = [
        r for r in CRAFTING_CATALOG.values()
        if r["id"] not in known and r["tier"] <= max_tier
    ]
    if not candidates:
        candidates = [r for r in CRAFTING_CATALOG.values() if r["id"] not in known]
    if not candidates:
        return []
    candidates.sort(key=lambda r: (r["tier"], random.random()))
    pool = candidates[: max(12, count * 6)]
    picked = random.sample(pool, min(count, len(pool)))
    for r in picked:
        unlocked.append(r["id"])
    return picked


def find_craftable_recipe(
    unlocked: List[str],
    inventory: Dict[str, int],
    has_workbench: bool,
    has_station: bool,
    prefer_category: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Выбирает самый полезный доступный рецепт, на который хватает ресурсов в рюкзаке."""
    best: Optional[Dict[str, Any]] = None
    best_score = -1
    for rid in unlocked:
        r = CRAFTING_CATALOG.get(rid)
        if not r:
            continue
        if r["effect"].get("type") == "furniture":
            continue
        if r["station"] == "workbench" and not has_workbench:
            continue
        if r["station"] == "station" and not has_station:
            continue
        if not all(inventory.get(k, 0) >= v for k, v in r["ingredients"].items()):
            continue
        score = r["barter_value"] + (25 if prefer_category and r["category"] == prefer_category else 0)
        if score > best_score:
            best_score = score
            best = r
    return best
