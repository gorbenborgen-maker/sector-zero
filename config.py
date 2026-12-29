"""Конфигурация SECTOR ZERO v2: 1000 рецептов, добыча сырья, монстры с обрывками чертежей, прямой БАРТЕР (без валюты) и ремонт скафандра ЗА РЕСУРСЫ."""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
DB_PATH = DATA_DIR / "sector_zero_v2.db"
STATIC_DIR = PROJECT_DIR / "static"

SERVER_HOST = os.getenv("SZ_HOST", "127.0.0.1")
SERVER_PORT = int(os.getenv("SZ_PORT", "8080"))

# === Ollama: по умолчанию qwen3.5:9b (чистый русский и стабильный JSON; lfm3:1.7b доступен в UI) ===
OLLAMA_BASE_URL = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
DEFAULT_FAST_MODEL = os.getenv("SZ_FAST_MODEL", "qwen3.5:9b")
DEFAULT_DEEP_MODEL = os.getenv("SZ_DEEP_MODEL", "qwen3.5:9b")

OLLAMA_RECOMMENDED_ENV = {
    "OLLAMA_MAX_LOADED_MODELS": "2",
    "OLLAMA_NUM_PARALLEL": "2",
    "OLLAMA_KV_CACHE_TYPE": "q8_0",
    "OLLAMA_FLASH_ATTENTION": "1",
}

DAY_NUM_CTX = 8192
NIGHT_NUM_CTX = 16384
CHRONICLE_NUM_CTX = 65536
DAY_NUM_PREDICT = 220
NIGHT_NUM_PREDICT = 380
CHRONICLE_NUM_PREDICT = 700
MAX_MESSAGE_TOKENS_CHAR_BUDGET = 12000
LLM_MAX_CONCURRENCY = 2
LLM_TIMEOUT_SEC = 45.0

# === Карта 52×30 и тики ===
MAP_W = 52
MAP_H = 30
PHYSICS_TPS = 20
TICK_DT = 1.0 / PHYSICS_TPS
VISION_RADIUS_TILES = 7.5

# === Длительность игрового дня (на скорости x1 = 4 мин) ===
PHASE_DURATIONS = {
    "morning": 25.0,
    "day": 140.0,
    "evening": 45.0,
    "night": 30.0,
}
PHASE_ORDER = ("morning", "day", "evening", "night")

# === Все ресурсы (выживание + добыча сырья в Пустоши + обрывки чертежей + продукция) ===
RESOURCE_KEYS = (
    "rations",          # Еда
    "water",            # Вода
    "fuel",             # Топливо для генератора
    "filters",          # Фильтры
    "antirad",          # Антирад
    "medkits",          # Аптечки
    "wood",             # Дерево (Роща в Пустоши)
    "stone",            # Камень (Карьер)
    "iron",             # Железо (Железная жила / ремонт скафандра)
    "copper",           # Медь
    "coal",             # Уголь
    "scrap",            # Металлолом
    "electronics",      # Электроника (станки / капремонт скафандра)
    "cloth",            # Ткань (кровати / ремонт скафандра)
    "crystal",          # Редкие кристаллы (T4–T5 крафт)
    "blueprint_scrap",  # Обрывки чертежей (выпадают с монстров и лута!)
    "goods",            # Крафтовая продукция (обмен на еду/воду и бартер)
)

RESOURCE_LABELS = {
    "rations": "Еда",
    "water": "Вода",
    "fuel": "Топливо",
    "filters": "Фильтры",
    "antirad": "Антирад",
    "medkits": "Аптечки",
    "wood": "Дерево",
    "stone": "Камень",
    "iron": "Железо",
    "copper": "Медь",
    "coal": "Уголь",
    "scrap": "Лом",
    "electronics": "Электроника",
    "cloth": "Ткань",
    "crystal": "Кристалл",
    "blueprint_scrap": "Чертежи",
    "goods": "Товары",
}
RESOURCE_LABELS_EN = {
    "rations": "Rations",
    "water": "Water",
    "fuel": "Fuel",
    "filters": "Filters",
    "antirad": "Antirad",
    "medkits": "Medkits",
    "wood": "Wood",
    "stone": "Stone",
    "iron": "Iron",
    "copper": "Copper",
    "coal": "Coal",
    "scrap": "Scrap",
    "electronics": "Electronics",
    "cloth": "Cloth",
    "crystal": "Crystal",
    "blueprint_scrap": "Blueprints",
    "goods": "Goods",
}


