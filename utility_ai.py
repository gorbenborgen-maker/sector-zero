"""Реактивный 20 TPS Utility AI (v2) с анти-лупом скафандра/шлюза и анти-лупом бартера:
- Если агент уже в скафандре и идёт на вылазку/охоту (и шлюз открыт) — НЕ снимает скафандр!
- Если шлюз заклинен — спокойно снимает скафандр и работает в бункере; после разблокировки снова выходит!
- Ремонт скафандра ЗА РЕСУРСЫ (железо + ткань, при 0% капремонт + электроника).
- Охота на монстров Пустоши ради обрывков чертежей и ресурсов, изучение 1000 рецептов и прямой бартер.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from i18n import tr
from config import (
    get_build_name,
    get_resource_label,
    BUILD_RECIPES,
    BUNKER_PROJECTS,
    COOK_RATIONS_COST,
    HIGH_STRESS_THRESHOLD,
    SUIT_CRITICAL_INTEGRITY,
    SUIT_OVERHAUL_COST,
    SUIT_PATCH_COST,
    SUIT_REPAIR_TRIGGER_INTEGRITY,
    WATER_PURIFY_COST_BASIC,
    WATER_PURIFY_COST_PURIFIER,
)
from crafting_catalog import find_craftable_recipe
from economy import EconomyLedger
from models import AgentState, Monster, Suit

FURNITURE_ORDER = ("bed", "workbench", "locker", "station")


def next_desired_furniture(agent: AgentState) -> Optional[str]:
    for key in FURNITURE_ORDER:
        if key not in agent.built_items:
            return key
    return None


def needed_material_for_agent(agent: AgentState, storage: Dict[str, int]) -> Optional[str]:
    nf = next_desired_furniture(agent)
    if nf:
        for res, qty in BUILD_RECIPES[nf]["cost"].items():
            have = agent.inventory.get(res, 0) + agent.private_stash.get(res, 0) + storage.get(res, 0)
            if have < qty:
                return res
    return None


def choose_best_poi(pois: Dict[str, Dict], preferred_res: Optional[str] = None) -> Optional[str]:
    best_id: Optional[str] = None
    best_score = -1.0
    for pid, p in pois.items():
        loot = p["loot"]
        total = sum(loot.values())
        if total <= 0:
            continue
        score = total / (1.0 + p["rad_per_10s"] * 0.14)
        if preferred_res and loot.get(preferred_res, 0) > 0:
            score += 45.0
        if score > best_score:
            best_score = score
            best_id = pid
    return best_id


def choose_best_monster(agent: AgentState, monsters: List[Monster]) -> Optional[Monster]:
    power = 1 + (agent.weapon_bonus // 4) + (agent.armor_bonus // 3) + (1 if agent.combat_mult >= 1.2 else 0)
    max_tier = min(4, max(1, power))
    alive = [m for m in monsters if m.alive and m.tier <= max_tier]
    if not alive:
        alive = [m for m in monsters if m.alive]
    if not alive:
        return None
    alive.sort(key=lambda m: (abs(m.tier - max_tier), (m.x - agent.x) ** 2 + (m.y - agent.y) ** 2))
    return alive[0]


def _can_afford_cost(agent: AgentState, cost: Dict[str, int], storage: Dict[str, int]) -> bool:
    return all(
        agent.inventory.get(k, 0) + agent.private_stash.get(k, 0) + storage.get(k, 0) >= v
        for k, v in cost.items()
    )


def _nearest_drop(agent: AgentState, ground_drops: Optional[Dict[str, object]]):
    if not ground_drops:
        return None
    return min(
        ground_drops.values(),
        key=lambda g: (getattr(g, "x", 35.0) - agent.x) ** 2 + (getattr(g, "y", 14.0) - agent.y) ** 2,
    )


def _can_afford_suit_repair(agent: AgentState, suit: Suit, storage: Dict[str, int]) -> bool:
    cost = SUIT_OVERHAUL_COST if suit.integrity <= 0.1 else SUIT_PATCH_COST
    return all(
        agent.inventory.get(k, 0) + agent.private_stash.get(k, 0) + storage.get(k, 0) >= v
        for k, v in cost.items()
    )


def choose_autonomous_goal(
    agent: AgentState,
    phase: str,
    storm_active: bool,
    power_on: bool,
    airlock_jammed: bool,
    generator_integrity: float,
    storage: Dict[str, int],
    suits: Dict[str, Suit],
    pois: Dict[str, Dict],
    monsters: List[Monster],
    all_agents: Dict[str, AgentState],
    allow_barter: bool = True,
    corpses: Optional[Dict[str, object]] = None,
    ground_drops: Optional[Dict[str, object]] = None,
    current_day: int = 1,
    beacon_needed: Optional[Dict[str, int]] = None,
    active_laws: Optional[List[str]] = None,
    projects_needed: Optional[Dict[str, Dict[str, int]]] = None,
    has_water_purifier: bool = False,
    room_leaks: Optional[Dict[str, float]] = None,
    active_quest_id: Optional[str] = None,
) -> Tuple[str, Optional[str], str]:
    """Возвращает (goal_type, target_id, human_label)."""
    if not agent.alive or agent.exiled:
        return ("idle", None, tr("Неактивен", "Idle"))

    my_suit = suits.get(agent.suit_id) if agent.suit_id else None

    # 1. Логика СНАРУЖИ (Пустошь): безопасность, продолжение охоты/добычи, либо возврат в шлюз снять скафандр
    if agent.is_outside():
        # Жители дорожат жизнью (смерть необратима!): отступают раньше при падении HP/радиации/скафандра
        emergency_run = my_suit is not None and my_suit.integrity <= 5.0
        if emergency_run:
            suit_bad = False
            rad_abort = 46.0
        else:
            has_spare_filters = storage.get("filters", 0) > 0
            suit_bad = my_suit is None or (has_spare_filters and my_suit.filter_charge < 18) or my_suit.integrity < 22.0
            rad_abort = 48.0 if not has_spare_filters else 52.0
        if storm_active or suit_bad or agent.hp < 52 or agent.radiation > rad_abort or phase == "night" or agent.energy < 24:
            return ("return_airlock", "airlock", tr("Бережёт жизнь — срочно в шлюз", "Preserving life — rushing to airlock"))
        # Подбор сброшенного Богом аирдропа в Пустоши — главный приоритет снаружи!
        gd_out = _nearest_drop(agent, ground_drops)
        if gd_out is not None:
            return ("pickup_drop", gd_out.id, tr(f"Идёт к аирдропу: {gd_out.label}", f"Heading to airdrop: {gd_out.label}"))
        # Продолжаем активную охоту на монстра в Пустоши!
        if agent.target_monster_id:
            mob = next((m for m in monsters if m.id == agent.target_monster_id and m.alive), None)
            if mob:
                return ("hunt_monster", mob.id, tr(f"Охотится на {mob.name} (T{mob.tier})", f"Hunting {mob.name} (T{mob.tier})"))
        # Подбор лута с тела погибшего в Пустоши
        if corpses:
            cp = next((c for c in corpses.values() if c.x >= 30 and sum(c.loot.values()) > 0), None)
            if cp is not None:
                return ("loot_corpse", cp.id, tr(f"Забирает лут с тела ({cp.name})", f"Looting body ({cp.name})"))
        # Продолжаем активную добычу ресурсов в точке Пустоши!
        if agent.target_poi and agent.target_poi in pois and sum(pois[agent.target_poi]["loot"].values()) > 0:
            return ("expedition", agent.target_poi, tr(f"Добывает ресурсы: {pois[agent.target_poi]['name']}", f"Scavenging: {pois[agent.target_poi]['name']}"))
        # Если миссия снаружи завершена — возвращаемся в шлюз сдать скафандр (и не бродим в нём по бункеру!)
        return ("return_airlock", "airlock", tr("Возвращается с вылазки в шлюз", "Returning from expedition to airlock"))

    # 2. АНТИ-ЛУП СКАФАНДРА: если агент ВНУТРИ и уже надел скафандр:
    #    - если скафандр исправен, шлюз ОТКРЫТ и у него есть цель снаружи -> ПРОДОЛЖАЕТ ВЫХОД, не снимает!
    #    - если шлюз заклинен или цель пропала или ночь/буря -> чинит (если надо) и ставит на стойку!
    if agent.suit_id and not agent.is_outside():
        if my_suit and my_suit.integrity < SUIT_REPAIR_TRIGGER_INTEGRITY and _can_afford_suit_repair(agent, my_suit, storage):
            return ("repair_suit", "airlock", tr("Чинит скафандр ресурсами", "Repairing hazmat suit with materials"))

        no_intact_suits = not any(su.integrity > 5.0 for su in suits.values())
        no_repair_mats = storage.get("iron", 0) < 1 or storage.get("cloth", 0) < 1
        allow_emergency_suit = no_intact_suits and no_repair_mats and agent.target_poi is not None
        manual_fuel_run = (not power_on) and (storage.get("fuel", 0) == 0 and storage.get("coal", 0) < 2) and agent.target_poi in ("poi_convoy", "poi_quarry", "poi_iron_vein")
        can_go_out = (
            not airlock_jammed
            and not storm_active
            and (power_on or manual_fuel_run)
            and phase in ("morning", "day", "evening")
            and my_suit is not None
            and (my_suit.integrity > 15.0 or allow_emergency_suit)
            and agent.hp > (44 if storage.get('medkits', 0) == 0 else 58)
            and agent.radiation < (36.0 if allow_emergency_suit else 42.0)
            and agent.energy > 30
        )
        # КРИТИЧЕСКИЙ ФИКС v10: если в Пустоши лежит аирдроп, не снимаем скафандр — выходим за ним!
        gd_in = _nearest_drop(agent, ground_drops)
        if can_go_out and gd_in is not None:
            return ("pickup_drop", gd_in.id, tr(f"Выходит за аирдропом: {gd_in.label}", f"Heading out for airdrop: {gd_in.label}"))
        if can_go_out and agent.target_monster_id:
            mob = next((m for m in monsters if m.id == agent.target_monster_id and m.alive), None)
            if mob:
                return ("hunt_monster", mob.id, tr(f"Выходит на охоту: {mob.name}", f"Heading out to hunt: {mob.name}"))
        if can_go_out and agent.target_poi and agent.target_poi in pois:
            return ("expedition", agent.target_poi, tr(f"Выходит в Пустошь: {pois[agent.target_poi]['name']}", f"Heading to wasteland: {pois[agent.target_poi]['name']}"))

        if agent.room == "airlock":
            return ("drop_suit", "airlock", tr("Ставит скафандр на стойку", "Storing hazmat suit on rack"))
        return ("return_airlock", "airlock", tr("Несёт скафандр в шлюз", "Carrying suit back to airlock"))

    # 3. Если в шлюзе есть изношенный/сломанный скафандр и хватает ресурсов -> чиним! (закон suit_first повышает порог до 88%)
    repair_thresh = 88.0 if "suit_first" in set(active_laws or []) else SUIT_REPAIR_TRIGGER_INTEGRITY
    for s in suits.values():
        if s.in_bunker and not s.owner_id and s.integrity < repair_thresh:
            if _can_afford_suit_repair(agent, s, storage):
                return ("repair_suit", "airlock", tr("Идёт чинить скафандр в шлюз", "Going to airlock to repair suit"))

    # 4. Изучение найденного обрывка чертежа (открывает рецепты из 1000!)
    if agent.inventory.get("blueprint_scrap", 0) >= 1:
        return ("study_blueprint", agent.private_room, tr("Изучает обрывок чертежа", "Studying blueprint scrap"))

    # 4b. Каскадные нервные срывы RimWorld при стрессе >= 80
    if agent.stress >= HIGH_STRESS_THRESHOLD:
        rival = next(
            (
                o for o in all_agents.values()
                if o.id != agent.id and o.alive and not o.is_outside()
                and agent.trust.get(o.id, 0.0) < 10.0
                and ((o.x - agent.x) ** 2 + (o.y - agent.y) ** 2) <= 9.0
            ),
            None,
        )
        if rival is not None:
            return ("panic_scuffle", rival.id, tr(f"Нервный срыв: стычка с {rival.name}!", f"Breakdown: scuffle with {rival.name}!"))
        if agent.hunger > 45 and storage.get("rations", 0) >= 2:
            return ("break_binge", "common", tr("Нервный срыв: обжорство на складе!", "Breakdown: bingeing at storage!"))
        if agent.built_items and agent.stress >= 90.0:
            return ("break_vandal", agent.private_room, tr("Нервный срыв: крушит мебель!", "Breakdown: smashing furniture!"))
        if agent.energy < 45:
            return ("break_catatonic", agent.room, tr("Кататонический ступор!", "Catatonic breakdown!"))
        return ("panic_calm", agent.private_room, tr("Паникует — пытается успокоиться", "Panicking — trying to calm down"))

    # 4c. Подбор лута с тела погибшего внутри бункера
    if corpses:
        cp_in = next((c for c in corpses.values() if c.x < 30 and sum(c.loot.values()) > 0), None)
        if cp_in is not None:
            return ("loot_corpse", cp_in.id, tr(f"Собирает вещи погибшего ({cp_in.name})", f"Recovering gear from {cp_in.name}"))

    laws = set(active_laws or [])
    # 5. Сон при низкой энергии, ночью или при законе Комендантский час
    if agent.energy < 30 or (phase == "night" and (agent.energy < 80 or "curfew" in laws)):
        lbl = tr("Спит на кровати", "Sleeping in bed") if "bed" in agent.built_items else tr("Спит на бетоне (нет кровати)", "Sleeping on concrete (no bed)")
        return ("sleep", agent.private_room, lbl)

    # 5b. Устранение радиационной утечки в бункере (чтобы утечка не висела вечно!)
    if room_leaks and agent.hp > 50 and agent.radiation < 60:
        leak_rid = next((rid for rid, val in room_leaks.items() if val >= 1.0 and rid != "wasteland"), None)
        if leak_rid and (agent.id == "eng" or room_leaks[leak_rid] >= 6.0):
            return ("seal_leak", leak_rid, tr("Устраняет утечку радиации", "Sealing radiation leak"))

    # 6. Медблок при ранении или радиации (учитывает лимит бесплатного лечения при 0 антирада/аптечек!)
    has_ar = storage.get("antirad", 0) > 0
    has_mk = storage.get("medkits", 0) > 0
    need_med_rad = (agent.radiation >= 34 and has_ar) or (agent.radiation >= 42)
    need_med_hp = (agent.hp < 62 and has_mk) or (agent.hp < 52)
    if need_med_rad or need_med_hp:
        return ("medbay", "medbay", tr("Идёт лечиться в Медблок", "Heading to Medbay for treatment"))

    # 7. Обмен продукции на еду/воду в Раздатчике (с защитой от голодного софт-лока work_for_food!)
    craft_mats_total = sum(
        storage.get(k, 0) + agent.inventory.get(k, 0)
        for k in ("wood", "iron", "cloth", "scrap", "stone")
    )
    starving_override = agent.hunger >= 82 or agent.thirst >= 82 or craft_mats_total == 0
    work_ok = ("work_for_food" not in laws) or (agent.goods_produced_total > 0 or len(agent.built_items) > 0) or starving_override
    dispenser_has_stock = storage.get("rations", 0) >= 1 or storage.get("water", 0) >= 1
    if work_ok and dispenser_has_stock and agent.inventory.get("goods", 0) >= 1 and (agent.hunger > 35 or agent.thirst > 35 or agent.inventory.get("rations", 0) == 0 or agent.inventory.get("water", 0) == 0):
        return ("exchange_food_water", "common", tr("Меняет товары на еду/воду со склада", "Exchanging goods for food/water"))

    # 7a. Аварийный паёк со склада при остром голоде/жажде, если нет товаров для обмена (иначе смерть при полном складе!)
    need_emerg_food = agent.hunger >= 75 and agent.inventory.get("rations", 0) == 0 and storage.get("rations", 0) >= 1
    need_emerg_water = agent.thirst >= 75 and agent.inventory.get("water", 0) == 0 and storage.get("water", 0) >= 1
    if work_ok and (need_emerg_food or need_emerg_water):
        return ("emergency_ration", "common", tr("Берёт аварийный паёк со склада", "Taking emergency ration from storage"))

    # 7b. Добыча воды очисткой сырья (резервируем 2 угля на генератор, если топливо на нуле и жажда не критическая!)
    coal_gen_reserve = 2 if storage.get("fuel", 0) == 0 else 0
    def _can_afford_with_coal_reserve(cost: Dict[str, int], critical_need: bool) -> bool:
        for k, v in cost.items():
            own = agent.inventory.get(k, 0) + agent.private_stash.get(k, 0)
            st_avail = storage.get(k, 0)
            if k == "coal" and coal_gen_reserve > 0 and not critical_need:
                st_avail = max(0, st_avail - coal_gen_reserve)
            if own + st_avail < v:
                return False
        return True

    need_water = agent.thirst > 42 or (storage.get("water", 0) <= 3 and agent.inventory.get("water", 0) == 0)
    if need_water:
        w_cost = WATER_PURIFY_COST_PURIFIER if has_water_purifier else WATER_PURIFY_COST_BASIC
        if _can_afford_with_coal_reserve(w_cost, agent.thirst >= 80):
            return ("purify_water", "common", tr("Очищает воду из сырья", "Purifying water from raw materials"))

    # 7c. Приготовление/консервация пайков из сырья при нехватке еды!
    need_food = agent.hunger > 45 or (storage.get("rations", 0) <= 3 and agent.inventory.get("rations", 0) == 0)
    if need_food and _can_afford_with_coal_reserve(COOK_RATIONS_COST, agent.hunger >= 80):
        return ("cook_rations", "common", tr("Готовит сухой паёк из сырья", "Cooking dry rations from supplies"))

    # 7d. Борьба за ресурсы при остром голоде/жажде и пустом складе (драма!)
    desperate_food = agent.hunger > 62 and storage.get("rations", 0) <= 2 and agent.inventory.get("rations", 0) == 0
    desperate_water = agent.thirst > 62 and storage.get("water", 0) <= 2 and agent.inventory.get("water", 0) == 0
    if desperate_food or desperate_water:
        want_k = "water" if desperate_water else "rations"
        target_holder = next(
            (
                o for o in all_agents.values()
                if o.id != agent.id and o.alive and not o.exiled and not o.is_outside()
                and o.inventory.get(want_k, 0) >= 1 and agent.trust.get(o.id, 0.0) < 15.0
            ),
            None,
        )
        if target_holder is not None:
            return ("scarcity_clash", target_holder.id, tr(f"Борется с {target_holder.name} за припасы!", f"Fighting {target_holder.name} for supplies!"))

    # 7e. Если в Пустоши лежит сброшенный Богом аирдроп и есть свободный скафандр — СРАЗУ бежим за ним!
    suit_allowed_now = agent.suit_ban_until_day <= current_day
    free_suit_now = suit_allowed_now and any(s.in_bunker and not s.owner_id and s.integrity > 15.0 for s in suits.values())
    if (
        ground_drops
        and free_suit_now
        and not airlock_jammed
        and not storm_active
        and power_on
        and phase in ("morning", "day", "evening")
        and agent.hp > 60
        and agent.radiation < 40.0
        and agent.energy > 30
    ):
        gd_now = _nearest_drop(agent, ground_drops)
        if gd_now is not None:
            return ("pickup_drop", gd_now.id, tr(f"Срочно идёт за аирдропом: {gd_now.label}", f"Rushing to airdrop: {gd_now.label}"))

    # 7f. ПРИОРИТЕТ ВЫЖИВАНИЯ v2.1: добыча еды/воды/топлива/фильтров/ремонтного сырья РАНЬШЕ мебели и бартера!
    needs_repair_reserve = any(su.integrity < 65.0 for su in suits.values())
    no_intact_suits_now = not any(su.integrity > 5.0 for su in suits.values())
    no_repair_mats_now = storage.get("iron", 0) < 1 or storage.get("cloth", 0) < 1
    free_working_suit_early = suit_allowed_now and any(su.in_bunker and not su.owner_id and su.integrity > 5.0 for su in suits.values())
    emergency_suit_early = suit_allowed_now and no_intact_suits_now and no_repair_mats_now and any(su.in_bunker and not su.owner_id for su in suits.values())
    urgent_scarcity = []
    if storage.get("fuel", 0) < 4 or (storage.get("fuel", 0) == 0 and storage.get("coal", 0) < 8):
        urgent_scarcity.extend(["fuel", "coal"])
    if storage.get("water", 0) < 6:
        urgent_scarcity.extend(["water", "coal"])
    if storage.get("rations", 0) < 6:
        urgent_scarcity.extend(["rations", "wood", "coal"])
    if storage.get("filters", 0) < 2:
        urgent_scarcity.append("filters")
    if needs_repair_reserve and storage.get("iron", 0) < 2:
        urgent_scarcity.append("iron")
    if needs_repair_reserve and storage.get("cloth", 0) < 2:
        urgent_scarcity.append("cloth")
    need_power_fuel = (not power_on) and (storage.get("fuel", 0) == 0 and storage.get("coal", 0) < 2)
    if (
        urgent_scarcity
        and not airlock_jammed
        and not storm_active
        and (power_on or need_power_fuel)
        and phase in ("morning", "day", "evening")
        and agent.hp > (46 if not has_mk else 62)
        and agent.radiation < (36.0 if emergency_suit_early and not free_working_suit_early else (45.0 if not has_ar else 38.0))
        and agent.energy > 32
        and (free_working_suit_early or emergency_suit_early)
    ):
        search_list = ["fuel", "coal"] if need_power_fuel else urgent_scarcity
        for sc_res in search_list:
            poi_sc = choose_best_poi(pois, preferred_res=sc_res)
            if poi_sc and pois[poi_sc]["loot"].get(sc_res, 0) > 0:
                return ("expedition", poi_sc, tr(f"Срочно добывает {get_resource_label(sc_res)}: {pois[poi_sc]['name']}", f"Urgently scavenging {get_resource_label(sc_res)}: {pois[poi_sc]['name']}"))

    # 8. ПРЯМОЙ БАРТЕР с соседом (с анти-луп кулдауном!)
    need_mat = needed_material_for_agent(agent, storage)
    if allow_barter:
        for other in all_agents.values():
            if other.id == agent.id or not other.alive or other.is_outside():
                continue
            if other.id in agent.boycott_ids or agent.id in other.boycott_ids:
                continue
            need_other = needed_material_for_agent(other, storage)
            deal = EconomyLedger.find_mutual_barter(agent, other, need_mat, need_other)
            if deal is not None:
                return ("barter", other.id, tr(f"Идёт на бартер с {other.name}", f"Going to barter with {other.name}"))

    # 9. Строительство мебели в личной комнате (с резервом iron>=2, cloth>=2 на ремонт скафандров!)
    nf = next_desired_furniture(agent)
    if nf:
        rec = BUILD_RECIPES[nf]
        def _avail_for_build(res_k: str) -> int:
            own = agent.inventory.get(res_k, 0) + agent.private_stash.get(res_k, 0)
            st_avail = storage.get(res_k, 0)
            if needs_repair_reserve and res_k in ("iron", "cloth"):
                st_avail = max(0, st_avail - 2)
            return own + st_avail
        can_build = all(_avail_for_build(k) >= v for k, v in rec["cost"].items())
        if can_build:
            label = agent.station_name if nf == "station" else rec["name"]
            return (f"build:{nf}", agent.private_room, tr(f"Строит «{get_build_name(nf)}» в комнате", f"Building {get_build_name(nf)} in room"))

    # 9b. Вклад в глобальный проект «Радиомаяк эвакуации» (финальная цель бункера!)
    if beacon_needed and (active_quest_id == "q5_beacon_escape" or "beacon_priority" in laws or "workbench" in agent.built_items or agent.strategy_focus == "beacon"):
        for b_res, b_rem in beacon_needed.items():
            if b_rem > 0 and agent.inventory.get(b_res, 0) >= 1:
                return (f"beacon:{b_res}", "common", tr(f"Собирает Радиомаяк ({get_resource_label(b_res)})", f"Building Evacuation Beacon ({get_resource_label(b_res)})"))

    # 9c. Вклад в коллективные проекты бункера (Водоочиститель, Арсенал шлюза)
    if projects_needed and (active_quest_id in ("q3_clean_water", "q4_armory_or_craft") or "bed" in agent.built_items or "beacon_priority" in laws):
        for pid, p_need in projects_needed.items():
            pname = BUNKER_PROJECTS.get(pid, {}).get("name", pid)
            for p_res, p_rem in p_need.items():
                if p_rem > 0 and agent.inventory.get(p_res, 0) >= 1:
                    return (f"project:{pid}:{p_res}", "common", tr(f"Строит «{pname}» ({get_resource_label(p_res)})", f"Building {pname} ({get_resource_label(p_res)})"))

    # 10. Крафт предмета из каталога 1000 рецептов (оружие/броня/товары)
    craftable = find_craftable_recipe(
        agent.unlocked_recipes,
        agent.inventory,
        has_workbench=("workbench" in agent.built_items),
        has_station=("station" in agent.built_items),
        prefer_category="armor" if (agent.strategy_focus == "armor_first" and agent.armor_bonus < 6) else ("weapons" if agent.weapon_bonus < 6 else ("armor" if agent.armor_bonus < 4 else None)),
    )
    if craftable:
        return (f"craft:{craftable['id']}", agent.private_room, tr(f"Крафтит «{craftable['name']}»", f"Crafting T{craftable.get('tier', 1)} item ({craftable['id']})"))

    # 11. Ремонт генератора
    if (generator_integrity < 65 or not power_on) and (agent.id == "eng" or generator_integrity < 40):
        return ("repair", "generator", tr("Чинит генератор", "Repairing generator"))

    # 12. Вылазка в Пустошь (целый скафандр > 5% либо аварийный выход при полном дефиците ремонта)
    suit_allowed = agent.suit_ban_until_day <= current_day
    free_working_suit = suit_allowed and any(su.in_bunker and not su.owner_id and su.integrity > 5.0 for su in suits.values())
    emergency_damaged_suit = suit_allowed and no_intact_suits_now and no_repair_mats_now and any(su.in_bunker and not su.owner_id for su in suits.values())
    if (
        not airlock_jammed
        and phase in ("morning", "day", "evening")
        and not storm_active
        and power_on
        and agent.hp > (48 if not has_mk else 62)
        and agent.radiation < (44.0 if not has_ar else 36.0)
        and agent.energy > 35
        and (free_working_suit or emergency_damaged_suit)
    ):
        # Если в Пустоши лежит аирдроп от Бога — главный приоритет на его подбор!
        gd = _nearest_drop(agent, ground_drops)
        if gd is not None:
            return ("pickup_drop", gd.id, tr(f"Идёт за аирдропом: {gd.label}", f"Heading to airdrop: {gd.label}"))
        # При дефиците топлива, воды, еды или угля приоритетно идём добывать нужное!
        scarcity_order = []
        if storage.get("fuel", 0) <= 3:
            scarcity_order.append("fuel")
        if storage.get("water", 0) <= 4:
            scarcity_order.extend(["water", "coal"])
        if storage.get("rations", 0) <= 4:
            scarcity_order.extend(["rations", "wood", "coal"])
        for sc_res in scarcity_order:
            poi_sc = choose_best_poi(pois, preferred_res=sc_res)
            if poi_sc and pois[poi_sc]["loot"].get(sc_res, 0) > 0:
                return ("expedition", poi_sc, tr(f"Срочно ищет припасы: {pois[poi_sc]['name']}", f"Urgently scavenging: {pois[poi_sc]['name']}"))
        # Охотятся боевые роли или те, кто уже построил кровать+верстак; остальные сначала добывают сырьё!
        want_hunt = (active_quest_id == "q2_wasteland_purge" and agent.hp > 68) or agent.strategy_focus == "hunt" or agent.id in ("guard", "stalker") or ("workbench" in agent.built_items and len(agent.unlocked_recipes) < 40)
        mob = choose_best_monster(agent, monsters) if want_hunt else None
        if mob is not None:
            return ("hunt_monster", mob.id, tr(f"Охотится на {mob.name} (T{mob.tier})", f"Hunting {mob.name} (T{mob.tier})"))

        poi = choose_best_poi(pois, preferred_res=need_mat)
        if poi:
            return ("expedition", poi, tr(f"Добывает ресурсы: {pois[poi]['name']}", f"Scavenging: {pois[poi]['name']}"))

    # 13. Ожидание / общение в Общем зале
    return ("patrol_common", "common", tr("Общается в Общем зале", "Socializing in Common Hall"))
