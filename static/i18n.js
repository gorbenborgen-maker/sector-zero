/**
 * SECTOR ZERO v3.0 — Client-side RU / EN i18n dictionary & live DOM translator.
 */
(function () {
  const I18N = {
    ru: {
      title: "SECTOR ZERO v3.0 — Выживание, 1000 крафтов, Монстры и Бартер",
      brand: "SECTOR ZERO v3.0",
      pause: "Пауза",
      resume: "Продолжить",
      reset: "Сброс",
      dayLabel: "День:",
      nightLabel: "Ночь:",
      apply: "Применить",
      errLog: "📥 Лог ошибок",
      dlgLog: "📥 Лог диалогов",
      ollamaCheck: "Ollama: проверка…",
      strangerTitle: "🚪 Незнакомец у шлюза!",
      strangerAccept: "Впустить",
      strangerReject: "Прогнать",
      stripTitle: "👥 СТАТУС ЖИТЕЛЕЙ (кликните для инспектора и траектории)",
      stripLegend: "Комната: 🛏 Кровать • 🛠 Верстак • 🗄 Шкаф • ⚙️ Станок | 📜 Чертежи/1000",
      chatTitle: "💬 ЖИВОЙ ЧАТ БУНКЕРА",
      fAll: "Все",
      fDialogs: "Диалоги",
      fConflict: "Конфликты",
      fSelected: "Выбр.",
      jumpBottom: "↓ Новые сообщения",
      tabGod: "Бог",
      tabAgent: "Житель",
      tabCatalog: "Крафт",
      tabAnalytics: "Графы",
      tabEvents: "События",
      tabTimelines: "Сейвы",
      secDisasters: "Катастрофы и мир",
      godStorm: "☢ Буря (45с)",
      godBlackout: "⚡ Блэкаут (35с)",
      godStranger: "🚪 Незнакомец",
      godJamAirlock: "🔒 Заклинить шлюз",
      godUnjamAirlock: "🔓 Снять блок шлюза",
      godCouncil: "⚖️ Созвать Совет бункера",
      secLaws: "📜 Законы бункера (Книга законов)",
      lawWork: "⚒ Трудовая повинность",
      lawBeacon: "📡 Приоритет Маяка",
      lawCurfew: "🌙 Комендантский час",
      lawSuit: "🦺 Сначала скафандры",
      lawBarter: "🤝 Свободный бартер",
      godLeak: "☢ Утечка",
      secAirdrop: "Аирдроп в Пустошь",
      godAirdropBtn: "📦 В точку",
      godClickDropBtn: "📍 Клик по Пустоши",
      godClickDropCancel: "❌ Отмена клика",
      secTrait: "Скрытая черта жителя",
      secWhisper: "Шёпот в голову",
      whisperPlaceholder: "Напр.: Пора чинить скафандр!",
      godWhisperBtn: "Шепнуть",
      secProbe: "Сканер мыслей (Agent Probe)",
      probeDefault: "Что ты строишь и с кем меняешься по бартеру?",
      godProbeBtn: "Скан",
      secChronicle: "Хроника бункера",
      godChronicleBtn: "📜 Собрать хронику ветки",
      agentEmpty: "Кликните по жителю на карте или в карточках снизу.",
      catSearchPlaceholder: "Поиск по 1000 рецептам…",
      catFindBtn: "Найти",
      catOnlyOpen: "Открытые",
      secTrustGraph: "Граф доверия между жителями",
      secResDynamics: "Динамика ресурсов бункера",
      resLegend: "🟢 Еда · 🔵 Вода · 🟠 Топливо · ⚪ Сырьё · 🟣 Товары",
      secRumorEcology: "Экология слухов (Fidelity vs Дефицит)",
      rumorLegendWait: "🟢 Спокойная цепь (Null) · 🔴 Стресс/Дефицит · сбор данных…",
      secMilestones: "⭐ Ключевые вехи сюжета",
      secAllEvents: "Все события",
      secCheckpoints: "Чекпоинты и ветвление",
      forkPlaceholder: "Название ветки/сейва",
      saveBtn: "Сейв",
      forkBtn: "Форк",
      secSavedPoints: "Сохранённые точки",
      beaconWord: "Маяк",
      purifierDone: "💧 Очиститель ✓",
      armoryDone: "🛡️ Арсенал ✓",
      councilTitle: "⚖️ СОВЕТ БУНКЕРА",
      councilReason: "Повод:",
      councilAccused: "Подсудимый:",
      dayShort: "День",
      branchShort: "Ветка",
      voteExile: "🚫 Изгнать",
      voteBanSuit: "🦺 Запрет скаф.",
      voteAcquit: "✅ Оправдать",
      aliveTitle: "Живые жители (смерть необратима!)",
      hopeTitle: "Надежда бункера (Frostpunk)",
      discontentTitle: "Недовольство бункера (бунт при 100%)",
      soundTitle: "Звуковые эффекты",
      errLogTitle: "Скачать logs/errors.log",
      dlgLogTitle: "Скачать logs/thoughts_and_dialogs.log",
      purifierTitle: "Проект «Водоочиститель»: очистка угля+ткани в 2 воды",
      armoryTitle: "Проект «Арсенал шлюза»: -30% износа скафандров и +3 атаки",
      phaseProgressTitle: "Прогресс текущей фазы",
      lawWorkTitle: "Без добычи/крафта — нет доступа к еде",
      lawBeaconTitle: "Сборка Радиомаяка важнее личного комфорта",
      lawCurfewTitle: "Ночью все обязаны спать в комнатах",
      lawSuitTitle: "Приоритет ремонта скафандров",
      lawBarterTitle: "Свободный бартер и +Надежда",
      leakRooms: {
        common: "Общий зал",
        generator: "Генераторная",
        medbay: "Медблок",
        room_eng: "Комната Виктора",
        room_stalker: "Комната Лисы",
        room_medic: "Комната Алисы",
        room_hacker: "Комната Кота",
        room_qm: "Комната Марка",
        room_guard: "Комната Грома",
      },
      airdropPois: {
        poi_forest: "Роща (Дерево)",
        poi_quarry: "Карьер (Камень)",
        poi_iron_vein: "Железная жила",
        poi_market: "Супермаркет",
        poi_pharmacy: "Аптека",
        poi_convoy: "Конвой",
        poi_military: "Военный блокпост",
      },
      airdropKinds: {
        materials: "Сырьё (дерево/железо/ткань)",
        blueprints: "Обрывки чертежей",
        supplies: "Еда и вода",
        meds: "Медикаменты",
        pistol: "🔫 Боевой пистолет",
        kompromat: "💾 Флешка с компроматом",
      },
      traitOptions: {
        none: "Нет черты",
        saboteur: "Саботажник",
        hoarder: "Крыса",
        paranoid: "Параноик",
      },
      catOptions: {
        "": "Все категории",
        furniture: "🛏 Мебель и база",
        tools: "⛏ Инструменты",
        weapons: "⚔️ Оружие",
        armor: "🛡 Защита и броня",
        suit_parts: "🧰 Запчасти скафандра",
        electronics: "🔌 Электроника",
        chemistry: "🧪 Медицина и химия",
        food_tech: "🥫 Еда и вода",
        barter_goods: "📦 Бартерные товары",
        relics: "💎 Модули и реликвии",
      },
    },
    en: {
      title: "SECTOR ZERO v3.0 — Survival, 1000 Crafts, Monsters & Barter",
      brand: "SECTOR ZERO v3.0",
      pause: "Pause",
      resume: "Resume",
      reset: "Reset",
      dayLabel: "Day:",
      nightLabel: "Night:",
      apply: "Apply",
      errLog: "📥 Error Log",
      dlgLog: "📥 Dialog Log",
      ollamaCheck: "Ollama: checking…",
      strangerTitle: "🚪 Stranger at the Airlock!",
      strangerAccept: "Let In",
      strangerReject: "Turn Away",
      stripTitle: "👥 RESIDENTS STATUS (click for inspector & path)",
      stripLegend: "Room: 🛏 Bed • 🛠 Workbench • 🗄 Locker • ⚙️ Station | 📜 Blueprints/1000",
      chatTitle: "💬 BUNKER LIVE CHAT",
      fAll: "All",
      fDialogs: "Dialogs",
      fConflict: "Conflicts",
      fSelected: "Sel.",
      jumpBottom: "↓ New messages",
      tabGod: "God",
      tabAgent: "Agent",
      tabCatalog: "Craft",
      tabAnalytics: "Charts",
      tabEvents: "Events",
      tabTimelines: "Saves",
      secDisasters: "Disasters & World",
      godStorm: "☢ Storm (45s)",
      godBlackout: "⚡ Blackout (35s)",
      godStranger: "🚪 Stranger",
      godJamAirlock: "🔒 Jam Airlock",
      godUnjamAirlock: "🔓 Unjam Airlock",
      godCouncil: "⚖️ Convene Bunker Council",
      secLaws: "📜 Bunker Laws (Book of Laws)",
      lawWork: "⚒ Work for Food",
      lawBeacon: "📡 Beacon Priority",
      lawCurfew: "🌙 Night Curfew",
      lawSuit: "🦺 Suits First",
      lawBarter: "🤝 Open Barter",
      godLeak: "☢ Rad Leak",
      secAirdrop: "Wasteland Airdrop",
      godAirdropBtn: "📦 Drop at POI",
      godClickDropBtn: "📍 Click Wasteland",
      godClickDropCancel: "❌ Cancel Click",
      secTrait: "Resident Hidden Trait",
      secWhisper: "Whisper into Mind",
      whisperPlaceholder: "E.g.: Time to repair the hazmat suit!",
      godWhisperBtn: "Whisper",
      secProbe: "Mind Scanner (Agent Probe)",
      probeDefault: "What are you building and who are you bartering with?",
      godProbeBtn: "Probe",
      secChronicle: "Bunker Chronicle",
      godChronicleBtn: "📜 Generate Branch Chronicle",
      agentEmpty: "Click a resident on the map or in the status cards below.",
      catSearchPlaceholder: "Search 1000 recipes…",
      catFindBtn: "Find",
      catOnlyOpen: "Unlocked",
      secTrustGraph: "Resident Trust Graph",
      secResDynamics: "Bunker Resource Dynamics",
      resLegend: "🟢 Food · 🔵 Water · 🟠 Fuel · ⚪ Raw · 🟣 Goods",
      secRumorEcology: "Rumor Ecology (Fidelity vs Scarcity)",
      rumorLegendWait: "🟢 Calm chain (Null) · 🔴 Stress/Scarcity · collecting data…",
      secMilestones: "⭐ Key Story Milestones",
      secAllEvents: "All Events",
      secCheckpoints: "Checkpoints & Forking",
      forkPlaceholder: "Branch / save name",
      saveBtn: "Save",
      forkBtn: "Fork",
      secSavedPoints: "Saved Checkpoints",
      beaconWord: "Beacon",
      purifierDone: "💧 Purifier ✓",
      armoryDone: "🛡️ Armory ✓",
      councilTitle: "⚖️ BUNKER COUNCIL",
      councilReason: "Reason:",
      councilAccused: "Accused:",
      dayShort: "Day",
      branchShort: "Branch",
      voteExile: "🚫 Exile",
      voteBanSuit: "🦺 Ban Suit",
      voteAcquit: "✅ Acquit",
      aliveTitle: "Living residents (death is permanent!)",
      hopeTitle: "Bunker Hope (Frostpunk)",
      discontentTitle: "Bunker Discontent (riot at 100%)",
      soundTitle: "Sound effects",
      errLogTitle: "Download logs/errors.log",
      dlgLogTitle: "Download logs/thoughts_and_dialogs.log",
      purifierTitle: "Water Purifier Project: refines coal+cloth into 2 water",
      armoryTitle: "Airlock Armory Project: -30% suit wear & +3 attack",
      phaseProgressTitle: "Current phase progress",
      lawWorkTitle: "No gathering/crafting — no access to food",
      lawBeaconTitle: "Radio Beacon assembly takes priority over comfort",
      lawCurfewTitle: "Everyone must sleep in rooms at night",
      lawSuitTitle: "Prioritize hazmat suit repairs",
      lawBarterTitle: "Open barter and +Hope",
      leakRooms: {
        common: "Common Hall",
        generator: "Generator Room",
        medbay: "Medbay",
        room_eng: "Victor's Room",
        room_stalker: "Fox's Room",
        room_medic: "Alice's Room",
        room_hacker: "Cat's Room",
        room_qm: "Mark's Room",
        room_guard: "Thunder's Room",
      },
      airdropPois: {
        poi_forest: "Grove (Wood)",
        poi_quarry: "Quarry (Stone)",
        poi_iron_vein: "Iron Vein",
        poi_market: "Supermarket",
        poi_pharmacy: "Pharmacy",
        poi_convoy: "Convoy",
        poi_military: "Military Outpost",
      },
      airdropKinds: {
        materials: "Raw Materials (wood/iron/cloth)",
        blueprints: "Blueprint Scraps",
        supplies: "Food & Water",
        meds: "Medical Supplies",
        pistol: "🔫 Combat Pistol",
        kompromat: "💾 Blackmail Drive",
      },
      traitOptions: {
        none: "No trait",
        saboteur: "Saboteur",
        hoarder: "Hoarder",
        paranoid: "Paranoid",
      },
      catOptions: {
        "": "All categories",
        furniture: "🛏 Furniture & Base",
        tools: "⛏ Tools",
        weapons: "⚔️ Weapons",
        armor: "🛡 Protection & Armor",
        suit_parts: "🧰 Hazmat Suit Parts",
        electronics: "🔌 Electronics",
        chemistry: "🧪 Medicine & Chemistry",
        food_tech: "🥫 Food & Water",
        barter_goods: "📦 Barter Goods",
        relics: "💎 Modules & Relics",
      },
    },
  };

  let currentLang = "ru";

  function t(key) {
    const dict = I18N[currentLang] || I18N.ru;
    return dict[key] !== undefined ? dict[key] : (I18N.ru && I18N.ru[key] !== undefined ? I18N.ru[key] : key);
  }

  function setText(sel, text) {
    const el = document.querySelector(sel);
    if (el) el.textContent = text;
  }

  function setAttr(sel, attr, val) {
    const el = document.querySelector(sel);
    if (el) el.setAttribute(attr, val);
  }

  function translateSelectOptions(selId, mapObj) {
    const sel = document.getElementById(selId);
    if (!sel || !mapObj) return;
    Array.from(sel.options).forEach((opt) => {
      if (mapObj[opt.value] !== undefined) {
        opt.textContent = mapObj[opt.value];
      }
    });
  }

  function setLabelPrefix(selectId, prefixText) {
    const sel = document.getElementById(selectId);
    if (!sel || !sel.parentElement) return;
    const lbl = sel.parentElement;
    for (const node of lbl.childNodes) {
      if (node.nodeType === Node.TEXT_NODE && node.textContent.trim().length > 0) {
        node.textContent = prefixText + " ";
        return;
      }
    }
  }

  function applyI18n(lang) {
    currentLang = lang === "en" ? "en" : "ru";
    document.documentElement.lang = currentLang;
    document.title = t("title");

    const langBtn = document.getElementById("btn-lang");
    if (langBtn) langBtn.textContent = currentLang === "en" ? "🌐 EN" : "🌐 RU";

    setText(".brand strong", t("brand"));
    setText("#btn-reset", t("reset"));
    setText("#btn-apply-models", t("apply"));
    setText('a[href="/api/logs/errors"]', t("errLog"));
    setText('a[href="/api/logs/dialogs"]', t("dlgLog"));
    setLabelPrefix("select-fast-model", t("dayLabel"));
    setLabelPrefix("select-deep-model", t("nightLabel"));

    setAttr("#alive-badge", "title", t("aliveTitle"));
    setAttr("#hope-badge", "title", t("hopeTitle"));
    setAttr("#discontent-badge", "title", t("discontentTitle"));
    setAttr("#btn-sound", "title", t("soundTitle"));
    setAttr(".phase-progress-wrap", "title", t("phaseProgressTitle"));
    setAttr('a[href="/api/logs/errors"]', "title", t("errLogTitle"));
    setAttr('a[href="/api/logs/dialogs"]', "title", t("dlgLogTitle"));
    setAttr("#purifier-badge", "title", t("purifierTitle"));
    setAttr("#armory-badge", "title", t("armoryTitle"));

    setText("#stranger-banner strong", t("strangerTitle"));
    setText("#btn-stranger-accept", t("strangerAccept"));
    setText("#btn-stranger-reject", t("strangerReject"));
    setText(".strip-head span:first-child", t("stripTitle"));
    setText(".strip-head .legend", t("stripLegend"));
    setText(".chat-panel .panel-head > span", t("chatTitle"));
    setText('.chat-filter[data-cfilter="all"]', t("fAll"));
    setText('.chat-filter[data-cfilter="dialogs"]', t("fDialogs"));
    setText('.chat-filter[data-cfilter="conflict"]', t("fConflict"));
    setText('.chat-filter[data-cfilter="selected"]', t("fSelected"));
    setText("#chat-jump-bottom", t("jumpBottom"));

    setText('.tab[data-tab="god"]', t("tabGod"));
    setText('.tab[data-tab="agent"]', t("tabAgent"));
    setText('.tab[data-tab="catalog"]', t("tabCatalog"));
    setText('.tab[data-tab="analytics"]', t("tabAnalytics"));
    setText('.tab[data-tab="events"]', t("tabEvents"));
    setText('.tab[data-tab="timelines"]', t("tabTimelines"));

    setText("#god-storm", t("godStorm"));
    setText("#god-blackout", t("godBlackout"));
    setText("#god-stranger", t("godStranger"));
    setText("#god-jam-airlock", t("godJamAirlock"));
    setText("#god-council", t("godCouncil"));
    setText('.law-btn[data-law="work_for_food"]', t("lawWork"));
    setAttr('.law-btn[data-law="work_for_food"]', "title", t("lawWorkTitle"));
    setText('.law-btn[data-law="beacon_priority"]', t("lawBeacon"));
    setAttr('.law-btn[data-law="beacon_priority"]', "title", t("lawBeaconTitle"));
    setText('.law-btn[data-law="curfew"]', t("lawCurfew"));
    setAttr('.law-btn[data-law="curfew"]', "title", t("lawCurfewTitle"));
    setText('.law-btn[data-law="suit_first"]', t("lawSuit"));
    setAttr('.law-btn[data-law="suit_first"]', "title", t("lawSuitTitle"));
    setText('.law-btn[data-law="open_barter"]', t("lawBarter"));
    setAttr('.law-btn[data-law="open_barter"]', "title", t("lawBarterTitle"));
    setText("#god-leak", t("godLeak"));
    setText("#god-airdrop", t("godAirdropBtn"));
    setText("#god-airdrop-click", t("godClickDropBtn"));
    setText("#god-whisper", t("godWhisperBtn"));
    setText("#god-probe", t("godProbeBtn"));
    setText("#god-chronicle", t("godChronicleBtn"));
    setText("#cat-refresh", t("catFindBtn"));
    setText("#btn-save-cp", t("saveBtn"));
    setText("#btn-fork", t("forkBtn"));

    setAttr("#whisper-text", "placeholder", t("whisperPlaceholder"));
    setAttr("#cat-search", "placeholder", t("catSearchPlaceholder"));
    setAttr("#fork-label", "placeholder", t("forkPlaceholder"));

    // Translate default probe question only if user hasn't customized it
    const probeIn = document.getElementById("probe-question");
    if (probeIn) {
      const v = probeIn.value.trim();
      if (!v || v === I18N.ru.probeDefault || v === I18N.en.probeDefault) {
        probeIn.value = t("probeDefault");
      }
    }

    // Translate checkbox label for #cat-only-open
    const onlyOpen = document.getElementById("cat-only-open");
    if (onlyOpen && onlyOpen.parentElement) {
      for (const node of onlyOpen.parentElement.childNodes) {
        if (node.nodeType === Node.TEXT_NODE && node.textContent.trim().length > 0) {
          node.textContent = " " + t("catOnlyOpen");
        }
      }
    }

    // Translate empty agent inspector placeholder
    const insp = document.getElementById("agent-inspector");
    if (insp && insp.classList.contains("inspector-empty")) {
      insp.textContent = t("agentEmpty");
    }

    // Translate all dropdown <option> items
    translateSelectOptions("leak-room", t("leakRooms"));
    translateSelectOptions("airdrop-poi", t("airdropPois"));
    translateSelectOptions("airdrop-kind", t("airdropKinds"));
    translateSelectOptions("trait-value", t("traitOptions"));
    translateSelectOptions("cat-filter", t("catOptions"));

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (k) el.textContent = t(k);
    });
  }

  window.SZ_I18N = {
    t,
    applyI18n,
    getLang: () => currentLang,
  };
})();