# Базовая бартерная ценность ресурсов (для справедливого прямого обмена между агентами)
BARTER_VALUES = {
    "wood": 2,
    "stone": 2,
    "coal": 3,
    "cloth": 3,
    "scrap": 3,
    "rations": 4,
    "water": 4,
    "iron": 4,
    "copper": 4,
    "fuel": 5,
    "filters": 5,
    "antirad": 6,
    "medkits": 7,
    "electronics": 7,
    "goods": 5,
    "blueprint_scrap": 9,
    "crystal": 12,
}

# Стартовые ресурсы общего терминала бункера (жёсткий дефицит v10!)
INITIAL_STORAGE = {
    "rations": 12,
    "water": 12,
    "fuel": 8,
    "filters": 5,
    "antirad": 3,
    "medkits": 3,
    "wood": 3,
    "stone": 3,
    "iron": 3,
    "copper": 2,
    "coal": 3,
    "scrap": 3,
    "electronics": 2,
    "cloth": 3,
    "crystal": 0,
    "blueprint_scrap": 0,
    "goods": 0,
}

# Респавн жильных ресурсов Пустоши (редкий и ограниченный, БЕЗ еды/воды)
POI_REGEN_INTERVAL_SEC = 62.0
POI_REGEN_CAP = 10

# Реальные рецепты получения еды и воды из сырья (без магии раздатчика!)
WATER_PURIFY_COST_BASIC = {"coal": 2, "cloth": 1}      # -> +1 чистая вода на верстаке
WATER_PURIFY_COST_PURIFIER = {"coal": 1, "cloth": 1}   # -> +2 чистой воды при построенном Водоочистителе
COOK_RATIONS_COST = {"wood": 1, "coal": 1} # -> +1 сухой паёк (консервация/варка)

# Дополнительные коллективные проекты развития бункера (помимо Радиомаяка)
BUNKER_PROJECTS = {
    "water_purifier": {
        "name": "Водоочиститель",
        "name_en": "Water Purifier",
        "icon": "💧",
        "need": {"iron": 4, "copper": 3, "coal": 3, "cloth": 2},
        "desc": "Позволяет очищать 1 Уголь + 1 Ткань в 2 чистой воды.",
        "desc_en": "Purifies 1 Coal + 1 Cloth into 2 clean Water.",
    },
    "airlock_armory": {
        "name": "Арсенал шлюза",
        "name_en": "Airlock Armory",
        "icon": "🛡️",
        "need": {"iron": 5, "stone": 4, "electronics": 3},
        "desc": "Снижает износ скафандров на 30% и даёт +3 к атаке всем жителям.",
        "desc_en": "Cuts suit wear by 30% and grants +3 attack to all residents.",
    },
}

INITIAL_SUITS = [
    {"id": "suit_1", "name": "Скафандр Альфа", "name_en": "Hazmat Suit Alpha", "integrity": 100.0, "filter_charge": 100.0},
    {"id": "suit_2", "name": "Скафандр Бета", "name_en": "Hazmat Suit Beta", "integrity": 86.0, "filter_charge": 92.0},
    {"id": "suit_3", "name": "Скафандр Гамма", "name_en": "Hazmat Suit Gamma", "integrity": 74.0, "filter_charge": 85.0},
]

