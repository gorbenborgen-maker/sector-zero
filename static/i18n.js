/**
 * SECTOR ZERO v2.0 — Client-side RU / EN i18n dictionary & live DOM translator.
 */
(function () {
  const I18N = {
    ru: {
      title: "SECTOR ZERO v2.0 — Выживание, 1000 крафтов, Монстры и Бартер",
      brand: "SECTOR ZERO v2.0",
      pause: "Пауза",
      resume: "Продолжить",
      reset: "Сброс",
      dayLabel: "День:",
      nightLabel: "Ночь:",
      apply: "Применить",
      errLog: "📥 Лог ошибок",
      dlgLog: "📥 Лог диалогов",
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
      secTrait: "Скрытая черта жителя",
      secWhisper: "Шёпот в голову",
      godWhisperBtn: "Шепнуть",
      secProbe: "Сканер мыслей (Agent Probe)",
      godProbeBtn: "Опросить",
      secChronicle: "Хроника таймлайна",
      godChronicleBtn: "📜 Сгенерировать хронику",
      secMilestones: "⭐ Ключевые вехи сюжета",
      secAllEvents: "Все события",
      secCheckpoints: "Чекпоинты и ветвление",
      saveBtn: "Сейв",
      forkBtn: "Форк",
      secSavedPoints: "Сохранённые точки",
      secRumorEcology: "Экология слухов (Fidelity vs Дефицит)",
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
    },
    en: {
      title: "SECTOR ZERO v2.0 — Survival, 1000 Crafts, Monsters & Barter",
      brand: "SECTOR ZERO v2.0",
      pause: "Pause",
      resume: "Resume",
      reset: "Reset",
      dayLabel: "Day:",
      nightLabel: "Night:",
      apply: "Apply",
      errLog: "📥 Error Log",
      dlgLog: "📥 Dialog Log",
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
      secTrait: "Resident Hidden Trait",
      secWhisper: "Whisper into Mind",
      godWhisperBtn: "Whisper",
      secProbe: "Mind Scanner (Agent Probe)",
      godProbeBtn: "Probe All",
      secChronicle: "Timeline Chronicle",
      godChronicleBtn: "📜 Generate Chronicle",
      secMilestones: "⭐ Key Story Milestones",
      secAllEvents: "All Events",
      secCheckpoints: "Checkpoints & Forking",
      saveBtn: "Save",
      forkBtn: "Fork",
      secSavedPoints: "Saved Checkpoints",
      secRumorEcology: "Rumor Ecology (Fidelity vs Scarcity)",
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
    },
  };

  let currentLang = "ru";

  function t(key) {
    const dict = I18N[currentLang] || I18N.ru;
    return dict[key] || (I18N.ru && I18N.ru[key]) || key;
  }

  function setText(sel, text) {
    const el = document.querySelector(sel);
    if (el) el.textContent = text;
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
    setText('.law-btn[data-law="beacon_priority"]', t("lawBeacon"));
    setText('.law-btn[data-law="curfew"]', t("lawCurfew"));
    setText('.law-btn[data-law="suit_first"]', t("lawSuit"));
    setText('.law-btn[data-law="open_barter"]', t("lawBarter"));
    setText("#god-leak", t("godLeak"));
    setText("#god-airdrop", t("godAirdropBtn"));
    setText("#god-click-drop", t("godClickDropBtn"));
    setText("#god-whisper-btn", t("godWhisperBtn"));
    setText("#god-probe-btn", t("godProbeBtn"));
    setText("#god-chronicle-btn", t("godChronicleBtn"));
    setText("#btn-save-cp", t("saveBtn"));
    setText("#btn-fork", t("forkBtn"));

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
