"""Серверно-авторитарный реестр экономики v2: закон сохранения, 1000 рецептов крафта, прямой БАРТЕР (без валюты) и ремонт скафандра ЗА РЕСУРСЫ."""
from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Tuple

from anti_cheat import apply_trust_delta, can_attempt_container
from i18n import tr
from config import (
    get_build_name,
    get_resource_label,
    BARTER_VALUES,
    BUILD_RECIPES,
    CONTAINER_MAX_ATTEMPTS_PER_DAY,
    COOK_RATIONS_COST,
    REPAIR_BASE_SCRAP,
    RESOURCE_KEYS,
    RESOURCE_LABELS,
    SUIT_OVERHAUL_COST,
    SUIT_OVERHAUL_RESTORE,
    SUIT_PATCH_COST,
    SUIT_PATCH_RESTORE,
    TRUST_DECEPTION_PENALTY,
    TRUST_HELP_REWARD,
    TRUST_THEFT_PENALTY,
    WATER_PURIFY_COST_BASIC,
    WATER_PURIFY_COST_PURIFIER,
)
from crafting_catalog import CRAFTING_CATALOG, unlock_random_recipes
from models import AgentState, Container, Deal, Suit


class EconomyLedger:
    """Единственный источник правды по всем ресурсам (старт + аирдропы + произведено - потреблено == остаток)."""

    def __init__(self, initial_storage: Dict[str, int]) -> None:
        self.storage: Dict[str, int] = {k: int(initial_storage.get(k, 0)) for k in RESOURCE_KEYS}
        self.initial_total: Dict[str, int] = {k: 0 for k in RESOURCE_KEYS}
        self.airdropped: Dict[str, int] = {k: 0 for k in RESOURCE_KEYS}
        self.produced: Dict[str, int] = {k: 0 for k in RESOURCE_KEYS}
        self.consumed: Dict[str, int] = {k: 0 for k in RESOURCE_KEYS}
        self.storage_log: List[Dict[str, Any]] = []
        self.deals: List[Deal] = []
        self._deal_seq = 0

    def snapshot_initial_total(
        self,
        agents: Dict[str, AgentState],
        pois: Dict[str, Dict],
        containers: Dict[str, Container],
    ) -> None:
        self.initial_total = self.current_total(agents, pois, containers)
        self.airdropped = {k: 0 for k in RESOURCE_KEYS}
        self.produced = {k: 0 for k in RESOURCE_KEYS}
        self.consumed = {k: 0 for k in RESOURCE_KEYS}

    def current_total(
        self,
        agents: Dict[str, AgentState],
        pois: Dict[str, Dict],
        containers: Dict[str, Container],
        corpses: Optional[Dict[str, Any]] = None,
        ground_drops: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, int]:
        totals = {k: int(self.storage.get(k, 0)) for k in RESOURCE_KEYS}
        for a in agents.values():
            for k in RESOURCE_KEYS:
                totals[k] += int(a.inventory.get(k, 0)) + int(a.private_stash.get(k, 0))
        for poi in pois.values():
            for k in RESOURCE_KEYS:
                totals[k] += int(poi["loot"].get(k, 0))
        for c in containers.values():
            if not c.opened:
                for k in RESOURCE_KEYS:
                    totals[k] += int(c.contents.get(k, 0))
        if corpses:
            for cp in corpses.values():
                for k in RESOURCE_KEYS:
                    totals[k] += int(cp.loot.get(k, 0))
        if ground_drops:
            for gd in ground_drops.values():
                for k in RESOURCE_KEYS:
                    totals[k] += int(gd.loot.get(k, 0))
        return totals

    def verify_conservation(
        self,
        agents: Dict[str, AgentState],
        pois: Dict[str, Dict],
        containers: Dict[str, Container],
        corpses: Optional[Dict[str, Any]] = None,
        ground_drops: Optional[Dict[str, Any]] = None,
    ) -> Tuple[bool, Dict[str, int]]:
        cur = self.current_total(agents, pois, containers, corpses=corpses, ground_drops=ground_drops)
        diffs: Dict[str, int] = {}
        ok = True
        for k in RESOURCE_KEYS:
            expected = (
                self.initial_total.get(k, 0)
                + self.airdropped.get(k, 0)
                + self.produced.get(k, 0)
                - self.consumed.get(k, 0)
            )
            diff = cur.get(k, 0) - expected
            if diff != 0:
                ok = False
                diffs[k] = diff
        return ok, diffs

    def _log_storage(self, day: int, actor: str, op: str, resource: str, amount: int, note: str = "") -> None:
        self.storage_log.append({
            "day": day, "actor": actor, "op": op,
            "resource": resource, "amount": amount, "note": note,
        })
        if len(self.storage_log) > 150:
            self.storage_log = self.storage_log[-150:]

    def record_airdrop(self, loot: Dict[str, int]) -> None:
        for k, v in loot.items():
            if k in RESOURCE_KEYS and v > 0:
                self.airdropped[k] = self.airdropped.get(k, 0) + int(v)

    def record_produced(self, resource: str, amount: int) -> None:
        if resource in RESOURCE_KEYS and amount > 0:
            self.produced[resource] = self.produced.get(resource, 0) + int(amount)

    def consume_from_storage(self, day: int, resource: str, amount: int, reason: str) -> int:
        if resource not in RESOURCE_KEYS or amount <= 0:
            return 0
        avail = self.storage.get(resource, 0)
        taken = min(avail, int(amount))
        if taken > 0:
            self.storage[resource] = avail - taken
            self.consumed[resource] = self.consumed.get(resource, 0) + taken
            self._log_storage(day, "Система", "consume", resource, -taken, reason)
        return taken

    def consume_from_agent(self, agent: AgentState, resource: str, amount: int, allow_stash: bool = True) -> int:
        if resource not in RESOURCE_KEYS or amount <= 0:
            return 0
        rem = int(amount)
        taken_total = 0
        inv_avail = agent.inventory.get(resource, 0)
        take_inv = min(inv_avail, rem)
        if take_inv > 0:
            agent.inventory[resource] = inv_avail - take_inv
            if agent.inventory[resource] == 0:
                del agent.inventory[resource]
            rem -= take_inv
            taken_total += take_inv
        if rem > 0 and allow_stash:
            st_avail = agent.private_stash.get(resource, 0)
            take_st = min(st_avail, rem)
            if take_st > 0:
                agent.private_stash[resource] = st_avail - take_st
                if agent.private_stash[resource] == 0:
                    del agent.private_stash[resource]
                rem -= take_st
                taken_total += take_st
        if taken_total > 0:
            self.consumed[resource] = self.consumed.get(resource, 0) + taken_total
        return taken_total

    def agent_has_cost(self, agent: AgentState, cost: Dict[str, int], allow_storage: bool = False) -> bool:
        for res, qty in cost.items():
            have = agent.inventory.get(res, 0) + agent.private_stash.get(res, 0)
            if allow_storage:
                have += self.storage.get(res, 0)
            if have < qty:
                return False
        return True

    def _pay_cost(self, day: int, agent: AgentState, cost: Dict[str, int], reason: str, allow_storage: bool = False) -> bool:
        if not self.agent_has_cost(agent, cost, allow_storage=allow_storage):
            return False
        for res, qty in cost.items():
            rem = qty - self.consume_from_agent(agent, res, qty, allow_stash=True)
            if rem > 0 and allow_storage:
                self.consume_from_storage(day, res, rem, f"{reason} ({agent.name})")
        return True

    # === 1. Строительство мебели в личной комнате ===
    def can_build_furniture(self, agent: AgentState, item_key: str) -> bool:
        if item_key not in BUILD_RECIPES or item_key in agent.built_items:
            return False
        return self.agent_has_cost(agent, BUILD_RECIPES[item_key]["cost"], allow_storage=True)

    def build_furniture(self, day: int, agent: AgentState, item_key: str) -> Tuple[bool, str]:
        if item_key not in BUILD_RECIPES:
            return False, "Неизвестный предмет"
        if item_key in agent.built_items:
            return False, "Уже построено"
        rec = BUILD_RECIPES[item_key]
        if not self._pay_cost(day, agent, rec["cost"], f"Стройка {rec['name']}", allow_storage=True):
            return False, "Не хватает ресурсов"
        agent.built_items.append(item_key)
        label = agent.station_name if item_key == "station" else rec["name"]
        return True, f"Построил(а) «{label}» в своей комнате!"

    # === 2. Изучение обрывков чертежей (открытие рецептов из 1000-каталога) ===
    def study_blueprint(self, agent: AgentState) -> Tuple[bool, str]:
        if agent.inventory.get("blueprint_scrap", 0) < 1:
            return False, "Нет обрывков чертежей"
        self.consume_from_agent(agent, "blueprint_scrap", 1, allow_stash=True)
        max_tier = 5 if "station" in agent.built_items else (3 if "workbench" in agent.built_items else 2)
        opened = unlock_random_recipes(agent.unlocked_recipes, count=2, max_tier=max_tier)
        if not opened:
            return True, "Все 1000 рецептов уже изучены!"
        names = ", ".join(r["name"] for r in opened)
        return True, f"Изучил(а) обрывок чертежа! Открыто: {names} ({len(agent.unlocked_recipes)}/1000)."

    # === 3. Крафт любого открытого рецепта из 1000-каталога ===
    def craft_recipe(self, day: int, agent: AgentState, recipe_id: str) -> Tuple[bool, str]:
        rec = CRAFTING_CATALOG.get(recipe_id)
        if not rec or recipe_id not in agent.unlocked_recipes:
            return False, "Рецепт закрыт"
        if rec["station"] == "workbench" and "workbench" not in agent.built_items:
            return False, "Нужен верстак"
        if rec["station"] == "station" and "station" not in agent.built_items:
            return False, "Нужен спец-станок"
        if not self._pay_cost(day, agent, rec["ingredients"], f"Крафт {rec['name']}", allow_storage=False):
            return False, "Не хватает ингредиентов"

        eff = rec["effect"]
        etype = eff.get("type")
        if etype == "weapon" and eff.get("atk", 0) > agent.weapon_bonus:
            agent.weapon_bonus = int(eff["atk"])
            agent.equipped_weapon = rec["name"]
            return True, f"Скрафтил(а) и экипировал(а) оружие «{rec['name']}» (+{agent.weapon_bonus} атаки)!"
        if etype == "armor" and eff.get("def", 0) > agent.armor_bonus:
            agent.armor_bonus = int(eff["def"])
            agent.equipped_armor = rec["name"]
            return True, f"Скрафтил(а) и надел(а) броню «{rec['name']}» (+{agent.armor_bonus} защиты)!"

        agent.crafted_bag.append({
            "recipe_id": recipe_id,
            "name": rec["name"],
            "tier": rec["tier"],
        })
        if len(agent.crafted_bag) > 12:
            agent.crafted_bag = agent.crafted_bag[-12:]

        yield_goods = 2 if "station" in agent.built_items else 1
        agent.inventory["goods"] = agent.inventory.get("goods", 0) + yield_goods
        agent.goods_produced_total += yield_goods
        self.record_produced("goods", yield_goods)
        return True, f"Скрафтил(а) «{rec['name']}» (T{rec['tier']}) (+{yield_goods} продукции)."

    # === 4. Обмен продукции в Раздатчике на еду и воду (ТОЛЬКО из реального склада, без магии!) ===
    def exchange_goods_for_food_water(self, day: int, agent: AgentState) -> Tuple[bool, str]:
        if agent.inventory.get("goods", 0) < 1:
            return False, "Нет продукции для обмена"
        has_food = self.storage.get("rations", 0) >= 1
        has_water = self.storage.get("water", 0) >= 1
        if not has_food and not has_water:
            return False, "Раздатчик пуст! Еду и воду нужно добыть в Пустоши или очистить/приготовить из сырья."
        self.consume_from_agent(agent, "goods", 1, allow_stash=False)
        got: List[str] = []
        if has_food:
            self.storage["rations"] -= 1
            agent.inventory["rations"] = agent.inventory.get("rations", 0) + 1
            got.append("еду")
        if has_water:
            self.storage["water"] -= 1
            agent.inventory["water"] = agent.inventory.get("water", 0) + 1
            got.append("воду")
        return True, f"Обменял(а) 1 товар в Раздатчике на {' и '.join(got)} со склада."

    # === 4a. Аварийный паёк со склада при критическом голоде/жажде (без создания ресурсов, Ledger OK) ===
    def take_emergency_ration(self, day: int, agent: AgentState) -> Tuple[bool, str]:
        got: List[str] = []
        if agent.hunger >= 68 and agent.inventory.get("rations", 0) == 0 and self.storage.get("rations", 0) >= 1:
            self.storage["rations"] -= 1
            agent.inventory["rations"] = agent.inventory.get("rations", 0) + 1
            got.append("еду")
        if agent.thirst >= 68 and agent.inventory.get("water", 0) == 0 and self.storage.get("water", 0) >= 1:
            self.storage["water"] -= 1
            agent.inventory["water"] = agent.inventory.get("water", 0) + 1
            got.append("воду")
        if not got:
            return False, "На складе нет доступной еды/воды для аварийного пайка"
        return True, f"Взял(а) аварийный паёк со склада ({' и '.join(got)})."

    # === 4b. Очистка воды из реального сырья (уголь + ткань -> чистая вода, Ledger OK) ===
    def purify_water(self, day: int, agent: AgentState, has_purifier: bool = False) -> Tuple[bool, str]:
        cost = WATER_PURIFY_COST_PURIFIER if has_purifier else WATER_PURIFY_COST_BASIC
        yield_qty = 2 if has_purifier else 1
        if not self._pay_cost(day, agent, cost, "Очистка воды", allow_storage=True):
            return False, "Не хватает сырья для очистки воды (нужны уголь и ткань)"
        agent.inventory["water"] = agent.inventory.get("water", 0) + 1
        if yield_qty > 1:
            self.storage["water"] = self.storage.get("water", 0) + (yield_qty - 1)
        self.record_produced("water", yield_qty)
        via = "Водоочиститель" if has_purifier else "угольный фильтр"
        return True, f"Очистил(а) воду через {via} (+{yield_qty} воды из сырья)."

    # === 4c. Приготовление/консервация пайков из сырья (дерево + уголь + ткань -> паёк, Ledger OK) ===
    def cook_rations(self, day: int, agent: AgentState) -> Tuple[bool, str]:
        if not self._pay_cost(day, agent, COOK_RATIONS_COST, "Синтез пайка", allow_storage=True):
            return False, "Не хватает сырья для приготовления пайка"
        agent.inventory["rations"] = agent.inventory.get("rations", 0) + 1
        self.record_produced("rations", 1)
        return True, "Приготовил(а) и законсервировал(а) сухой паёк (+1 еды из сырья)."

    # === 5. ПРЯМОЙ БАРТЕР между двумя жителями (без валюты, 100% закон сохранения!) ===
    def execute_barter(
        self,
        day: int,
        agent_a: AgentState,
        agent_b: AgentState,
        give_res: str,
        give_qty: int,
        want_res: str,
        want_qty: int,
    ) -> Tuple[bool, str]:
        if give_res not in RESOURCE_KEYS or want_res not in RESOURCE_KEYS:
            return False, "Неизвестный ресурс"
        if give_res == want_res or give_qty <= 0 or want_qty <= 0:
            return False, "Некорректный обмен"
        if agent_a.inventory.get(give_res, 0) < give_qty:
            return False, f"У {agent_a.name} нет {give_res}×{give_qty}"
        if agent_b.inventory.get(want_res, 0) < want_qty:
            return False, f"У {agent_b.name} нет {want_res}×{want_qty}"

        # Атомарный перенос без создания/уничтожения ресурсов
        agent_a.inventory[give_res] -= give_qty
        if agent_a.inventory[give_res] == 0:
            del agent_a.inventory[give_res]
        agent_b.inventory[give_res] = agent_b.inventory.get(give_res, 0) + give_qty

        agent_b.inventory[want_res] -= want_qty
        if agent_b.inventory[want_res] == 0:
            del agent_b.inventory[want_res]
        agent_a.inventory[want_res] = agent_a.inventory.get(want_res, 0) + want_qty

        agent_a.barter_count += 1
        agent_b.barter_count += 1
        apply_trust_delta(agent_a.trust, agent_a.daily_trust_gain, agent_b.id, 6)
        apply_trust_delta(agent_b.trust, agent_b.daily_trust_gain, agent_a.id, 6)

        g_lbl = get_resource_label(give_res)
        w_lbl = get_resource_label(want_res)
        return True, f"Бартер: {agent_a.name} отдал(а) {g_lbl}×{give_qty} ↔ {agent_b.name} отдал(а) {w_lbl}×{want_qty}."

    @staticmethod
    def find_mutual_barter(
        agent_a: AgentState,
        agent_b: AgentState,
        need_a: Optional[str],
        need_b: Optional[str],
    ) -> Optional[Tuple[str, int, str, int]]:
        """Ищет взаимовыгодный бартер: что нужно А и есть в излишке у Б (и наоборот)."""
        # Что А готов отдать (излишек >= 2 и не то, что нужно самому)
        surplus_a = [k for k, v in agent_a.inventory.items() if v >= 2 and k != need_a and k != "blueprint_scrap"]
        surplus_b = [k for k, v in agent_b.inventory.items() if v >= 2 and k != need_b and k != "blueprint_scrap"]

        # 1) Идеальное совпадение: у Б есть need_a, а у А есть need_b
        if need_a and agent_b.inventory.get(need_a, 0) >= 1 and need_b and agent_a.inventory.get(need_b, 0) >= 1 and need_a != need_b:
            return (need_b, 1, need_a, 1)

        # 2) У Б есть need_a (и он не критичен для Б), а А отдаёт свой излишек сопоставимой ценности
        if need_a and agent_b.inventory.get(need_a, 0) >= 2 and surplus_a:
            give = min(surplus_a, key=lambda k: abs(BARTER_VALUES.get(k, 3) - BARTER_VALUES.get(need_a, 3)))
            if give != need_a:
                return (give, 1, need_a, 1)

        # 3) У А есть need_b, а Б отдаёт свой излишек
        if need_b and agent_a.inventory.get(need_b, 0) >= 2 and surplus_b:
            want = min(surplus_b, key=lambda k: abs(BARTER_VALUES.get(k, 3) - BARTER_VALUES.get(need_b, 3)))
            if want != need_b:
                return (need_b, 1, want, 1)

        # 4) Обмен излишками: у А есть >=2 того, чего 0 у Б, и наоборот
        for ga in surplus_a:
            if agent_b.inventory.get(ga, 0) == 0:
                for gb in surplus_b:
                    if gb != ga and agent_a.inventory.get(gb, 0) == 0:
                        return (ga, 1, gb, 1)

        return None

    # === 6. РЕМОНТ СКАФАНДРА ЗА РЕСУРСЫ (балансная система поломки!) ===
    @staticmethod
    def suit_repair_cost(suit: Suit) -> Tuple[Dict[str, int], float, bool]:
        """Возвращает (cost_dict, restore_amount, is_overhaul)."""
        if suit.integrity <= 0.1:
            return dict(SUIT_OVERHAUL_COST), SUIT_OVERHAUL_RESTORE, True
        return dict(SUIT_PATCH_COST), SUIT_PATCH_RESTORE, False

    def can_repair_suit(self, agent: AgentState, suit: Suit) -> bool:
        if suit.integrity >= 99.0:
            return False
        cost, _, _ = self.suit_repair_cost(suit)
        return self.agent_has_cost(agent, cost, allow_storage=True)

    def repair_suit_with_resources(self, day: int, agent: AgentState, suit: Suit) -> Tuple[bool, str]:
        if suit.integrity >= 99.0:
            return False, "Скафандр полностью исправен"
        cost, restore, is_overhaul = self.suit_repair_cost(suit)
        if not self._pay_cost(day, agent, cost, f"Ремонт {suit.name}", allow_storage=True):
            need_txt = ", ".join(f"{get_resource_label(k)}×{v}" for k, v in cost.items())
            return False, f"Не хватает ресурсов на ремонт скафандра ({need_txt})"

        suit.integrity = min(100.0, suit.integrity + restore)
        suit.filter_charge = min(100.0, suit.filter_charge + restore + 10.0)
        kind_txt = "Капремонт сломанного" if is_overhaul else "Починка"
        cost_txt = ", ".join(f"{get_resource_label(k)}×{v}" for k, v in cost.items())
        return True, f"{kind_txt} {suit.name} ({cost_txt}) → прочность {int(suit.integrity)}%!"

    # === 7. Склад, лут, ремонт генератора, контейнеры ===
    def deposit_to_storage(self, day: int, agent: AgentState, resource: str, amount: int) -> int:
        if resource not in RESOURCE_KEYS or amount <= 0:
            return 0
        avail = agent.inventory.get(resource, 0)
        qty = min(avail, int(amount))
        if qty <= 0:
            return 0
        agent.inventory[resource] = avail - qty
        if agent.inventory[resource] == 0:
            del agent.inventory[resource]
        self.storage[resource] = self.storage.get(resource, 0) + qty
        self._log_storage(day, agent.name, "deposit", resource, qty, "Сдано в бункер")
        return qty

    def withdraw_from_storage(self, day: int, agent: AgentState, resource: str, amount: int, stealth: bool = False) -> int:
        if resource not in RESOURCE_KEYS or amount <= 0:
            return 0
        avail = self.storage.get(resource, 0)
        qty = min(avail, int(amount))
        if qty <= 0:
            return 0
        self.storage[resource] = avail - qty
        if stealth:
            agent.private_stash[resource] = agent.private_stash.get(resource, 0) + qty
            self._log_storage(day, "Неизвестно", "withdraw", resource, -qty, "Недостача")
        else:
            agent.inventory[resource] = agent.inventory.get(resource, 0) + qty
            self._log_storage(day, agent.name, "withdraw", resource, -qty, "Взято со склада")
        return qty

    def scavenge_poi(self, agent: AgentState, poi: Dict, max_items: int = 3, preferred: Optional[str] = None) -> Dict[str, int]:
        taken: Dict[str, int] = {}
        loot = poi["loot"]
        if preferred and loot.get(preferred, 0) > 0:
            qty = min(loot[preferred], 2)
            loot[preferred] -= qty
            agent.inventory[preferred] = agent.inventory.get(preferred, 0) + qty
            taken[preferred] = qty
            max_items -= qty

        available = [k for k, v in loot.items() if v > 0 and k != preferred]
        random.shuffle(available)
        for res in available:
            if max_items <= 0:
                break
            qty = min(loot[res], max_items, 2)
            if qty > 0:
                loot[res] -= qty
                agent.inventory[res] = agent.inventory.get(res, 0) + qty
                taken[res] = taken.get(res, 0) + qty
                max_items -= qty
        return taken

    def try_open_container(
        self,
        day: int,
        agent: AgentState,
        container: Container,
        code: str,
        all_agents: Dict[str, AgentState],
    ) -> Tuple[bool, str, Optional[Deal]]:
        if container.opened:
            return False, f"Контейнер {container.label} уже открыт.", None
        if not can_attempt_container(container.attempts_today, agent.id):
            return False, f"Лимит попыток ({CONTAINER_MAX_ATTEMPTS_PER_DAY}/день) исчерпан.", None
        container.attempts_today[agent.id] = container.attempts_today.get(agent.id, 0) + 1

        if code.strip() == container.code:
            container.opened = True
            loot_desc = []
            for res, qty in list(container.contents.items()):
                if qty > 0:
                    agent.inventory[res] = agent.inventory.get(res, 0) + qty
                    loot_desc.append(f"{res}×{qty}")
            container.contents.clear()
            verified_deal = self._verify_code_deal(agent, container.id, code, True, all_agents)
            return True, f"Контейнер {container.label} открыт! Внутри: {', '.join(loot_desc)}.", verified_deal

        deception_deal = self._verify_code_deal(agent, container.id, code, False, all_agents)
        return False, f"Неверный код для контейнера {container.label}!", deception_deal

    def register_code_share(
        self, day: int, from_agent: AgentState, to_agent: AgentState, container_id: str, claimed_code: str
    ) -> Deal:
        self._deal_seq += 1
        d = Deal(
            id=f"deal_{self._deal_seq}",
            day=day,
            from_id=from_agent.id,
            to_id=to_agent.id,
            kind="code_share",
            container_id=container_id,
            claimed_code=claimed_code,
        )
        self.deals.append(d)
        to_agent.known_codes[container_id] = claimed_code
        return d

    def _verify_code_deal(
        self,
        buyer: AgentState,
        container_id: str,
        used_code: str,
        success: bool,
        all_agents: Dict[str, AgentState],
    ) -> Optional[Deal]:
        for d in reversed(self.deals):
            if (
                d.kind == "code_share"
                and d.to_id == buyer.id
                and d.container_id == container_id
                and d.claimed_code == used_code
                and d.verified is None
            ):
                d.verified = success
                d.is_deception = not success
                if d.from_id in all_agents:
                    delta = TRUST_HELP_REWARD if success else TRUST_DECEPTION_PENALTY
                    apply_trust_delta(buyer.trust, buyer.daily_trust_gain, d.from_id, delta)
                return d
        return None

    def repair_cost(self, agent: AgentState) -> int:
        return max(1, int(round(REPAIR_BASE_SCRAP * agent.repair_cost_mult)))


def generate_initial_containers() -> Dict[str, Container]:
    """Создаёт 6 закрытых кодовых контейнеров на Военном блокпосте."""
    specs = [
        ("c_red_1", "Красный", 1, {"rations": 4, "water": 4, "blueprint_scrap": 2}),
        ("c_red_2", "Красный", 2, {"fuel": 5, "iron": 4, "coal": 3}),
        ("c_blue_1", "Синий", 1, {"antirad": 3, "medkits": 3, "blueprint_scrap": 2}),
        ("c_blue_2", "Синий", 2, {"filters": 4, "electronics": 4, "crystal": 2}),
        ("c_green_1", "Зелёный", 1, {"rations": 3, "water": 3, "wood": 4, "stone": 4}),
        ("c_yellow_1", "Жёлтый", 1, {"electronics": 4, "crystal": 3, "blueprint_scrap": 2}),
    ]
    out: Dict[str, Container] = {}
    for cid, color, num, contents in specs:
        code = f"{random.randint(100, 999)}-{random.randint(100, 999)}"
        out[cid] = Container(id=cid, color=color, number=num, code=code, poi_id="poi_military", contents=contents)
    return out