# === Балансная система поломки и ремонта скафандра ЗА РЕСУРСЫ ===
SUIT_WEAR_PER_SEC_NORMAL = 0.16       # ~8-10% износа за вылазку (баланс v2.1)
SUIT_WEAR_PER_SEC_STORM = 0.55        # В бурю износ в ~3.4 раза быстрее
SUIT_WORN_INTEGRITY = 60.0            # 30–59%: Потёртый (защита 70%, фильтр x1.35)
SUIT_CRITICAL_INTEGRITY = 30.0        # 1–29%: Критический (защита 35%, фильтр x1.8)
SUIT_REPAIR_TRIGGER_INTEGRITY = 58.0  # Ниже 58% жители стараются чинить скафандр за ресурсы

# Ресурсные затраты на ремонт скафандра:
# - Обычный ремонт (1%..99%): 1 Железо + 1 Ткань восстанавливают +40% прочности и +50% фильтра
# - Капитальный ремонт при полной поломке (0%): 2 Железа + 2 Ткани + 1 Электроника восстанавливают до 85%!
SUIT_PATCH_COST = {"iron": 1, "cloth": 1}
SUIT_PATCH_RESTORE = 40.0
SUIT_OVERHAUL_COST = {"iron": 2, "cloth": 2, "electronics": 1}
SUIT_OVERHAUL_RESTORE = 85.0

# === Рецепты мебели в ЛИЧНОЙ комнате (изначально в комнате пусто — голый бетон!) ===
BUILD_RECIPES = {
    "bed": {
        "name": "Кровать",
        "name_en": "Bed",
        "icon": "🛏",
        "cost": {"wood": 2, "cloth": 2},
        "build_time": 4.2,
        "desc": "Полноценный сон: +55 энергии, -20 стресса",
    },
    "workbench": {
        "name": "Верстак",
        "name_en": "Workbench",
        "icon": "🛠",
        "cost": {"wood": 3, "stone": 2},
        "build_time": 5.0,
        "desc": "Открывает крафт на рабочем столе из каталога 1000 рецептов",
    },
    "locker": {
        "name": "Личный шкаф",
        "name_en": "Personal Locker",
        "icon": "🗄",
        "cost": {"iron": 2, "wood": 1},
        "build_time": 3.5,
        "desc": "Защищённое хранилище ресурсов в личной комнате",
    },
    "station": {
        "name": "Спец-станок",
        "name_en": "Specialty Station",
        "icon": "⚙️",
        "cost": {"iron": 3, "electronics": 2, "stone": 2},
        "build_time": 6.5,
        "desc": "Открывает T4–T5 рецепты и повышает выход продукции",
    },
}

# === Баланс монстров Пустоши (БЕЗ валюты — дроп ресурсов и обрывков чертежей + урон скафандру) ===
MONSTER_TEMPLATES = {
    "rad_rat": {
        "name": "Рад-крыса",
        "name_en": "Rad-Rat",
        "tier": 1,
        "icon": "🐀",
        "color": "#a3e635",
        "max_hp": 38.0,
        "atk": 5.0,
        "suit_dmg": 2.0,
        "blueprint_chance": 0.45,
        "blueprint_qty": (1, 1),
        "loot": [("cloth", 2), ("rations", 1)],
        "zones": ["poi_forest", "poi_market"],
    },
    "ghoul": {
        "name": "Дикий гуль",
        "name_en": "Feral Ghoul",
        "tier": 2,
        "icon": "🧟",
        "color": "#f59e0b",
        "max_hp": 68.0,
        "atk": 9.0,
        "suit_dmg": 3.5,
        "blueprint_chance": 0.65,
        "blueprint_qty": (1, 1),
        "loot": [("scrap", 2), ("iron", 2), ("coal", 1)],
        "zones": ["poi_pharmacy", "poi_quarry", "poi_convoy"],
    },
    "golem": {
        "name": "Шлаковый голем",
        "name_en": "Slag Golem",
        "tier": 3,
        "icon": "🗿",
        "color": "#fb7185",
        "max_hp": 115.0,
        "atk": 14.0,
        "suit_dmg": 5.5,
        "blueprint_chance": 0.85,
        "blueprint_qty": (1, 2),
        "loot": [("stone", 3), ("iron", 2), ("copper", 2)],
        "zones": ["poi_iron_vein", "poi_convoy"],
    },
    "stalker_bot": {
        "name": "Киборг-охотник",
        "name_en": "Hunter Cyborg",
        "tier": 4,
        "icon": "🤖",
        "color": "#ef4444",
        "max_hp": 175.0,
        "atk": 19.0,
        "suit_dmg": 12.5,
        "blueprint_chance": 1.0,
        "blueprint_qty": (2, 3),
        "loot": [("electronics", 2), ("crystal", 2), ("iron", 2)],
        "zones": ["poi_military"],
    },
}

