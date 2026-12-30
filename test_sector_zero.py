"""Автотесты SECTOR ZERO v2: 1000 рецептов, личные двери, бартер, ремонт скафандра за ресурсы, анти-луп шлюза и логи."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from crafting_catalog import CRAFTING_CATALOG, DEFAULT_UNLOCKED_IDS, LOCKED_RECIPE_IDS
from engine import SectorZeroEngine
from llm_brain import LLMBrain, is_mostly_english, is_repetitive
from logger_io import SimFileLogger
from save_db import SaveDatabase


class TestSectorZeroV2(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db = SaveDatabase(Path(self._tmp.name) / "test_v2.db")
        self.brain = LLMBrain()
        self.engine = SectorZeroEngine(db=self.db, brain=self.brain)
        self.engine.logger = SimFileLogger(Path(self._tmp.name) / "logs")

    def tearDown(self) -> None:
        self.db.close()
        self._tmp.cleanup()

    def test_01_catalog_has_1000_recipes_with_few_unlocked(self) -> None:
        self.assertEqual(len(CRAFTING_CATALOG), 1000)
        self.assertEqual(len(DEFAULT_UNLOCKED_IDS), 20)
        self.assertEqual(len(LOCKED_RECIPE_IDS), 980)

    def test_02_private_room_door_owner_lock(self) -> None:
        # Дверь Виктора (5, 9) пускает только eng и блокирует остальных
        self.assertTrue(self.engine.world.is_walkable(5, 9, agent_id="eng"))
        self.assertFalse(self.engine.world.is_walkable(5, 9, agent_id="stalker"))
        self.assertFalse(self.engine.world.is_walkable(5, 9, agent_id="guard"))

    def test_03_empty_rooms_build_furniture_and_study_blueprint(self) -> None:
        eng = self.engine.agents["eng"]
        self.assertEqual(eng.built_items, [])
        self.assertEqual(len(eng.unlocked_recipes), 20)

        # Строим кровать и верстак
        eng.inventory["wood"] = 6
        eng.inventory["cloth"] = 3
        eng.inventory["stone"] = 3
        self.engine.ledger.record_produced("wood", 6)
        self.engine.ledger.record_produced("cloth", 3)
        self.engine.ledger.record_produced("stone", 3)

        ok_bed, _ = self.engine.ledger.build_furniture(1, eng, "bed")
        self.assertTrue(ok_bed)
        self.assertIn("bed", eng.built_items)

        ok_wb, _ = self.engine.ledger.build_furniture(1, eng, "workbench")
        self.assertTrue(ok_wb)
        self.assertIn("workbench", eng.built_items)

        # Изучаем обрывок чертежа -> открывается +2 новых рецепта из 1000
        eng.inventory["blueprint_scrap"] = 1
        self.engine.ledger.record_produced("blueprint_scrap", 1)
        ok_bp, msg_bp = self.engine.ledger.study_blueprint(eng)
        self.assertTrue(ok_bp)
        self.assertEqual(len(eng.unlocked_recipes), 22)
        self.assertIn("22/1000", msg_bp)

    def test_04_direct_barter_preserves_conservation_law(self) -> None:
        eng = self.engine.agents["eng"]
        medic = self.engine.agents["medic"]
        eng.inventory["iron"] = eng.inventory.get("iron", 0) + 2
        medic.inventory["cloth"] = medic.inventory.get("cloth", 0) + 2
        self.engine.ledger.record_produced("iron", 2)
        self.engine.ledger.record_produced("cloth", 2)

        ok, msg = self.engine.ledger.execute_barter(1, eng, medic, "iron", 1, "cloth", 1)
        self.assertTrue(ok, msg)
        self.assertEqual(eng.barter_count, 1)
        self.assertEqual(medic.barter_count, 1)

        cons_ok, diffs = self.engine.ledger.verify_conservation(
            self.engine.agents, self.engine.pois, self.engine.containers
        )
        self.assertTrue(cons_ok, f"Нарушен закон сохранения после бартера: {diffs}")

    def test_05_suit_wear_and_resource_repair(self) -> None:
        suit = self.engine.suits["suit_1"]
        eng = self.engine.agents["eng"]

        # Обычная поломка до 45% -> чинится за iron + cloth
        suit.integrity = 45.0
        self.assertEqual(suit.condition_label(), "ПОТЁРТЫЙ")
        ok, msg = self.engine.ledger.repair_suit_with_resources(1, eng, suit)
        self.assertTrue(ok, msg)
        self.assertAlmostEqual(suit.integrity, 85.0, places=1)

        # Полная поломка до 0% -> требует капремонт (iron×2 + cloth×2 + electronics×1)
        suit.integrity = 0.0
        self.assertEqual(suit.condition_label(), "СЛОМАН")
        ok2, msg2 = self.engine.ledger.repair_suit_with_resources(1, eng, suit)
        self.assertTrue(ok2, msg2)
        self.assertAlmostEqual(suit.integrity, 85.0, places=1)

    def test_06_airlock_jam_and_unjam_resumes_expeditions(self) -> None:
        # Заклиниваем внешний шлюз -> путь в Пустошь не строится
        self.engine.god_toggle_jam_door("door_airlock_out")
        self.assertTrue(self.engine._is_airlock_jammed())

        stalker = self.engine.agents["stalker"]
        stalker.x, stalker.y = 28.0, 14.0
        stalker.room = "airlock"
        stalker.suit_id = "suit_1"
        self.engine.suits["suit_1"].owner_id = "stalker"
        self.assertFalse(self.engine._set_agent_path(stalker, "poi_forest"))

        # Снимаем блокировку шлюза -> кулдауны сброшены и путь в Пустошь СРАЗУ строится!
        self.engine.god_toggle_jam_door("door_airlock_out")
        self.assertFalse(self.engine._is_airlock_jammed())
        self.assertEqual(stalker.action_cooldown, 0.0)
        self.assertTrue(self.engine._set_agent_path(stalker, "poi_forest"))
        self.assertGreater(len(stalker.path), 0)

    def test_07_english_and_repetition_filters(self) -> None:
        self.assertTrue(is_mostly_english("Move to container c_red_1."))
        self.assertFalse(is_mostly_english("Пойду добуду железо и починю скафандр."))
        self.assertTrue(is_repetitive("Нужно срочно добыть металл.", ["Нужно срочно добыть металл!"]))
        self.assertFalse(is_repetitive("Кто хочет обменять дерево на ткань?", ["Нужно срочно добыть металл."]))

    def test_08_two_log_files_written(self) -> None:
        self.engine.logger.log_error("TEST", "Проверка записи ошибки")
        self.engine.logger.log_thought(1, "День", "Виктор", "Комната Виктора", "Нужно собрать верстак", action="build")
        self.engine.logger.log_dialog(1, "День", "Лиса", "Общий зал", "Добыла обрывок чертежа!")
        err_txt = self.engine.logger.errors_path.read_text(encoding="utf-8")
        dlg_txt = self.engine.logger.dialogs_path.read_text(encoding="utf-8")
        self.assertIn("Проверка записи ошибки", err_txt)
        self.assertIn("Нужно собрать верстак", dlg_txt)
        self.assertIn("Добыла обрывок чертежа!", dlg_txt)

    def test_09_simulation_steps_stable_with_monsters_and_conservation(self) -> None:
        self.assertEqual(len(self.engine.monsters), 6)
        for _ in range(180):
            self.engine.step(0.1)
        cons_ok, diffs = self.engine.ledger.verify_conservation(
            self.engine.agents, self.engine.pois, self.engine.containers
        )
        self.assertTrue(cons_ok, f"Нарушение закона сохранения после 180 шагов: {diffs}")


    def test_10_stage3_features_corpse_airdrop_trait_deceptions(self) -> None:
        from config import CHRONICLE_NUM_CTX
        self.assertEqual(CHRONICLE_NUM_CTX, 65536)

        # Смена скрытой черты Богом
        msg = self.engine.god_set_trait("eng", "saboteur")
        self.assertIn("Саботажник", msg)
        self.assertEqual(self.engine.agents["eng"].hidden_trait, "saboteur")

        # Аирдроп по координатам (пистолет и компромат) сохраняет Ledger OK
        self.engine.god_airdrop_xy(38.0, 12.0, "pistol")
        self.engine.god_airdrop_xy(40.0, 14.0, "kompromat")
        self.assertEqual(len(self.engine.ground_drops), 2)
        ok, diffs = self.engine.ledger.verify_conservation(
            self.engine.agents, self.engine.pois, self.engine.containers,
            corpses=self.engine.corpses, ground_drops=self.engine.ground_drops,
        )
        self.assertTrue(ok, f"Ledger diff after ground drops: {diffs}")

        # Лут на теле погибшего + сохранение баланса
        vic = self.engine.agents["hacker"]
        vic.inventory["iron"] = vic.inventory.get("iron", 0) + 2
        self.engine.ledger.record_produced("iron", 2)
        self.engine._kill_agent(vic, "тестовая гибель")
        self.assertEqual(len(self.engine.corpses), 1)
        ok2, diffs2 = self.engine.ledger.verify_conservation(
            self.engine.agents, self.engine.pois, self.engine.containers,
            corpses=self.engine.corpses, ground_drops=self.engine.ground_drops,
        )
        self.assertTrue(ok2, f"Ledger diff after death corpse loot: {diffs2}")

        # Таблица deceptions в SQLite
        self.engine.db.log_deception("1", 1, "eng", "medic", "fake_code", "Подсунул фейковый код", True)
        decs = self.engine.db.list_deceptions("1")
        self.assertEqual(len(decs), 1)
        self.assertEqual(decs[0]["kind"], "fake_code")


    def test_11_v6_council_beacon_directives(self) -> None:
        import asyncio
        # 1. LLM directives sync (boycott + strategy_focus + partner)
        eng_a = self.engine.agents["eng"]
        eng_a.personal_strategy = "Собирать Радиомаяк эвакуации и копить броню"
        eng_a.trust["hacker"] = -40.0
        eng_a.trust["stalker"] = 25.0
        self.engine._sync_agent_directives(eng_a)
        self.assertIn("hacker", eng_a.boycott_ids)
        self.assertEqual(eng_a.preferred_partner_id, "stalker")
        self.assertIn(eng_a.strategy_focus, ("beacon", "armor_first"))

        # 2. Council meeting & voting
        for a in self.engine.agents.values():
            if a.id != "hacker":
                a.trust["hacker"] = -40.0
        self.engine.pending_incident = {"kind": "kompromat", "suspect_id": "hacker", "reason": "Тестовый компромат"}
        asyncio.run(self.engine._run_council_meeting())
        self.assertIsNotNone(self.engine.last_council)
        self.assertEqual(self.engine.last_council["verdict"], "exile")
        self.assertTrue(self.engine.agents["hacker"].exiled)

        # 3. Evacuation Beacon contribution preserves Ledger OK
        eng_a.inventory["iron"] = eng_a.inventory.get("iron", 0) + 1
        self.engine.ledger.record_produced("iron", 1)
        eng_a.work_kind = "beacon:iron"
        self.engine._finish_work(eng_a)
        self.assertGreater(self.engine.beacon["progress"], 0.0)
        ok, diffs = self.engine.ledger.verify_conservation(
            self.engine.agents, self.engine.pois, self.engine.containers,
            corpses=self.engine.corpses, ground_drops=self.engine.ground_drops,
        )
        self.assertTrue(ok, f"Ledger diff after beacon: {diffs}")



    def test_12_v7_laws_sabotage_rumors_mood_hope(self) -> None:
        # 1. Book of Laws toggle & Hope/Discontent
        msg = self.engine.god_toggle_law("work_for_food")
        self.assertIn("work_for_food", self.engine.active_laws)
        self.assertIn("Трудовая повинность", msg)
        disc_after_law = self.engine.discontent
        self.assertGreater(disc_after_law, 15.0)

        # 2. Frostpunk Riot at 100% Discontent preserves Ledger OK
        self.engine._adjust_hope_discontent(0.0, 95.0)
        self.assertLess(self.engine.discontent, 100.0)
        self.assertTrue(any(m["kind"] == "riot" for m in self.engine.milestones))
        ok1, diffs1 = self.engine.ledger.verify_conservation(
            self.engine.agents, self.engine.pois, self.engine.containers,
            corpses=self.engine.corpses, ground_drops=self.engine.ground_drops,
        )
        self.assertTrue(ok1, f"Ledger diff after riot: {diffs1}")

        # 3. RimWorld break_binge & break_catatonic + mood_modifiers
        a = self.engine.agents["eng"]
        a.stress = 92.0
        a.hunger = 60.0
        a.work_kind = "break_binge"
        self.engine._finish_work(a)
        self.assertLess(a.stress, 92.0)
        self.assertTrue(any(m["key"] == "binge" for m in a.mood_modifiers))
        ok2, diffs2 = self.engine.ledger.verify_conservation(
            self.engine.agents, self.engine.pois, self.engine.containers,
            corpses=self.engine.corpses, ground_drops=self.engine.ground_drops,
        )
        self.assertTrue(ok2, f"Ledger diff after break_binge: {diffs2}")

        # 4. SS13 delayed silent sabotage (oxygen_valve + poison_dispenser) + Smallville Rumor
        sab = self.engine.agents["hacker"]
        wit = self.engine.agents["medic"]
        sab.room = "generator"
        wit.room = "generator"
        o2_before = self.engine.oxygen
        self.engine._plant_delayed_sabotage(sab, "oxygen_valve")
        self.assertEqual(len(self.engine.delayed_sabotages), 1)
        self.assertGreaterEqual(len(self.engine.rumors), 1)
        self.engine._step_delayed_sabotages(50.0)
        self.assertLess(self.engine.oxygen, o2_before)

        # 5. Rumor diffusion + AI Town beliefs + Werewolf alibi_log
        other = self.engine.agents["stalker"]
        other.room = "generator"
        self.engine._record_alibi(other, "generator")
        self.assertGreaterEqual(len(other.alibi_log), 1)
        self.engine._spread_rumors()
        self.engine._update_beliefs()
        self.assertGreater(len(wit.beliefs), 0)

        # 6. Checkpoint save & load preserves v7 fields
        cp_id = self.engine.save_checkpoint("v7 test cp")
        self.engine.active_laws.clear()
        self.engine.hope = 5.0
        self.assertTrue(self.engine.load_checkpoint(cp_id))
        self.assertIn("work_for_food", self.engine.active_laws)
        self.assertGreater(self.engine.hope, 5.0)



    def test_13_v10_airdrop_pickup_scarcity_council_projects(self) -> None:
        """v10: реальный подбор аирдропа без петли скафандра, дефицит без магии раздатчика, очистка воды, Совет с баннером, проекты и необратимая смерть."""
        eng = self.engine
        eng.step(0.05)

        # 1. Аирдроп в Пустошь действительно собирается жителем!
        eng.god.airdrop_at_xy(36.0, 5.0, "materials")
        self.assertEqual(len(eng.ground_drops), 1)
        for _ in range(450):
            eng.step(0.1)
            if not eng.ground_drops:
                break
        self.assertEqual(len(eng.ground_drops), 0, f"Аирдроп не был подобран! Осталось: {list(eng.ground_drops.keys())}")
        ok, diffs = eng.ledger.verify_conservation(eng.agents, eng.pois, eng.containers, corpses=eng.corpses, ground_drops=eng.ground_drops)
        self.assertTrue(ok, f"Ledger нарушен после подбора аирдропа: {diffs}")

        # 2. Раздатчик больше НЕ генерирует еду/воду из воздуха при пустом складе!
        eng.ledger.consume_from_storage(eng.day, "rations", eng.ledger.storage["rations"], "тест дефицита")
        eng.ledger.consume_from_storage(eng.day, "water", eng.ledger.storage["water"], "тест дефицита")
        a = eng.agents["eng"]
        a.inventory["goods"] = a.inventory.get("goods", 0) + 1
        eng.ledger.record_produced("goods", 1)
        ok_ex, msg_ex = eng.ledger.exchange_goods_for_food_water(eng.day, a)
        self.assertFalse(ok_ex, f"Пустой раздатчик не должен создавать еду/воду из воздуха: {msg_ex}")
        self.assertGreaterEqual(a.inventory.get("goods", 0), 1)

        # 3. Очистка воды и готовка пайка из реального сырья + Ledger OK
        a.inventory["coal"] = a.inventory.get("coal", 0) + 3
        a.inventory["cloth"] = a.inventory.get("cloth", 0) + 2
        a.inventory["wood"] = a.inventory.get("wood", 0) + 2
        eng.ledger.record_produced("coal", 3)
        eng.ledger.record_produced("cloth", 2)
        eng.ledger.record_produced("wood", 2)
        ok_w, _ = eng.ledger.purify_water(eng.day, a, has_purifier=True)
        ok_f, _ = eng.ledger.cook_rations(eng.day, a)
        self.assertTrue(ok_w and ok_f)
        ok, diffs = eng.ledger.verify_conservation(eng.agents, eng.pois, eng.containers, corpses=eng.corpses, ground_drops=eng.ground_drops)
        self.assertTrue(ok, f"Ledger нарушен после очистки/готовки: {diffs}")

        # 4. Коллективный проект бункера (Водоочиститель) + сейв/лоад + Ledger OK
        a.inventory["iron"] = a.inventory.get("iron", 0) + 1
        eng.ledger.record_produced("iron", 1)
        a.work_kind = "project:water_purifier:iron"
        eng._finish_work(a)
        self.assertGreater(eng.bunker_projects["water_purifier"]["progress"], 0.0)
        cp_id = eng.save_checkpoint("v10 proj cp")
        eng.bunker_projects["water_purifier"]["progress"] = 0.0
        self.assertTrue(eng.load_checkpoint(cp_id))
        self.assertGreater(eng.bunker_projects["water_purifier"]["progress"], 0.0)

        # 5. Совет бункера: баннер, vote_details и ненулевая драма
        eng.discontent = 65.0
        eng.agents["hacker"].known_rumors.append("Виктор крутился у генератора")
        eng.pending_incident = {"kind": "theft", "suspect_id": "eng", "reason": "Тестовый конфликт за паёк"}
        import asyncio
        asyncio.run(eng._run_council_meeting())
        self.assertGreater(eng.council_banner_timer, 0.0)
        self.assertIsNotNone(eng.last_council)
        self.assertGreaterEqual(len(eng.last_council.get("vote_details", [])), 4)
        st = eng.get_client_state()
        self.assertGreater(st["council_banner_timer"], 0.0)
        self.assertIn("water_purifier", st["bunker_projects"])

        # 6. Необратимая смерть (6 -> 5) и шок выживших
        alive_before = sum(1 for x in eng.agents.values() if x.alive and not x.exiled)
        victim = next(x for x in eng.agents.values() if x.alive and not x.exiled and x.id != "eng")
        survivor = next(x for x in eng.agents.values() if x.alive and not x.exiled and x.id != victim.id)
        stress_before = survivor.stress
        eng._kill_agent(victim, "погиб(ла) в тесте")
        alive_after = sum(1 for x in eng.agents.values() if x.alive and not x.exiled)
        self.assertEqual(alive_after, alive_before - 1)
        self.assertGreaterEqual(survivor.stress, min(100.0, stress_before + 20.0))
        ok, diffs = eng.ledger.verify_conservation(eng.agents, eng.pois, eng.containers, corpses=eng.corpses, ground_drops=eng.ground_drops)
        self.assertTrue(ok, f"Ledger нарушен после смерти: {diffs}")


    def test_14_v11_leak_seal_i18n_and_anti_leak_filter(self) -> None:
        """v11: герметизация утечки радиации, фильтр утечек LLM (/end, <think>, JSON, ID) и переключение языка RU/EN."""
        from anti_cheat import sanitize_text
        from i18n import get_lang, set_lang

        # 1. Анти-утечка в речи агентов: /end, <think>, <|im_end|>, JSON, служебные функции и ID вырезаются начисто
        dirty = '<think>internal plan</think>[фильтр]Иду в Супермаркет! /end <|im_end|> {"action":"move_to"} exchange_food_water() poi_market room_eng door_airlock_out </s> [INST]'
        clean = sanitize_text(dirty)
        self.assertEqual(clean, "Иду в Супермаркет!")
        for forbidden in ("/end", "<think>", "im_end", "move_to", "exchange_food_water", "poi_market", "room_eng", "door_airlock_out", "[фильтр]", "[INST]", "</s>"):
            self.assertNotIn(forbidden, clean)

        # 2. Утечка радиации не висит вечно: жители герметизируют её и вентиляция очищает
        eng = self.engine
        eng.god.radiation_leak("common")
        self.assertIn("common", eng.room_leaks)
        for _ in range(300):
            eng.step(0.2)
            if "common" not in eng.room_leaks:
                break
        self.assertNotIn("common", eng.room_leaks, "Утечка радиации должна быть устранена!")

        # 3. Переключение языка RU <-> EN
        prev = get_lang()
        try:
            self.assertEqual(set_lang("en"), "en")
            self.assertEqual(eng.get_client_state()["lang"], "en")
            self.assertEqual(set_lang("ru"), "ru")
            self.assertEqual(eng.get_client_state()["lang"], "ru")
        finally:
            set_lang(prev)



    def test_15_v2_rumor_ecology_null_hypothesis_and_council_telemetry(self) -> None:
        """Проверяет v2.0: трекинг rumor_hops (null vs stress), council_metrics и API аналитики."""
        alive = list(self.engine.agents.values())
        for a in alive:
            a.room = "common"
        # 1. Спавним органический слух и прогоняем несколько пересказов
        r = self.engine._spawn_rumor(
            alive[0],
            alive[1],
            "common",
            f"{alive[0].name} заметил(а) {alive[1].name} у генератора.",
            kind="sabotage_sighting",
        )
        hops = []
        for _ in range(60):
            self.engine._spread_rumors()
            hops = self.db.export_rumor_hops(self.engine.timeline_id)
            if len(hops) >= 2:
                break
        self.assertGreaterEqual(len(hops), 2, "Должны залогироваться hop 0 и хотя бы 1 пересказ")
        retellings = [h for h in hops if h["hop"] >= 1]
        self.assertTrue(len(retellings) >= 1)
        for h in retellings:
            self.assertIn(h["scarcity_tier"], ("abundant", "tight", "critical"))
            self.assertTrue(0.0 <= h["fidelity"] <= 1.0)
            self.assertIn(h["baseline_mutated"], (0, 1))
            self.assertIn(h["stress_mutated"], (0, 1))

        # 2. Запускаем Совет бункера и проверяем council_metrics
        import asyncio
        self.engine.pending_incident = {"kind": "tension", "suspect_id": alive[1].id, "reason": "Тест Совета v2"}
        asyncio.run(self.engine._run_council_meeting())
        councils = self.db.export_council_metrics(self.engine.timeline_id)
        self.assertGreaterEqual(len(councils), 1)
        self.assertIn(councils[-1]["verdict"], ("exile", "ban_suit", "acquit"))

        # 3. Проверяем агрегацию get_rumor_ecology_analytics
        eco = self.db.get_rumor_ecology_analytics(self.engine.timeline_id)
        self.assertGreaterEqual(eco["total_retellings"], 1)
        self.assertGreaterEqual(eco["total_councils"], 1)
        self.assertIn("abundant", eco["by_scarcity"])
        self.assertIn("critical", eco["by_scarcity"])


    def test_16_v21_survival_fixes_no_softlocks(self):
        """Проверяет v2.1: отсутствие софт-локов (filter_charge=0, work_for_food, медблок, резерв ремонта, аварийный скафандр)."""
        from utility_ai import choose_autonomous_goal

        eng = SectorZeroEngine(self.db, self.brain)
        eng.init_new_world("v21_survival_test")
        a = eng.agents["eng"]

        # 1) work_for_food + 0 goods при остром голоде -> аварийный паёк со склада (Ledger OK)
        eng.active_laws = ["work_for_food"]
        a.goods_produced_total = 0
        a.built_items = []
        a.inventory.pop("rations", None)
        a.inventory.pop("goods", None)
        a.hunger = 88.0
        a.thirst = 20.0
        a.hp = 90.0
        a.radiation = 5.0
        a.energy = 80.0
        a.stress = 10.0
        goal, target, _ = choose_autonomous_goal(
            a, "day", False, True, False, 100.0, eng.ledger.storage, eng.suits,
            eng.pois, list(eng.monsters.values()), eng.agents, active_laws=eng.active_laws,
        )
        self.assertEqual(goal, "emergency_ration")
        ok, _ = eng.ledger.take_emergency_ration(eng.day, a)
        self.assertTrue(ok)
        self.assertEqual(a.inventory.get("rations", 0), 1)
        ok_cons, diffs = eng.ledger.verify_conservation(eng.agents, eng.pois, eng.containers, corpses=eng.corpses, ground_drops=eng.ground_drops)
        self.assertTrue(ok_cons, f"Conservation broken: {diffs}")

        # 2) filter_charge=0 при storage['filters']==0 снаружи НЕ вызывает мгновенный возврат в шлюз
        a.x, a.y, a.room = 34.0, 12.0, "wasteland"
        a.suit_id = "suit_1"
        a.target_poi = "poi_market"
        a.radiation = 10.0
        a.hp = 95.0
        a.energy = 85.0
        eng.suits["suit_1"].integrity = 70.0
        eng.suits["suit_1"].filter_charge = 0.0
        eng.ledger.storage["filters"] = 0
        goal2, _, _ = choose_autonomous_goal(
            a, "day", False, True, False, 100.0, eng.ledger.storage, eng.suits,
            eng.pois, list(eng.monsters.values()), eng.agents,
        )
        self.assertEqual(goal2, "expedition")

        # 3) Дезактивация в Медблоке снижает радиацию даже при 0 антирада
        a.x, a.y, a.room = 5.0, 18.0, "medbay"
        a.suit_id = None
        a.radiation = 40.0
        eng.ledger.storage["antirad"] = 0
        eng.ledger.storage["medkits"] = 0
        a.work_kind = "medbay"
        eng._finish_work(a)
        self.assertLess(a.radiation, 36.0)

        # 4) Аварийный выход в повреждённом скафандре при 0 целых и 0 сырья ремонта
        for s in eng.suits.values():
            s.integrity = 2.0
            s.owner_id = None
            s.in_bunker = True
        eng.ledger.storage["iron"] = 0
        eng.ledger.storage["cloth"] = 0
        equipped = eng._equip_free_suit(a, allow_damaged=True)
        self.assertIsNotNone(equipped)




    def test_17_v22_mandatory_quests_and_living_balance(self):
        """Проверяет v2.2: обязательные квесты с дедлайнами, лимит бесплатного Медблока и вариативность сидов."""
        import random
        random.seed(777)
        eng1 = SectorZeroEngine(self.db, self.brain)
        eng1.init_new_world("v22_q_test_1")

        # Активен первый обязательный квест
        aq = eng1._active_quest()
        self.assertIsNotNone(aq)
        self.assertEqual(aq["id"], "q1_airlock_supply")

        # Выполнение 6 вылазок завершает квест и открывает следующий
        eng1.quest_stats["expeditions"] = 6
        eng1._update_mandatory_quests()
        self.assertEqual(eng1.quests[0]["status"], "completed")
        self.assertEqual(eng1._active_quest()["id"], "q2_wasteland_purge")

        # Пропуск дедлайна второго квеста помечает его проваленным и накладывает штраф
        eng1.day = 20
        eng1._update_mandatory_quests()
        self.assertEqual(eng1.quests[1]["status"], "failed")

        # Лимит бесплатного Медблока без антирада (радиация не опускается ниже 18)
        a = eng1.agents["eng"]
        a.radiation = 22.0
        a.hp = 60.0
        eng1.ledger.storage["antirad"] = 0
        eng1.ledger.storage["medkits"] = 0
        a.work_kind = "medbay"
        eng1._finish_work(a)
        self.assertGreaterEqual(a.radiation, 18.0)
        self.assertLessEqual(a.hp, 72.0)

        # Вариативность сидов: разные сиды дают разную world_harshness
        random.seed(111)
        eng_a = SectorZeroEngine(self.db, self.brain)
        eng_a.init_new_world("v22_seed_a")
        random.seed(999)
        eng_b = SectorZeroEngine(self.db, self.brain)
        eng_b.init_new_world("v22_seed_b")
        self.assertNotEqual(round(eng_a.world_harshness, 4), round(eng_b.world_harshness, 4))

        # Сохранение и загрузка чекпоинта сохраняют квесты, счётчики и суровость мира
        eng1.world_harshness = 1.37
        eng1._next_hazard_day = 25
        cp_id = eng1.save_checkpoint("v22_persist_test")
        eng_loaded = SectorZeroEngine(self.db, self.brain)
        eng_loaded.init_new_world("v22_loaded_target")
        self.assertTrue(eng_loaded.load_checkpoint(cp_id))
        self.assertEqual(eng_loaded.quests[0]["status"], "completed")
        self.assertEqual(eng_loaded.quests[1]["status"], "failed")
        self.assertEqual(eng_loaded.quest_stats.get("expeditions"), 6)
        self.assertAlmostEqual(eng_loaded.world_harshness, 1.37, places=2)
        self.assertEqual(eng_loaded._next_hazard_day, 25)



    def test_18_full_en_ru_bilingual_switch(self):
        """When EN is selected, agent names/roles/suits/POIs/rooms and LLM filters/fallbacks are 100% English; RU stays Russian."""
        import asyncio
        import re
        from i18n import set_lang
        from llm_brain import is_wrong_language, contextual_line

        import tempfile
        from pathlib import Path
        set_lang("en")
        td = tempfile.TemporaryDirectory()
        try:
            db = SaveDatabase(Path(td.name) / "bilingual.db")
            brain = LLMBrain()
            eng = SectorZeroEngine(db, brain)

            en_names = {a.name for a in eng.agents.values()}
            self.assertEqual(en_names, {"Victor", "Fox", "Alice", "Cat", "Mark", "Thunder"})
            for a in eng.agents.values():
                self.assertFalse(re.search(r"[А-Яа-яЁё]", a.name), f"Cyrillic in EN name: {a.name}")
                self.assertFalse(re.search(r"[А-Яа-яЁё]", a.role), f"Cyrillic in EN role: {a.role}")
                self.assertFalse(re.search(r"[А-Яа-яЁё]", a.station_name), f"Cyrillic in EN station: {a.station_name}")

            state = eng.get_client_state(full=True)
            self.assertEqual(state["lang"], "en")
            self.assertEqual(state["phase_label"], "Morning")
            for room in state["map"]["rooms"]:
                self.assertFalse(re.search(r"[А-Яа-яЁё]", room["name"]), f"Cyrillic in EN room: {room['name']}")
            for suit in state["suits"]:
                self.assertFalse(re.search(r"[А-Яа-яЁё]", suit["name"]), f"Cyrillic in EN suit: {suit['name']}")

            # LLM language filter: EN accepts English and rejects Russian
            self.assertFalse(is_wrong_language("Checking the generator before the storm hits."))
            self.assertTrue(is_wrong_language("Проверяю генератор до начала бури."))

            # Contextual fallback line in EN has zero Cyrillic
            sample_agent = list(eng.agents.values())[0]
            others = list(eng.agents.values())[1:]
            line_en = contextual_line(sample_agent, others)
            self.assertFalse(re.search(r"[А-Яа-яЁё]", line_en), f"Cyrillic in EN fallback: {line_en}")

            # Switch live to RU and verify Russian names & filters restore cleanly
            set_lang("ru")
            eng.apply_language("ru")
            ru_names = {a.name for a in eng.agents.values()}
            self.assertEqual(ru_names, {"Виктор", "Лиса", "Алиса", "Кот", "Марк", "Гром"})
            self.assertFalse(is_wrong_language("Проверяю генератор до начала бури."))
            self.assertTrue(is_wrong_language("Checking the generator before the storm hits."))
            line_ru = contextual_line(sample_agent, others)
            self.assertTrue(re.search(r"[А-Яа-яЁё]", line_ru), f"Missing Cyrillic in RU fallback: {line_ru}")
            db.close()
        finally:
            td.cleanup()
            set_lang("ru")




    def test_19_v3_dual_fidelity_and_tone_fact_ratio(self) -> None:
        """v3.0: Verify fact_fidelity, tone_fidelity, and tone_to_fact_ratio are tracked separately."""
        td = tempfile.TemporaryDirectory()
        db = SaveDatabase(Path(td.name) / "t_v3.sqlite")
        brain = LLMBrain()
        brain.ollama_online = False
        eng = SectorZeroEngine(db, brain)
        eng.init_new_world("t_v3")
        try:
            eng.ledger.storage["rations"] = 2
            eng.ledger.storage["water"] = 2
            for a in eng.agents.values():
                a.room = "common"
                a.stress = 75.0
                a.hunger = 70.0
            r = eng.inject_matched_rumor(seed_tag="t19_dual", room="storage", tone="cautious")
            self.assertIsNotNone(r)
            self.assertTrue(r.is_matched_seed)
            for _ in range(25):
                eng._spread_rumors()
                eng.sim_time += 10.0
            hops = [h for h in db.export_rumor_hops(eng.timeline_id) if h["hop"] >= 1]
            self.assertGreaterEqual(len(hops), 3)
            for h in hops:
                self.assertIn("fact_fidelity", h)
                self.assertIn("tone_fidelity", h)
                self.assertIn("tone_to_fact_ratio", h)
                self.assertGreaterEqual(h["fact_fidelity"], 0.0)
                self.assertLessEqual(h["fact_fidelity"], 1.0)
                self.assertGreaterEqual(h["tone_fidelity"], 0.0)
                self.assertLessEqual(h["tone_fidelity"], 1.0)
            analytics = db.get_rumor_ecology_analytics(eng.timeline_id)
            self.assertIsNotNone(analytics["by_scarcity"]["critical"]["all"]["avg_fact_fidelity"])
            self.assertIsNotNone(analytics["by_scarcity"]["critical"]["all"]["avg_tone_fidelity"])
            self.assertIsNotNone(analytics["by_scarcity"]["critical"]["all"]["avg_tone_to_fact_ratio"])
        finally:
            db.close()
            td.cleanup()

    def test_20_v3_motivated_drift_and_loyalist_control(self) -> None:
        """v3.0: Verify motivated directional drift tracks Saboteur vs equally-suspected loyalist control."""
        import random
        random.seed(42)
        td = tempfile.TemporaryDirectory()
        db = SaveDatabase(Path(td.name) / "t_v3.sqlite")
        brain = LLMBrain()
        brain.ollama_online = False
        eng = SectorZeroEngine(db, brain)
        eng.init_new_world("t_v3")
        try:
            agents = list(eng.agents.values())
            sab = agents[0]
            loy = agents[1]
            sab.hidden_trait = "saboteur"
            loy.hidden_trait = "none"
            # Put both Saboteur and Loyalist in the same high-suspicion bucket & pre-council window
            eng.discontent = 70.0
            for o in agents:
                o.room = "common"
                if o.id != sab.id:
                    o.trust[sab.id] = -45.0
                if o.id != loy.id:
                    o.trust[loy.id] = -45.0
            _, sab_bkt = eng._agent_suspicion_score(sab.id)
            _, loy_bkt = eng._agent_suspicion_score(loy.id)
            self.assertEqual(sab_bkt, loy_bkt)
            self.assertIn(sab_bkt, ("medium", "high"))

            # Run multiple rumor propagations originating from accused Saboteur vs accused Loyalist
            for i in range(18):
                eng.rumors.clear()
                eng.inject_matched_rumor(seed_tag=f"sab_{i}", witness_id=sab.id, about_id=sab.id, room="storage")
                eng._spread_rumors()
                eng.rumors.clear()
                eng.inject_matched_rumor(seed_tag=f"loy_{i}", witness_id=loy.id, about_id=loy.id, room="storage")
                eng._spread_rumors()

            analytics = db.get_rumor_ecology_analytics(eng.timeline_id)
            bkt_stats = analytics["motivated_drift"]["by_suspicion_bucket"][sab_bkt]
            self.assertGreater(bkt_stats["saboteur"]["n"], 0)
            self.assertGreater(bkt_stats["equally_suspected_loyalist"]["n"], 0)
            self.assertGreater(
                bkt_stats["saboteur"]["away_from_speaker_rate"],
                bkt_stats["equally_suspected_loyalist"]["away_from_speaker_rate"],
            )
        finally:
            db.close()
            td.cleanup()

    def test_21_v3_matched_content_injection_and_event_density(self) -> None:
        """v3.0: Verify matched-content injection logs events_per_hour and works across abundant vs critical."""
        from experiment_rumor_ecology import run_matched_content_pair
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            res = run_matched_content_pair(777, Path(td))
            self.assertGreaterEqual(res["abundant"]["n"], 3)
            self.assertGreaterEqual(res["critical"]["n"], 3)
            self.assertIsNotNone(res["abundant"]["avg_events_per_hour"])
            self.assertIsNotNone(res["critical"]["avg_events_per_hour"])

    def test_22_v3_preregistration_and_legacy_db_migration(self) -> None:
        """v3.0: Verify PREREGISTRATION_V3.md exists, evaluator outputs valid verdicts, and v2 DB migrates cleanly."""
        import sqlite3, tempfile
        from save_db import SaveDatabase
        from experiment_rumor_ecology import evaluate_preregistered_hypotheses

        self.assertTrue(Path("PREREGISTRATION_V3.md").exists())
        mock_agg = {
            "motivated_drift": {
                "by_suspicion_bucket": {
                    "low": {"saboteur": {"n": 0, "away_from_speaker_rate": None}, "equally_suspected_loyalist": {"n": 0, "away_from_speaker_rate": None}},
                    "medium": {"saboteur": {"n": 10, "away_from_speaker_rate": 0.30}, "equally_suspected_loyalist": {"n": 10, "away_from_speaker_rate": 0.05}},
                    "high": {"saboteur": {"n": 10, "away_from_speaker_rate": 0.25}, "equally_suspected_loyalist": {"n": 10, "away_from_speaker_rate": 0.05}},
                }
            },
            "by_scarcity": {
                "abundant": {"all": {"avg_tone_to_fact_ratio": 1.05, "avg_events_per_hour": 3.0}},
                "tight": {"all": {"avg_tone_to_fact_ratio": 1.15, "avg_events_per_hour": 2.9}},
                "critical": {"all": {"avg_tone_to_fact_ratio": 1.35, "avg_events_per_hour": 2.8}},
            },
        }
        ev = evaluate_preregistered_hypotheses(mock_agg)
        self.assertEqual(ev["H1_motivated_drift_controlled"]["verdict"], "SUPPORTED")
        self.assertEqual(ev["H2_dual_fidelity_ratio"]["verdict"], "SUPPORTED")

        with tempfile.TemporaryDirectory() as td:
            dbp = Path(td) / "old_v2.db"
            conn = sqlite3.connect(str(dbp))
            conn.execute("""
                CREATE TABLE rumor_hops (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timeline_id TEXT NOT NULL, day INTEGER NOT NULL, phase TEXT NOT NULL,
                    rumor_id TEXT NOT NULL, hop INTEGER NOT NULL, from_id TEXT NOT NULL, to_id TEXT NOT NULL,
                    room TEXT NOT NULL, origin_about_id TEXT NOT NULL, current_about_id TEXT NOT NULL,
                    origin_text TEXT NOT NULL, heard_text TEXT NOT NULL,
                    bunker_rations INTEGER NOT NULL, bunker_water INTEGER NOT NULL, scarcity_tier TEXT NOT NULL,
                    speaker_stress REAL NOT NULL, speaker_hunger REAL NOT NULL, speaker_energy REAL NOT NULL,
                    listener_stress REAL NOT NULL, stress_elevated INTEGER NOT NULL, chain_stress_elevated INTEGER NOT NULL,
                    baseline_mutated INTEGER NOT NULL, stress_mutated INTEGER NOT NULL, any_mutated INTEGER NOT NULL,
                    fidelity REAL NOT NULL, created_at REAL NOT NULL
                )
            """)
            conn.commit()
            conn.close()
            db = SaveDatabase(dbp)
            cols = {r[1] for r in db.conn.execute("PRAGMA table_info(rumor_hops)").fetchall()}
            self.assertIn("fact_fidelity", cols)
            self.assertIn("tone_fidelity", cols)
            self.assertIn("blame_bend", cols)
            self.assertIn("events_per_hour", cols)
            db.close()


if __name__ == "__main__":
    unittest.main()
