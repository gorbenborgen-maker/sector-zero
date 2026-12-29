# SECTOR ZERO

> Autonomous 2D bunker survival simulation powered by local LLMs (Ollama) + Utility AI, featuring double-entry resource conservation, dynamic lighting, council trials with room alibis, delayed sabotage, rumors, and an interactive God Mode panel.

![SECTOR ZERO 2.5D Bunker Screenshot](docs/screenshot.jpg)

[English](#english) | [Русский](#русский)

**Version:** `v2.0` · **License:** [MIT](LICENSE) · **Zero CDN / Zero External Game Engines**

---

## English

### Highlights
- **6 Autonomous AI Residents** with private rooms, roles, personalities, hidden traits (*Saboteur, Hoarder, Paranoid*), compressed beliefs, distorted rumors, room alibi logs, and RimWorld-style mental breaks.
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

Open `http://127.0.0.1:8080` if the browser does not launch automatically.

### Information Ecology Experiment (v2.0)
```bash
python experiment_rumor_ecology.py --seeds 8 --days 10
```
Logs every rumor retelling hop (`rumor_hops`) and Bunker Council verdict (`council_metrics`) in SQLite, separating uniform baseline drift (null hypothesis) from stress/scarcity-driven distortion, and exports `rumor_ecology_v2_chart.png` + CSV.

### Running Tests
```bash
python -m pytest test_sector_zero.py   # or: python test_sector_zero.py
```

### GitHub Topics
`llm-agents` `multi-agent-systems` `ollama` `simulation` `fastapi` `procedural-generation` `ai-sandbox`

---

## Русский

**Автономный 2.5D-симулятор выживания в бункере на локальных LLM (Ollama) + Utility AI** с двойной бухгалтерией ресурсов (`Ledger OK`), динамическим освещением, Советом бункера с проверкой алиби, отложенным саботажем, слухами и интерактивной панелью Бога.

### Основные возможности
- **6 автономных жителей ИИ** с личными комнатами, ролями, скрытыми чертами (*Саботажник, Скряга, Параноик*), слухами, журналом алиби и нервными срывами.
- **Процедурный 2.5D-рендер на чистом HTML5 Canvas 2D** (без CDN и сторонних движков): текстуры пола/стен в `OffscreenCanvas`, объёмные стены с тенями, анимированные пропсы, 60 FPS спрайты жителей со скафандрами, анти-наложение имён, карта света и фонарики при блэкауте, частицы, Pan & Zoom и миникарта.
- **Жёсткий дефицит и закон сохранения (`Ledger OK`)**: 1000 рецептов крафта, прямой бартер без валюты, конечная еда и вода (добыча, очистка из угля и ткани, готовка из дерева и угля), медленный респавн жил (120с).
- **Перманентная смерть (`6 → 5`) и развитие**: общие проекты (**Маяк эвакуации**, **Водоочиститель**, **Арсенал шлюза**), 5 Законов бункера, Совет бункера с голосованием и баннером вердикта.
- **Панель Бога и ветвление сейвов**: буря, блэкаут, утечка радиации (активно герметизируется жителями), заклинивание шлюза, Незнакомец, аирдропы кликом по карте, шёпот, сканер мыслей, хроника и форк веток сохранений.
- **Два языка (RU / EN)**: выбор стрелками в лаунчере `main.py` и живой переключатель `🌐 RU/EN` в шапке.

### Быстрый старт
```bash
pip install -r requirements.txt
ollama pull qwen3.5:9b   # или Qwen3.5-27B-Q3_K_S
python main.py
```

### Тесты
```bash
python test_sector_zero.py
```

### Лицензия
Распространяется под лицензией [MIT](LICENSE).