MAX_ACTIVE_MONSTERS = 6
MONSTER_RESPAWN_SEC = 24.0

# === Потребление и штрафы ===
DAILY_FUEL_BUNKER = 1
DAILY_FILTER_BUNKER = 1
STARVATION_HP_LOSS = 15.0
DEHYDRATION_HP_LOSS = 17.0
RAD_SICKNESS_THRESHOLD = 80.0
RAD_SLOW_THRESHOLD = 50.0
RAD_SICKNESS_HP_LOSS = 14.0
HIGH_STRESS_THRESHOLD = 80.0
FILTER_DRAIN_PER_SEC = 100.0 / 55.0
STORM_RAD_MULTIPLIER = 3.0
ANTIRAD_VALUE = 40.0
MEDKIT_VALUE = 35.0
REPAIR_BASE_SCRAP = 2
REPAIR_AMOUNT = 35.0

# === Анти-чит и лимиты ===
TRUST_MIN = -100
TRUST_MAX = 100
TRUST_DAILY_POSITIVE_CAP = 20
TRUST_DECEPTION_PENALTY = -45
TRUST_THEFT_PENALTY = -35
TRUST_HELP_REWARD = 20
CONTAINER_MAX_ATTEMPTS_PER_DAY = 2
PRIVATE_TALKS_MAX_PER_PAIR_PER_DAY = 2
PRIVATE_TALK_MAX_MESSAGES = 4
SELF_IMPROVE_MAX_CHARS = 400
MEMORY_NOTES_MAX_KEEP = 8
MAX_SPEECH_CHARS = 220

