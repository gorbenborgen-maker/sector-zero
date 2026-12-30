# SECTOR ZERO

> Autonomous 2.5D post-nuclear bunker survival simulator powered by local LLMs (Ollama) + Utility AI — featuring double-entry resource conservation, dynamic lighting, council trials with room alibis, pre-registered information ecology experiments (dual fact/tone fidelity, motivated directional drift with equally-suspected loyalist controls, matched-content injection), and an interactive God Mode panel.

![SECTOR ZERO 2.5D Bunker Screenshot](docs/screenshot.jpg?v=3)

[English](#english) | [Русский](#русский)

**Version:** `v3.0` · **License:** [MIT](LICENSE) · **22/22 Tests Passing** · **Zero CDN / Zero External Game Engines**

---

## English

### Highlights
- **6 Autonomous AI Residents** with private rooms, roles, personalities, hidden traits (*Saboteur, Hoarder, Paranoid, Altruist*), compressed beliefs, distorted rumors, room alibi logs, and RimWorld-style mental breaks.
- **v3.0 Information Ecology & Pre-Registered Research Controls** ([`PREREGISTRATION_V3.md`](PREREGISTRATION_V3.md)):
  - **Dual Fidelity Split**: tracks hard factual preservation (`fact_fidelity`: subject, room, event) separately from emotional valence (`tone_fidelity`) and `tone_to_fact_ratio` across `abundant`, `tight`, and `critical` scarcity tiers.
  - **Stake-Weighted Motivated Drift + Equally-Suspected Loyalist Control**: logs `blame_bend` (`away_from_speaker` / `toward_rival` / `neutral`), `pre_council_window`, `speaker_is_saboteur`, and `speaker_suspicion_bucket` (`low` / `medium` / `high`) to separate true motivated deflection from baseline suspicion heuristics.
  - **Matched-Content Rumor Injection & Event-Density Control**: inject identical standardized rumors via `POST /api/rumors/inject_matched` across calm vs. critical bunkers while logging `events_per_hour` on every hop to control for retelling bandwidth.
  - **Programmatic Null-Committed Evaluation**: evaluates frozen hypotheses to `SUPPORTED`, `REVERSED`, or `NULL` without post-hoc relabeling, with automatic SQLite `v2 → v3` schema migration and full CSV export (`/api/analytics/rumor_ecology/csv`).
- **2.5D Custom HTML5 Canvas 2D Renderer**: procedural `OffscreenCanvas` floor/wall textures, extruded 2.5D walls with soft contact shadows, animated room props, 60 FPS interpolated 3/4 humanoid sprites with hazmat visors, smart nameplate collision avoidance, dynamic `multiply`/`screen` lighting + flashlight cones during blackouts, particles, and Camera Pan & Zoom + Minimap.
- **Strict Conservation Economy (`Ledger OK`)**: 1,000 crafting recipes unlocked via blueprint scraps, direct resource-for-resource barter (no fiat currency), finite food & water (scavenged, hunted, purified from coal+cloth, or cooked from wood+coal), and slow 120s vein respawn.
- **Permanent Death & Collaborative Progression**: fallen residents stay dead (`6 → 5`), survivors retreat earlier to protect their lives, and the bunker collaborates on the **Evacuation Beacon**, **Water Purifier**, and **Airlock Armory**.
- **Bunker Council, Book of Laws & God Director Panel**: trigger dramatic split-vote trials with on-screen verdict banners, enact 5 Bunker Laws, spawn storms/blackouts/radiation leaks/strangers/airdrops (including click-to-drop on the map), whisper to agents, probe thoughts, generate chronicles, and fork timeline saves.
- **Bilingual Launcher (RU / EN)**: arrow-key language selector (`↑/↓` or `←/→` + `Enter`) in `main.py` plus a live `🌐 RU/EN` topbar toggle.
- **Strict Anti-Leak Speech Filter**: strips `/end`, `<think>...</think>`, chat tokens, JSON payloads, internal IDs, and service function names from agent dialogs and thought probes.

### Quickstart
```bash
pip install -r requirements.txt
ollama pull qwen3.5:9b   # or use Qwen3.5-27B-Q3_K_S for deeper reasoning
python main.py
```

Open `127.0.0.1:8080` in your browser if it does not launch automatically.

### Information Ecology Experiment (v3.0)
```bash
python experiment_rumor_ecology.py --seeds 4 --days 100 --matched-pairs 4 --out-dir experiment_out_v3
```
Runs multi-seed long-horizon simulations plus controlled matched-content pairs, logs every rumor hop (`rumor_hops`) and Bunker Council verdict (`council_metrics`) in SQLite, evaluates the frozen predictions in [`PREREGISTRATION_V3.md`](PREREGISTRATION_V3.md), and exports `rumor_ecology_v3_chart.png`, JSON summary, and raw CSV.

### Running Tests
```bash
python test_sector_zero.py   # 22 unit & integration tests (all mechanics + v3.0 controls)
```

### GitHub Topics
`llm-agents` `multi-agent-systems` `ollama` `simulation` `fastapi` `procedural-generation` `ai-sandbox`

---

## Русский

**Автономный 2.5D-симулятор выживания в постапокалиптическом бункере на локальных LLM (Ollama) + Utility AI** с двойной бухгалтерией ресурсов (`Ledger OK`), динамическим освещением, Советом бункера с проверкой алиби, пререгистрированной экологией слухов v3.0 и интерактивной панелью Бога.

### Основные возможности
- **6 автономных жителей ИИ** с личными комнатами, ролями, скрытыми чертами (*Саботажник, Скряга, Параноик, Альтруист*), слухами, журналом алиби и нервными срывами.
- **Экология слухов и научная телеметрия v3.0** ([`PREREGISTRATION_V3.md`](PREREGISTRATION_V3.md)):
  - **Dual Fidelity**: раздельное измерение точности жестких фактов (`fact_fidelity`) и эмоционального тона (`tone_fidelity`) + их соотношения (`tone_to_fact_ratio`) в спокойном, напряженном и критическом бункере.
  - **Мотивированный дрейф + контроль лоялиста**: учет `blame_bend` (`away_from_speaker` / `toward_rival` / `neutral`), окна перед Советом и корзин подозрений (`low` / `medium` / `high`) для сравнения саботажника с одинаково подозреваемым лоялистом.
  - **Matched-content инъекции и плотность событий**: впрыск идентичных слухов (`POST /api/rumors/inject_matched`) и логирование `events_per_hour` на каждом хопе + автомиграция старых БД SQLite `v2 → v3` и экспорт CSV.
- **Процедурный 2.5D-рендер на чистом HTML5 Canvas 2D** (без CDN и сторонних движков): текстуры пола/стен в `OffscreenCanvas`, объёмные стены с тенями, анимированные пропсы, 60 FPS спрайты жителей со скафандрами, анти-наложение имён, карта света и фонарики при блэкауте, частицы, Pan & Zoom и миникарта.
- **Жёсткий дефицит и закон сохранения (`Ledger OK`)**: 1000 рецептов крафта, прямой бартер без валюты, конечная еда и вода (добыча, очистка из угля и ткани, готовка из дерева и угля), медленный респавн жил (120с).
- **Перманентная смерть (`6 → 5`) и развитие**: общие проекты (**Маяк эвакуации**, **Водоочиститель**, **Арсенал шлюза**), 5 Законов бункера, Совет бункера с голосованием и баннером вердикта.
- **Панель Бога и ветвление сейвов**: буря, блэкаут, утечка радиации (активно герметизируется жителями), заклинивание шлюза, Незнакомец, аирдропы кликом по карте, шёпот, сканер мыслей, хроника и форк веток сохранений.
- **Два языка (RU / EN)**: выбор стрелками в лаунчере `main.py` и живой переключатель `🌐 RU/EN` в шапке.

### Быстрый старт в несколько команд
```bash
pip install -r requirements.txt
ollama pull qwen3.5:9b   # или Qwen3.5-27B-Q3_K_S
python main.py
```

### Эксперимент v3.0 и тесты
```bash
python experiment_rumor_ecology.py --seeds 4 --days 100 --matched-pairs 4
python test_sector_zero.py
```

### Лицензия
Распространяется под лицензией [MIT](LICENSE).