# === 6 жителей с личными комнатами и уникальными станками ===
AGENT_TEMPLATES = [
    {
        "id": "eng",
        "name": "Виктор",
        "name_en": "Victor",
        "role": "Инженер",
        "role_en": "Engineer",
        "station_name": "Токарный станок",
        "station_name_en": "Lathe Bench",
        "private_room": "room_eng",
        "color": "#f59e0b",
        "hair": "#78350f",
        "temperature": 0.55,
        "speed": 2.65,
        "outside_speed_mult": 0.9,
        "repair_cost_mult": 0.5,
        "filter_drain_mult": 1.0,
        "rad_mult": 1.0,
        "combat_mult": 1.05,
        "stress_mult": 1.0,
        "heal_mult": 1.0,
        "start_inventory": {"wood": 2, "iron": 2},
        "persona": "Прагматичный механик. Чинит генератор и скафандры, строит мастерскую и меняется металлом по бартеру.",
        "persona_en": "Pragmatic mechanic. Fixes the generator and hazmat suits, builds his workshop, and barters metal.",
        "goal": "Обустроить мастерскую, открыть редкие чертежи и выменивать нужные детали у соседей.",
        "goal_en": "Equip the workshop, unlock rare blueprints, and barter needed parts with neighbors.",
    },
    {
        "id": "stalker",
        "name": "Лиса",
        "name_en": "Fox",
        "role": "Сталкер",
        "role_en": "Stalker",
        "station_name": "Стенд снаряжения",
        "station_name_en": "Gear Rack",
        "private_room": "room_stalker",
        "color": "#10b981",
        "hair": "#064e3b",
        "temperature": 0.72,
        "speed": 3.1,
        "outside_speed_mult": 1.25,
        "repair_cost_mult": 1.4,
        "filter_drain_mult": 0.65,
        "rad_mult": 0.65,
        "combat_mult": 1.2,
        "stress_mult": 0.9,
        "heal_mult": 1.0,
        "start_inventory": {"cloth": 2, "wood": 1},
        "persona": "Быстрая охотница на монстров. Добывает редкое сырьё и обрывки чертежей в Пустоши, торгуется бартером жёстко.",
        "persona_en": "Fast wasteland hunter. Scavenges rare materials and blueprint scraps outside and drives a hard barter.",
        "goal": "Охотиться на мобов ради чертежей, чинить скафандр ресурсами и выгодно меняться.",
        "goal_en": "Hunt wasteland monsters for blueprints, maintain suits, and strike profitable barter deals.",
    },
    {
        "id": "medic",
        "name": "Алиса",
        "name_en": "Alice",
        "role": "Медик",
        "role_en": "Medic",
        "station_name": "Био-синтезатор",
        "station_name_en": "Bio-Synthesizer",
        "private_room": "room_medic",
        "color": "#38bdf8",
        "hair": "#0c4a6e",
        "temperature": 0.60,
        "speed": 2.7,
        "outside_speed_mult": 0.95,
        "repair_cost_mult": 1.1,
        "filter_drain_mult": 1.0,
        "rad_mult": 0.95,
        "combat_mult": 0.85,
        "stress_mult": 0.95,
        "heal_mult": 1.5,
        "start_inventory": {"cloth": 2, "water": 1},
        "start_stash": {"antirad": 1},
        "persona": "Спокойная и расчётливая. Меняет медикаменты и ткань на дерево и железо для своей комнаты.",
        "persona_en": "Calm and calculating. Trades medicine and cloth for wood and iron to furnish her quarters.",
        "goal": "Построить био-синтезатор, собирать хим-рецепты и обеспечивать бункер лекарствами.",
        "goal_en": "Build the Bio-Synthesizer, collect chemical blueprints, and keep the bunker supplied with meds.",
    },
    {
        "id": "hacker",
        "name": "Кот",
        "name_en": "Cat",
        "role": "Хакер",
        "role_en": "Hacker",
        "station_name": "Крипто-сервер",
        "station_name_en": "Crypto Server",
        "private_room": "room_hacker",
        "color": "#a78bfa",
        "hair": "#3b0764",
        "temperature": 0.70,
        "speed": 2.65,
        "outside_speed_mult": 0.9,
        "repair_cost_mult": 1.0,
        "filter_drain_mult": 1.0,
        "rad_mult": 1.0,
        "combat_mult": 0.9,
        "stress_mult": 1.0,
        "heal_mult": 1.0,
        "start_inventory": {"electronics": 1, "copper": 2},
        "persona": "Ироничный технарь. Выменивает коды контейнеров и электронику на стройматериалы и еду.",
        "persona_en": "Sarcastic techie. Trades military container codes and electronics for building supplies and rations.",
        "goal": "Собрать крипто-сервер, изучить максимум из 1000 рецептов и не рисковать под бурей зря.",
        "goal_en": "Assemble the Crypto Server, master crafting recipes, and avoid reckless storm runs.",
    },
    {
        "id": "quartermaster",
        "name": "Марк",
        "name_en": "Mark",
        "role": "Интендант",
        "role_en": "Quartermaster",
        "station_name": "Авто-фасовщик",
        "station_name_en": "Auto-Packer",
        "private_room": "room_qm",
        "color": "#fb7185",
        "hair": "#4c0519",
        "temperature": 0.58,
        "speed": 2.6,
        "outside_speed_mult": 0.9,
        "repair_cost_mult": 1.0,
        "filter_drain_mult": 1.0,
        "rad_mult": 1.0,
        "combat_mult": 1.0,
        "stress_mult": 1.0,
        "heal_mult": 1.0,
        "start_inventory": {"wood": 2, "stone": 2},
        "persona": "Педантичный учётчик. Обожает честный бартер, следит за раздатчиком еды/воды и ловит воров.",
        "persona_en": "Meticulous supply clerk. Enforces fair barter, watches the food/water dispenser, and hunts thieves.",
        "goal": "Обустроить свою зону, координировать бартер и держать запасы бункера под контролем.",
        "goal_en": "Furnish his quarters, coordinate fair barter, and keep bunker supplies under strict control.",
    },
    {
        "id": "guard",
        "name": "Гром",
        "name_en": "Thunder",
        "role": "Охранник",
        "role_en": "Guard",
        "station_name": "Оружейный пресс",
        "station_name_en": "Ammo Press",
        "private_room": "room_guard",
        "color": "#ef4444",
        "hair": "#450a0a",
        "temperature": 0.65,
        "speed": 2.75,
        "outside_speed_mult": 1.05,
        "repair_cost_mult": 1.1,
        "filter_drain_mult": 1.0,
        "rad_mult": 0.9,
        "combat_mult": 1.5,
        "stress_mult": 1.2,
        "heal_mult": 1.0,
        "start_inventory": {"iron": 2, "wood": 1},
        "persona": "Жёсткий боец. Выходит на охоту за големами и киборгами ради чертежей и редкого металла.",
        "persona_en": "Tough fighter. Hunts golems and cyborgs for blueprints and rare alloys.",
        "goal": "Скрафтить мощное оружие и броню, защищать бункер и менять трофеи с монстров по бартеру.",
        "goal_en": "Craft heavy weapons and armor, defend the bunker, and barter monster trophies.",
    },
]

ALLOWED_ACTIONS = {
    "move_to",
    "build_furniture",
    "craft_item",
    "craft_goods",
    "exchange_food_water",
    "barter",
    "hunt_monster",
    "repair_suit",
    "scavenge",
    "propose_deal",
    "share_code",
    "repair",
    "sleep",
    "heal_self",
    "attack",
    "speak",
    "wait",
}


# === Обязательные квесты бункера с дедлайнами и последствиями (v2.2) ===
MANDATORY_QUESTS = [
    {
        "id": "q1_airlock_supply",
        "name": "Разведка периметра",
        "name_en": "Perimeter Recon",
        "desc": "Совершить 6 вылазок в Пустошь до Дня 7",
        "desc_en": "Complete 6 wasteland expeditions by Day 7",
        "deadline_day": 7,
        "target": 6,
    },
    {
        "id": "q2_wasteland_purge",
        "name": "Зачистка Пустоши",
        "name_en": "Wasteland Purge",
        "desc": "Уничтожить 4 монстров до Дня 16",
        "desc_en": "Eliminate 4 wasteland monsters by Day 16",
        "deadline_day": 16,
        "target": 4,
    },
    {
        "id": "q3_clean_water",
        "name": "Чистая вода",
        "name_en": "Clean Water Grid",
        "desc": "Построить Водоочиститель или очистить 16 порций воды до Дня 26",
        "desc_en": "Build Water Purifier or purify 16 water rations by Day 26",
        "deadline_day": 26,
        "target": 16,
    },
    {
        "id": "q4_armory_or_craft",
        "name": "Арсенал и оборона",
        "name_en": "Airlock Armory",
        "desc": "Построить Арсенал шлюза или скрафтить 18 предметов до Дня 38",
        "desc_en": "Build Airlock Armory or craft 18 items by Day 38",
        "deadline_day": 38,
        "target": 18,
    },
    {
        "id": "q5_beacon_escape",
        "name": "Радиомаяк эвакуации",
        "name_en": "Evacuation Beacon",
        "desc": "Завершить сборку Радиомаяка (100%) до Дня 60",
        "desc_en": "Complete the Evacuation Beacon (100%) by Day 60",
        "deadline_day": 60,
        "target": 100,
    },
]


def get_resource_label(key: str, lang: str | None = None) -> str:
    from i18n import get_lang
    use_en = (lang or get_lang()) == "en"
    if use_en:
        return RESOURCE_LABELS_EN.get(key, key)
    return RESOURCE_LABELS.get(key, key)


def get_build_name(key: str, lang: str | None = None) -> str:
    from i18n import get_lang
    use_en = (lang or get_lang()) == "en"
    rec = BUILD_RECIPES.get(key, {})
    return rec.get("name_en", rec.get("name", key)) if use_en else rec.get("name", key)
