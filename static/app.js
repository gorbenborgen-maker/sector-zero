let chatFilter = 'all';
// Клиент SECTOR ZERO v2: WebSocket, 60fps Canvas, отдельный Живой Чат, карточки наблюдателя, каталог 1000 рецептов и выгрузка логов.

function isEnLang() {
  if (window.SZ_I18N) return window.SZ_I18N.getLang() === "en";
  return !!(latestState && latestState.lang === "en");
}
function tr(ru, en) {
  return isEnLang() ? en : ru;
}

const RES_META = [
  ["rations", "🥫", "Еда", "Food"],
  ["water", "💧", "Вода", "Water"],
  ["wood", "🪵", "Дерево", "Wood"],
  ["stone", "🪨", "Камень", "Stone"],
  ["iron", "⛓", "Железо", "Iron"],
  ["cloth", "🧵", "Ткань", "Cloth"],
  ["electronics", "🔌", "Электроника", "Electronics"],
  ["fuel", "⛽", "Топливо", "Fuel"],
];

const TRAIT_LABELS_RU = {
  saboteur: "Саботажник",
  hoarder: "Скряга",
  paranoid: "Параноик",
  altruist: "Альтруист",
  none: "Обычный",
};
const TRAIT_LABELS_EN = {
  saboteur: "Saboteur",
  hoarder: "Hoarder",
  paranoid: "Paranoid",
  altruist: "Altruist",
  none: "Normal",
};
function traitLabel(key) {
  const map = isEnLang() ? TRAIT_LABELS_EN : TRAIT_LABELS_RU;
  return map[key] || key;
}

const FURN_SLOTS = [
  ["bed", "🛏", "Кровать", "Bed"],
  ["workbench", "🛠", "Верстак", "Workbench"],
  ["locker", "🗄", "Шкаф", "Locker"],
  ["station", "⚙️", "Станок", "Station"],
];

let latestState = null;
let selectedAgentId = null;
let modelsInitialized = false;
let lastChatSig = "";
let lastEventsSig = "";

const canvas = document.getElementById("world-canvas");
const renderer = new SectorZeroRenderer(canvas, (agentId) => {
  selectedAgentId = agentId;
  renderer.setSelected(agentId);
  switchTab("agent");
  renderInspector();
  renderObserverCards();
});

async function apiPost(url, body = {}) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

function escapeHtml(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  document.querySelectorAll(".tab-body").forEach((p) => p.classList.toggle("active", p.id === `tab-${name}`));
  if (name === "catalog") loadCatalog();
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

async function loadCatalog() {
  const q = encodeURIComponent(document.getElementById("cat-search").value.trim());
  const cat = encodeURIComponent(document.getElementById("cat-filter").value);
  const onlyOpen = document.getElementById("cat-only-open").checked ? "true" : "false";
  try {
    const res = await fetch(`/api/catalog?q=${q}&category=${cat}&only_unlocked=${onlyOpen}&limit=60`);
    const data = await res.json();
    document.getElementById("catalog-header").textContent = isEnLang()
      ? `Craft Catalog: ${data.unlocked_total} of ${data.total} unlocked (${data.matched} found)`
      : `Каталог крафта: открыто ${data.unlocked_total} из ${data.total} (найдено ${data.matched})`;
    const list = document.getElementById("catalog-list");
    list.innerHTML = (data.items || [])
      .map((r) => {
        const ing = Object.entries(r.ingredients || {}).map(([k, v]) => `${k}×${v}`).join(", ");
        const badge = r.unlocked
          ? `<span style="color:#86efac">${tr("✓ Открыт", "✓ Unlocked")}</span>`
          : `<span class="muted">${tr("🔒 Чертёж", "🔒 Blueprint")}</span>`;
        return `
          <div class="cp-item" style="opacity:${r.unlocked ? 1 : 0.65}">
            <div>
              <strong>${escapeHtml(r.name)}</strong> <span class="muted">[T${r.tier} • ${escapeHtml(r.station)}]</span>
              <div class="muted">${escapeHtml(ing)}</div>
            </div>
            <div style="font-size:10.5px;white-space:nowrap">${badge}</div>
          </div>
        `;
      })
      .join("");
  } catch (_) {}
}

document.getElementById("cat-refresh").addEventListener("click", loadCatalog);
document.getElementById("cat-filter").addEventListener("change", loadCatalog);
document.getElementById("cat-only-open").addEventListener("change", loadCatalog);

function renderTopbar(st) {
  document.getElementById("timeline-badge").textContent = `${tr("Ветка", "Branch")} ${st.timeline_id}`;
  document.getElementById("phase-badge").textContent = `${tr("День", "Day")} ${st.day} • ${st.phase_label}`;
  document.getElementById("phase-progress-bar").style.width = `${Math.round((st.phase_progress || 0) * 100)}%`;

  const bar = document.getElementById("resources-bar");
  const stg = st.storage || {};
  const parts = RES_META.map(([k, icon, labelRu, labelEn]) => {
    const val = stg[k] ?? 0;
    const low = (k === "rations" || k === "water" || k === "fuel") && val <= 4 ? "low" : "";
    return `<span class="res-item ${low}" title="${tr(labelRu, labelEn)}">${icon}<b>${val}</b></span>`;
  });
  const cs = st.catalog_stats || { total: 1000, unlocked_any: 20 };
  parts.push(`<span class="res-item" title="${tr("Открытые рецепты крафта", "Unlocked crafting recipes")}">📜<b>${cs.unlocked_any}/${cs.total}</b></span>`);
  parts.push(`<span class="res-item ${st.oxygen < 45 ? "low" : ""}" title="${tr("Кислород", "Oxygen")}">O₂<b>${Math.round(st.oxygen)}%</b></span>`);
  parts.push(`<span class="res-item ${!st.power_on ? "low" : ""}" title="${tr("Генератор", "Generator")}">⚡<b>${st.power_on ? Math.round(st.generator_integrity) + "%" : "OFF"}</b></span>`);
  parts.push(
    st.conservation_ok
      ? `<span class="ledger-ok" title="${tr("Закон сохранения ресурсов", "Resource conservation OK")}">Ledger OK</span>`
      : `<span class="ledger-bad" title="${tr("Расхождение ресурсов", "Resource ledger mismatch")}">Ledger !</span>`
  );
  bar.innerHTML = parts.join("");

  // Кнопка блокировки шлюза показывает актуальный статус!
  const jamDoor = (st.doors || []).find((d) => d.id === "door_airlock_out");
  const jamBtn = document.getElementById("god-jam-airlock");
  if (jamDoor && jamDoor.jammed) {
    jamBtn.textContent = tr("🔓 Снять блок шлюза", "🔓 Unjam Airlock");
    jamBtn.classList.add("warn");
  } else {
    jamBtn.textContent = tr("🔒 Заклинить шлюз", "🔒 Jam Airlock");
    jamBtn.classList.remove("warn");
  }

  const btnPause = document.getElementById("btn-pause");
  btnPause.textContent = st.paused ? tr("Продолжить", "Resume") : tr("Пауза", "Pause");
  btnPause.classList.toggle("warn", st.paused);

  document.querySelectorAll(".speed-btn").forEach((b) => {
    b.classList.toggle("active", Number(b.dataset.speed) === Number(st.speed));
  });

  const sb = document.getElementById("stranger-banner");
  if (st.stranger_event && !st.stranger_event.resolved) {
    sb.classList.remove("hidden");
    document.getElementById("stranger-desc").textContent = " " + st.stranger_event.description;
  } else {
    sb.classList.add("hidden");
  }

  const ol = st.ollama || {};
  const pill = document.getElementById("ollama-pill");
  if (ol.online) {
    pill.className = "pill on";
    pill.textContent = `Ollama ON (${ol.calls})`;
  } else {
    pill.className = "pill off";
    pill.textContent = tr("Фолбэк (без Ollama)", "Fallback (no Ollama)");
  }

  if (!modelsInitialized && ol.fast_model) {
    modelsInitialized = true;
    const list = Array.from(new Set([ol.fast_model, ol.deep_model, "qwen3.5:9b", "lfm3:1.7b", ...(ol.available_models || [])])).filter(Boolean);
    const fillSelect = (id, current) => {
      const sel = document.getElementById(id);
      sel.innerHTML = list.map((m) => `<option value="${escapeHtml(m)}" ${m === current ? "selected" : ""}>${escapeHtml(m)}</option>`).join("");
    };
    fillSelect("select-fast-model", ol.fast_model);
    fillSelect("select-deep-model", ol.deep_model);
  }
}

function renderObserverCards() {
  if (!latestState) return;
  const grid = document.getElementById("observer-grid");
  const html = (latestState.agents || []).map((a) => {
    const built = new Set(a.built_items || []);
    const foodPct = Math.max(0, Math.min(100, 100 - a.hunger));
    const waterPct = Math.max(0, Math.min(100, 100 - a.thirst));
    const energyPct = Math.max(0, Math.min(100, a.energy));
    const hpPct = Math.max(0, Math.min(100, a.hp));

    const furnHtml = FURN_SLOTS.map(([k, icon, titleRu, titleEn]) => {
      const ok = built.has(k);
      return `<span class="furn-slot ${ok ? "built" : ""}" title="${tr(titleRu, titleEn)}: ${ok ? tr("построено", "built") : tr("нет", "none")}">${icon}</span>`;
    }).join("");

    const prog = a.work_progress > 0 && a.work_progress < 1 ? ` (${Math.round(a.work_progress * 100)}%)` : "";
    return `
      <div class="obs-card ${a.id === selectedAgentId ? "selected" : ""} ${!a.alive ? "dead" : ""}" data-agent="${a.id}">
        <div class="obs-top">
          <span class="obs-name" style="color:${a.color}">${escapeHtml(a.name)}</span>
          <span class="obs-role">${escapeHtml(a.role)}</span>
        </div>
        <div class="obs-act" title="${escapeHtml(a.activity)}">${a.activity_icon || "•"} ${escapeHtml(a.activity)}${prog}</div>
        <div class="obs-bars">
          <div class="mini-bar-wrap" title="HP: ${Math.round(a.hp)}">
            <div class="mini-bar"><div style="width:${hpPct}%;background:#22c55e"></div></div>
            <span class="mini-bar-lbl">HP</span>
          </div>
          <div class="mini-bar-wrap" title="${tr("Сытость", "Satiety")}: ${Math.round(foodPct)}%">
            <div class="mini-bar"><div style="width:${foodPct}%;background:#f59e0b"></div></div>
            <span class="mini-bar-lbl">${tr("Еда", "Food")}</span>
          </div>
          <div class="mini-bar-wrap" title="${tr("Вода", "Water")}: ${Math.round(waterPct)}%">
            <div class="mini-bar"><div style="width:${waterPct}%;background:#38bdf8"></div></div>
            <span class="mini-bar-lbl">${tr("Вода", "Wtr")}</span>
          </div>
          <div class="mini-bar-wrap" title="${tr("Энергия", "Energy")}: ${Math.round(energyPct)}%">
            <div class="mini-bar"><div style="width:${energyPct}%;background:#a78bfa"></div></div>
            <span class="mini-bar-lbl">${tr("Сон", "Rest")}</span>
          </div>
          <div class="mini-bar-wrap" title="${tr("Стресс", "Stress")}: ${Math.round(a.stress || 0)}%">
            <div class="mini-bar"><div style="width:${Math.max(0, Math.min(100, a.stress || 0))}%;background:${(a.stress || 0) >= 80 ? "#ef4444" : "#f97316"}"></div></div>
            <span class="mini-bar-lbl">${tr("Стр", "Str")}</span>
          </div>
        </div>
        <div class="obs-furniture">
          <span>${furnHtml}</span>
          <span class="muted" style="font-size:10px" title="${tr("Рецепты / Мобы / Бартер", "Recipes / Mobs / Barter")}">📜${a.unlocked_count || 20} ⚔${a.monsters_killed || 0} 🤝${a.barter_count || 0}</span>
        </div>
      </div>
    `;
  }).join("");
  grid.innerHTML = html;

  grid.querySelectorAll(".obs-card").forEach((card) => {
    card.addEventListener("click", () => {
      selectedAgentId = card.dataset.agent;
      renderer.setSelected(selectedAgentId);
      switchTab("agent");
      renderInspector();
      renderObserverCards();
    });
  });
}

let renderedChatKeys = [];
let renderedChatFilterKey = "";

function _buildChatNode(m) {
  const div = document.createElement("div");
  div.className = `chat-msg kind-${m.kind || "say"}`;
  div.style.borderLeftColor = m.color || "#38bdf8";
  const tgt = m.target ? ` → <b>${escapeHtml(m.target)}</b>` : "";
  div.innerHTML = `
    <div class="chat-meta">
      <span class="chat-author" style="color:${m.color || "#38bdf8"}">${escapeHtml(m.name)}${tgt} <span class="muted">(${escapeHtml(m.role)})</span></span>
      <span class="chat-room">${tr("Д", "D")}${m.day} • ${escapeHtml(m.room)}</span>
    </div>
    <div class="chat-text">${escapeHtml(m.text)}</div>
  `;
  return div;
}

function renderChat(st) {
  let msgs = st.chat || [];
  if (chatFilter === "dialogs") {
    msgs = msgs.filter((c) => c.kind === "talk" || Boolean(c.target));
  } else if (chatFilter === "conflict") {
    msgs = msgs.filter((c) => ["council", "panic", "deception"].includes(c.kind));
  } else if (chatFilter === "selected" && selectedAgentId) {
    const selA = (st.agents || []).find((x) => x.id === selectedAgentId);
    if (selA) msgs = msgs.filter((c) => c.name === selA.name || c.agent_id === selA.id || c.target === selA.name);
  }
  const fKey = `${chatFilter}:${selectedAgentId || ""}`;
  const sig = `${fKey}:${msgs.length}:${msgs.length ? msgs[msgs.length - 1].ts + ":" + msgs[msgs.length - 1].text : ""}`;
  if (sig === lastChatSig) return;
  lastChatSig = sig;

  const box = document.getElementById("chat-feed");
  const jumpBtn = document.getElementById("chat-jump-bottom");
  if (!msgs.length) {
    renderedChatKeys = [];
    renderedChatFilterKey = fKey;
    box.innerHTML = `<div class="chat-empty">${tr("Пока нет реплик по выбранному фильтру. Диалоги жителей появятся здесь автоматически.", "No messages match this filter yet. Resident dialogues will appear here automatically.")}</div>`;
    if (jumpBtn) jumpBtn.classList.add("hidden");
    return;
  }

  const prevScrollTop = box.scrollTop;
  const wasAtBottom = box.scrollHeight - box.scrollTop - box.clientHeight <= 36;
  const keys = msgs.map((m) => `${m.ts}|${m.name}|${m.text}`);

  // Инкрементальная дописка: если фильтр не менялся и начало списка совпадает — только appendChild!
  const canAppend =
    fKey === renderedChatFilterKey &&
    renderedChatKeys.length > 0 &&
    keys.length >= renderedChatKeys.length &&
    renderedChatKeys.every((k, i) => keys[i] === k);

  if (canAppend) {
    const frag = document.createDocumentFragment();
    for (let i = renderedChatKeys.length; i < msgs.length; i++) {
      frag.appendChild(_buildChatNode(msgs[i]));
    }
    box.appendChild(frag);
  } else {
    const frag = document.createDocumentFragment();
    for (const m of msgs) frag.appendChild(_buildChatNode(m));
    box.innerHTML = "";
    box.appendChild(frag);
    if (!wasAtBottom && fKey === renderedChatFilterKey) {
      box.scrollTop = prevScrollTop;
    }
  }
  renderedChatKeys = keys;
  renderedChatFilterKey = fKey;

  if (wasAtBottom) {
    box.scrollTop = box.scrollHeight;
    if (jumpBtn) jumpBtn.classList.add("hidden");
  } else if (jumpBtn) {
    jumpBtn.classList.remove("hidden");
  }
}

const _chatBoxEl = document.getElementById("chat-feed");
const _jumpBtnEl = document.getElementById("chat-jump-bottom");
if (_chatBoxEl && _jumpBtnEl) {
  _chatBoxEl.addEventListener("scroll", () => {
    const atBottom = _chatBoxEl.scrollHeight - _chatBoxEl.scrollTop - _chatBoxEl.clientHeight <= 36;
    if (atBottom) _jumpBtnEl.classList.add("hidden");
  });
  _jumpBtnEl.addEventListener("click", () => {
    _chatBoxEl.scrollTop = _chatBoxEl.scrollHeight;
    _jumpBtnEl.classList.add("hidden");
  });
}

function renderEvents(st) {
  const evs = st.events || [];
  const sig = evs.length ? `${evs.length}:${evs[evs.length - 1].ts}:${evs[evs.length - 1].text}` : "0";
  if (sig === lastEventsSig) return;
  lastEventsSig = sig;

  const box = document.getElementById("events-feed");
  const prevTop = box.scrollTop;
  box.innerHTML = [...evs]
    .reverse()
    .map((e) => `
      <div class="event-row kind-${escapeHtml(e.kind)}">
        <div class="event-meta">${tr("Д", "D")}${e.day} • ${escapeHtml(e.phase)} • <b>${escapeHtml(e.actor)}</b> (${escapeHtml(e.room)})</div>
        <div>${escapeHtml(e.text)}</div>
      </div>
    `)
    .join("");
  if (prevTop > 10) box.scrollTop = prevTop;
}

function populateWhisperSelect(agents) {
  for (const id of ["whisper-agent", "trait-agent"]) {
    const sel = document.getElementById(id);
    if (!sel) continue;
    const sig = agents.map((a) => `${a.id}:${a.name}:${a.role}`).join("|");
    if (sel.dataset.sig === sig) continue;
    const prev = sel.value;
    sel.dataset.sig = sig;
    sel.innerHTML = agents.map((a) => `<option value="${a.id}">${escapeHtml(a.name)} (${escapeHtml(a.role)})</option>`).join("");
    if (prev && agents.some((a) => a.id === prev)) sel.value = prev;
  }
}

function renderInspector() {
  const box = document.getElementById("agent-inspector");
  if (!latestState || !selectedAgentId) return;
  const a = (latestState.agents || []).find((x) => x.id === selectedAgentId);
  if (!a) return;

  const inv = Object.entries(a.inventory || {}).filter(([, v]) => v > 0).map(([k, v]) => `${k}: ${v}`).join(", ") || tr("пусто", "empty");
  const builtSet = new Set(a.built_items || []);
  const builtText = FURN_SLOTS.map(([k, icon, labelRu, labelEn]) => `${icon} ${tr(labelRu, labelEn)}: <b>${builtSet.has(k) ? tr("есть", "yes") : tr("нет", "no")}</b>`).join(" · ");

  const trustLines = Object.entries(a.trust || {})
    .map(([oid, val]) => {
      const other = latestState.agents.find((x) => x.id === oid);
      const col = val >= 20 ? "#86efac" : val <= -20 ? "#fca5a5" : "#cbd5e1";
      return `<div>${escapeHtml(other ? other.name : oid)}: <b style="color:${col}">${val}</b></div>`;
    })
    .join("");

  const notes = (a.memory_notes || []).map((n) => `<div>• ${escapeHtml(n)}</div>`).join("") || `<div class='muted'>${tr("Записей пока нет", "No memory notes yet")}</div>`;
  const moodLines = (a.mood_modifiers || []).slice().reverse().map((m) => {
    const col = m.delta >= 0 ? "#86efac" : "#fca5a5";
    const sign = m.delta >= 0 ? "+" : "";
    return `<div>${escapeHtml(m.label)}: <b style="color:${col}">${sign}${m.delta}</b> <span class="muted">(${tr("Д", "D")}${m.day})</span></div>`;
  }).join("") || `<div class='muted'>${tr("Нет активных модификаторов", "No active modifiers")}</div>`;
  const beliefLines = Object.entries(a.beliefs || {}).map(([oid, txt]) => {
    const other = latestState.agents.find((x) => x.id === oid);
    return `<div><b>${escapeHtml(other ? other.name : oid)}:</b> ${escapeHtml(txt)}</div>`;
  }).join("") || `<div class='muted'>${tr("Убеждения ещё формируются", "Beliefs are still forming")}</div>`;
  const alibiLines = (a.alibi_log || []).slice(-6).reverse().map((al) => `<div>• ${escapeHtml(al)}</div>`).join("") || `<div class='muted'>${tr("Перемещений пока нет", "No movements logged yet")}</div>`;
  const thoughts = (a.recent_thoughts || []).slice().reverse().map((t) => `<div>💭 ${escapeHtml(t)}</div>`).join("") || `<div class='muted'>${tr("Мыслей пока нет", "No thoughts yet")}</div>`;

  box.className = "";
  box.innerHTML = `
    <div class="insp-header">
      <div>
        <div class="insp-name" style="color:${a.color}">${escapeHtml(a.name)}</div>
        <div class="muted">${escapeHtml(a.role)} • ${escapeHtml(a.station_name)}</div>
      </div>
      <span class="insp-trait">${escapeHtml(traitLabel(a.hidden_trait))}</span>
    </div>

    <div class="stat-grid">
      <div class="stat-box">HP: <b>${Math.round(a.hp)}</b></div>
      <div class="stat-box">${tr("Энергия", "Energy")}: <b>${Math.round(a.energy)}%</b></div>
      <div class="stat-box">${tr("Голод", "Hunger")}: <b>${Math.round(a.hunger)}</b></div>
      <div class="stat-box">${tr("Жажда", "Thirst")}: <b>${Math.round(a.thirst)}</b></div>
      <div class="stat-box">${tr("Атака/Защита", "ATK / DEF")}: <b>+${a.weapon_bonus}/+${a.armor_bonus}</b></div>
      <div class="stat-box">${tr("Рецепты", "Recipes")}: <b>${a.unlocked_count || 20}/1000</b></div>
    </div>

    <div class="stat-box" style="margin-bottom:8px">
      <b>${tr("Действие", "Action")}:</b> ${a.activity_icon || ""} ${escapeHtml(a.activity)}<br/>
      <b>${tr("Оружие / Броня", "Weapon / Armor")}:</b> ${escapeHtml(a.equipped_weapon || tr("нет", "none"))} / ${escapeHtml(a.equipped_armor || tr("нет", "none"))}<br/>
      <b>${tr("Личная комната", "Private Room")}:</b> ${builtText}<br/>
      <b>${tr("Рюкзак", "Backpack")}:</b> ${escapeHtml(inv)}<br/>
      <b>${tr("Мобы / Бартер", "Mobs / Barter")}:</b> ⚔ ${a.monsters_killed || 0} / 🤝 ${a.barter_count || 0}<br/><b>${tr("Фокус ИИ", "AI Focus")}:</b> ${escapeHtml(a.strategy_focus || "balanced")} • <b>${tr("Бойкот", "Boycott")}:</b> ${(a.boycott_ids || []).length || tr("нет", "none")}
    </div>

    <div class="section-title">${tr("Доверие", "Trust")}</div>
    <div class="list-box">${trustLines}</div>

    <div class="section-title">${tr("Модификаторы настроения", "Mood Modifiers")}</div>
    <div class="list-box">${moodLines}</div>

    <div class="section-title">${tr("Убеждения о соседях", "Beliefs About Neighbors")}</div>
    <div class="list-box">${beliefLines}</div>

    <div class="section-title">${tr("Журнал алиби", "Alibi Log")}</div>
    <div class="list-box">${alibiLines}</div>

    <div class="section-title">${tr("Последние мысли", "Recent Thoughts")}</div>
    <div class="list-box">${thoughts}</div>

    <div class="section-title">${tr("Заметки памяти", "Memory Notes")}</div>
    <div class="list-box">${notes}</div>
  `;
}

function renderCheckpoints(checkpoints) {
  if (!checkpoints) return;
  const box = document.getElementById("checkpoints-list");
  box.innerHTML = checkpoints
    .map((c) => `
      <div class="cp-item">
        <div>
          <strong>#${c.id}</strong> [${escapeHtml(c.timeline_id)}] ${tr("Д", "D")}${c.day} (${escapeHtml(c.phase)})
          <div class="muted">${escapeHtml(c.label)}</div>
        </div>
        <button class="btn small" data-load-cp="${c.id}">${tr("Загрузить", "Load")}</button>
      </div>
    `)
    .join("");
  box.querySelectorAll("[data-load-cp]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const res = await apiPost("/api/timelines/load", { checkpoint_id: Number(btn.dataset.loadCp) });
      if (res.state) applyState(res.state);
    });
  });
}

function applyState(st) {
  latestState = st;
  syncLangFromState(st);
  renderer.setState(st);
  renderTopbar(st);
  renderObserverCards();
  renderChat(st);
  renderEvents(st);
  populateWhisperSelect(st.agents || []);
  if (st.checkpoints) renderCheckpoints(st.checkpoints);
  if (selectedAgentId) renderInspector();
  renderAnalytics(st);
  renderBeaconAndOutcome(st);
  renderMilestones(st);
  if (window.SoundFX) window.SoundFX.consumeStateEvents(st);
}

function connectWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws`);
  const dot = document.getElementById("ws-dot");
  ws.onopen = () => dot.classList.add("ok");
  ws.onclose = () => {
    dot.classList.remove("ok");
    setTimeout(connectWS, 1500);
  };
  ws.onmessage = (ev) => {
    try {
      applyState(JSON.parse(ev.data));
    } catch (_) {}
  };
}

let lastFrame = performance.now();
function loop(now) {
  const dt = Math.min(0.1, (now - lastFrame) / 1000);
  lastFrame = now;
  renderer.draw(dt);
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);

document.getElementById("btn-pause").addEventListener("click", () => apiPost("/api/control/toggle_pause"));
document.querySelectorAll(".speed-btn").forEach((b) => {
  b.addEventListener("click", () => apiPost("/api/control/speed", { speed: Number(b.dataset.speed), paused: false }));
});
document.getElementById("btn-reset").addEventListener("click", async () => {
  const res = await apiPost("/api/control/reset");
  if (res.state) applyState(res.state);
});
document.getElementById("btn-apply-models").addEventListener("click", async () => {
  const fast_model = document.getElementById("select-fast-model").value;
  const deep_model = document.getElementById("select-deep-model").value;
  await apiPost("/api/models", { fast_model, deep_model });
});

document.getElementById("god-storm").addEventListener("click", () => apiPost("/api/god/storm"));
document.getElementById("god-blackout").addEventListener("click", () => apiPost("/api/god/blackout"));
document.getElementById("god-stranger").addEventListener("click", () => apiPost("/api/god/stranger"));
document.getElementById("god-jam-airlock").addEventListener("click", () => apiPost("/api/god/door", { door_id: "door_airlock_out" }));
document.getElementById("god-leak").addEventListener("click", () => {
  apiPost("/api/god/leak", { room_id: document.getElementById("leak-room").value });
});
document.getElementById("god-airdrop").addEventListener("click", () => {
  apiPost("/api/god/airdrop", {
    poi_id: document.getElementById("airdrop-poi").value,
    kind: document.getElementById("airdrop-kind").value,
  });
});
document.getElementById("god-whisper").addEventListener("click", async () => {
  const text = document.getElementById("whisper-text").value.trim();
  if (!text) return;
  await apiPost("/api/god/whisper", { agent_id: document.getElementById("whisper-agent").value, text });
  document.getElementById("whisper-text").value = "";
});

document.getElementById("btn-stranger-accept").addEventListener("click", () => apiPost("/api/god/stranger/resolve", { accept: true }));
document.getElementById("btn-stranger-reject").addEventListener("click", () => apiPost("/api/god/stranger/resolve", { accept: false }));

document.getElementById("god-probe").addEventListener("click", async () => {
  const q = document.getElementById("probe-question").value.trim();
  const box = document.getElementById("probe-results");
  box.innerHTML = `<div class='muted'>${tr("Опрашиваю всех жителей…", "Probing all residents…")}</div>`;
  const res = await apiPost("/api/god/probe", { question: q });
  box.innerHTML = (res.results || [])
    .map((r) => `<div class="probe-card" style="border-left-color:${r.color}"><b>${escapeHtml(r.name)}</b>: ${escapeHtml(r.answer)}</div>`)
    .join("");
});

document.getElementById("god-chronicle").addEventListener("click", async () => {
  const box = document.getElementById("chronicle-box");
  box.classList.remove("hidden");
  box.textContent = tr("Генерирую хронику ветки…", "Generating branch chronicle…");
  const res = await apiPost("/api/god/chronicle");
  box.textContent = res.chronicle || tr("Нет данных", "No data");
});

document.getElementById("btn-save-cp").addEventListener("click", async () => {
  const label = document.getElementById("fork-label").value.trim() || tr("Ручной сейв", "Manual save");
  const res = await apiPost("/api/timelines/save", { label });
  renderCheckpoints(res.checkpoints);
});
document.getElementById("btn-fork").addEventListener("click", async () => {
  const label = document.getElementById("fork-label").value.trim() || tr("Альтернативная ветка", "Alternate branch");
  const res = await apiPost("/api/timelines/fork", { label });
  renderCheckpoints(res.checkpoints);
});

fetch("/api/state")
  .then((r) => r.json())
  .then((st) => {
    applyState(st);
    connectWS();
  })
  .catch(() => connectWS());


// === Этап 3: Граф доверия и графики ресурсов ===
function renderAnalytics(st) {
  const tab = document.getElementById("tab-analytics");
  if (!tab || !tab.classList.contains("active")) return;
  drawTrustGraph(st);
  drawResourceChart(st);
  drawRumorEcologyChart(st);
}

function drawTrustGraph(st) {
  const c = document.getElementById("trust-graph-canvas");
  if (!c) return;
  const ctx = c.getContext("2d");
  const W = c.width, H = c.height;
  ctx.clearRect(0, 0, W, H);
  const agents = st.agents || [];
  if (!agents.length) return;
  const cx = W / 2, cy = H / 2, R = Math.min(W, H) * 0.35;
  const pos = {};
  agents.forEach((a, i) => {
    const ang = -Math.PI / 2 + (i * Math.PI * 2) / agents.length;
    pos[a.id] = { x: cx + Math.cos(ang) * R, y: cy + Math.sin(ang) * R, a };
  });

  // Рёбра доверия
  for (let i = 0; i < agents.length; i++) {
    for (let j = i + 1; j < agents.length; j++) {
      const a = agents[i], b = agents[j];
      const v1 = (a.trust && a.trust[b.id]) || 0;
      const v2 = (b.trust && b.trust[a.id]) || 0;
      const avg = Math.round((v1 + v2) / 2);
      const p1 = pos[a.id], p2 = pos[b.id];
      ctx.save();
      ctx.strokeStyle = avg >= 15 ? "#22c55e" : avg <= -15 ? "#ef4444" : "rgba(148,163,184,0.35)";
      ctx.lineWidth = Math.max(1, Math.min(4, Math.abs(avg) / 22));
      ctx.beginPath();
      ctx.moveTo(p1.x, p1.y);
      ctx.lineTo(p2.x, p2.y);
      ctx.stroke();
      if (Math.abs(avg) >= 10) {
        ctx.fillStyle = avg >= 15 ? "#86efac" : "#fca5a5";
        ctx.font = "9px Inter, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(String(avg), (p1.x + p2.x) / 2, (p1.y + p2.y) / 2 - 2);
      }
      ctx.restore();
    }
  }

  // Узлы жителей
  for (const a of agents) {
    const p = pos[a.id];
    ctx.save();
    ctx.fillStyle = a.alive ? a.color : "#475569";
    ctx.beginPath();
    ctx.arc(p.x, p.y, 13, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = a.hidden_trait && a.hidden_trait !== "none" ? "#f59e0b" : "#e2e8f0";
    ctx.lineWidth = a.hidden_trait && a.hidden_trait !== "none" ? 2.2 : 1.2;
    ctx.stroke();
    ctx.fillStyle = "#f8fafc";
    ctx.font = "bold 9px Inter, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(a.name, p.x, p.y + 23);
    ctx.restore();
  }
}

function drawResourceChart(st) {
  const c = document.getElementById("resource-chart-canvas");
  if (!c) return;
  const ctx = c.getContext("2d");
  const W = c.width, H = c.height;
  ctx.clearRect(0, 0, W, H);
  const hist = st.resource_history || [];
  if (hist.length < 2) {
    ctx.fillStyle = "#64748b";
    ctx.font = "11px Inter, sans-serif";
    ctx.fillText(tr("Собираем историю ресурсов...", "Collecting resource history..."), 70, H / 2);
    return;
  }
  const padL = 28, padR = 10, padT = 12, padB = 20;
  const pw = W - padL - padR, ph = H - padT - padB;
  const series = [
    ["rations", "#22c55e"],
    ["water", "#38bdf8"],
    ["fuel", "#f59e0b"],
    ["materials", "#e2e8f0"],
    ["goods", "#c084fc"],
  ];
  let maxVal = 10;
  for (const pt of hist) {
    for (const [k] of series) maxVal = Math.max(maxVal, pt[k] || 0);
  }
  // Сетка
  ctx.strokeStyle = "rgba(148,163,184,0.14)";
  ctx.lineWidth = 1;
  for (let g = 0; g <= 4; g++) {
    const y = padT + (ph * g) / 4;
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(W - padR, y);
    ctx.stroke();
    ctx.fillStyle = "#64748b";
    ctx.font = "9px Inter, sans-serif";
    ctx.fillText(String(Math.round(maxVal * (1 - g / 4))), 2, y + 3);
  }
  // Линии
  for (const [key, color] of series) {
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    hist.forEach((pt, i) => {
      const x = padL + (pw * i) / (hist.length - 1);
      const y = padT + ph * (1 - (pt[key] || 0) / maxVal);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
  }
  ctx.fillStyle = "#94a3b8";
  ctx.font = "9px Inter, sans-serif";
  ctx.fillText(`${tr("Д", "D")}${hist[0].day}`, padL, H - 5);
  ctx.fillText(`${tr("Д", "D")}${hist[hist.length - 1].day}`, W - 26, H - 5);
}

function drawRumorEcologyChart(st) {
  const c = document.getElementById("rumor-ecology-canvas");
  const statsEl = document.getElementById("rumor-ecology-stats");
  if (!c) return;
  const ctx = c.getContext("2d");
  const W = c.width, H = c.height;
  ctx.clearRect(0, 0, W, H);
  const eco = st.rumor_ecology;
  if (!eco || !eco.total_retellings) {
    ctx.fillStyle = "#64748b";
    ctx.font = "11px Inter, sans-serif";
    ctx.fillText(tr("Ожидаем пересказы слухов (hop 1+)...", "Waiting for rumor retellings (hop 1+)..."), 48, H / 2);
    if (statsEl) {
      statsEl.textContent = tr("🟢 Спокойная (Null) · 🔴 Стресс · 0 пересказов", "🟢 Calm (Null) · 🔴 Stressed · 0 hops logged");
    }
    return;
  }

  const padL = 30, padR = 14, padT = 14, padB = 22;
  const pw = W - padL - padR, ph = H - padT - padB;
  const tiers = ["abundant", "tight", "critical"];
  const labels = isEnLang() ? ["Abundant", "Tight", "Critical"] : ["Достаток", "Напряг", "Дефицит"];

  // Grid 0%..100%
  ctx.strokeStyle = "rgba(148,163,184,0.14)";
  ctx.lineWidth = 1;
  for (let g = 0; g <= 4; g++) {
    const y = padT + (ph * g) / 4;
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(W - padR, y);
    ctx.stroke();
    ctx.fillStyle = "#64748b";
    ctx.font = "9px Inter, sans-serif";
    ctx.fillText(`${Math.round(100 * (1 - g / 4))}%`, 2, y + 3);
  }

  const xs = tiers.map((_, i) => padL + (pw * i) / (tiers.length - 1));
  labels.forEach((lb, i) => {
    ctx.fillStyle = "#94a3b8";
    ctx.font = "9px Inter, sans-serif";
    ctx.fillText(lb, xs[i] - 16, H - 6);
  });

  function plotCurve(chainKey, color) {
    const pts = [];
    tiers.forEach((t, i) => {
      const bucket = eco.by_scarcity && eco.by_scarcity[t] && eco.by_scarcity[t][chainKey];
      if (bucket && bucket.n > 0 && bucket.avg_fidelity !== null) {
        pts.push({ x: xs[i], y: padT + ph * (1 - bucket.avg_fidelity), val: bucket.avg_fidelity, n: bucket.n });
      }
    });
    if (!pts.length) return;
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    pts.forEach((p, idx) => {
      if (idx === 0) ctx.moveTo(p.x, p.y);
      else ctx.lineTo(p.x, p.y);
    });
    ctx.stroke();
    pts.forEach((p) => {
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(p.x, p.y, 3.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "#e2e8f0";
      ctx.font = "9px Inter, sans-serif";
      ctx.fillText(`${Math.round(p.val * 100)}%`, p.x - 10, p.y - 6);
    });
  }

  plotCurve("calm_chain", "#22c55e");
  plotCurve("stressed_chain", "#ef4444");

  if (statsEl) {
    const cFid = eco.calm_chain_overall && eco.calm_chain_overall.avg_fidelity !== null
      ? `${Math.round(eco.calm_chain_overall.avg_fidelity * 100)}%` : "—";
    const sFid = eco.stressed_chain_overall && eco.stressed_chain_overall.avg_fidelity !== null
      ? `${Math.round(eco.stressed_chain_overall.avg_fidelity * 100)}%` : "—";
    const div = eco.hop3_fidelity_divergence !== null
      ? ` · Δhop3: ${eco.hop3_fidelity_divergence >= 0 ? "+" : ""}${Math.round(eco.hop3_fidelity_divergence * 100)}pp`
      : "";
    statsEl.textContent = isEnLang() ? `🟢 Calm: ${cFid} · 🔴 Stressed: ${sFid} · Hops: ${eco.total_retellings}${div}` : `🟢 Спокойн.: ${cFid} · 🔴 Стресс: ${sFid} · Хопы: ${eco.total_retellings}${div}`;
  }
}


// Клик по Пустоши для сброса аирдропа + смена скрытой черты
const btnAirdropClick = document.getElementById("god-airdrop-click");
if (btnAirdropClick) {
  btnAirdropClick.addEventListener("click", () => {
    renderer.airdropMode = !renderer.airdropMode;
    btnAirdropClick.classList.toggle("danger", renderer.airdropMode);
    btnAirdropClick.textContent = renderer.airdropMode ? tr("❌ Отмена клика", "❌ Cancel Click") : tr("📍 Клик по Пустоши", "📍 Click Wasteland");
  });
}

document.getElementById("world-canvas").addEventListener("click", async (ev) => {
  if (!renderer.airdropMode) return;
  const wpt = renderer.camera.screenToWorld(ev.clientX, ev.clientY);
  const tx = wpt.x / 20.0;
  const ty = wpt.y / 20.0;
  if (tx < 30.5) return;
  const kind = document.getElementById("airdrop-kind").value;
  await apiPost("/api/god/airdrop_xy", { x: tx, y: ty, kind });
  renderer.airdropMode = false;
  if (btnAirdropClick) {
    btnAirdropClick.classList.remove("danger");
    btnAirdropClick.textContent = tr("📍 Клик по Пустоши", "📍 Click Wasteland");
  }
});

const btnSetTrait = document.getElementById("god-set-trait");
if (btnSetTrait) {
  btnSetTrait.addEventListener("click", async () => {
    const agent_id = document.getElementById("trait-agent").value;
    const trait = document.getElementById("trait-value").value;
    if (agent_id) await apiPost("/api/god/set_trait", { agent_id, trait });
  });
}

document.querySelectorAll('.tab[data-tab="analytics"]').forEach((t) => {
  t.addEventListener("click", () => {
    if (latestState) setTimeout(() => renderAnalytics(latestState), 30);
  });
});

let dismissedCouncilKey = "";

function renderBeaconAndOutcome(st) {
  syncLangFromState(st);
  const aEl = document.getElementById("alive-badge");
  if (aEl && Array.isArray(st.agents)) {
    const aliveCnt = st.agents.filter((a) => a.alive && !a.exiled).length;
    const tot = st.agents.length || 6;
    aEl.textContent = `👥 ${aliveCnt}/${tot}`;
    aEl.style.borderColor = aliveCnt < tot ? (aliveCnt <= 3 ? "#ef4444" : "#f59e0b") : "#22c55e";
    aEl.style.color = aliveCnt < tot ? (aliveCnt <= 3 ? "#fca5a5" : "#fde68a") : "#86efac";
  }
  const bEl = document.getElementById("beacon-badge");
  if (bEl && st.beacon) {
    const bw = window.SZ_I18N ? window.SZ_I18N.t("beaconWord") : "Маяк";
    bEl.textContent = `📡 ${bw} ${Math.round(st.beacon.progress || 0)}%`;
    bEl.title = `${tr("Этап", "Stage")} ${(st.beacon.stage_idx || 0) + 1}/3: ${st.beacon.stage_name || ""}`;
  }
  const qEl = document.getElementById("quest-badge");
  if (qEl) {
    const isEn = st.lang === "en";
    const aq = st.active_quest;
    if (aq) {
      const qName = isEn ? (aq.name_en || aq.name) : aq.name;
      const qDesc = isEn ? (aq.desc_en || aq.desc || qName) : (aq.desc || qName);
      const dayPref = isEn ? "D." : "Д.";
      qEl.textContent = `🎯 ${qName} (${aq.progress || 0}/${aq.target} • ${dayPref}${aq.deadline_day})`;
      qEl.title = qDesc;
      qEl.style.borderColor = "#f59e0b";
      qEl.style.color = "#fde68a";
    } else if (Array.isArray(st.quests) && st.quests.length > 0) {
      const doneCnt = st.quests.filter(x => x.status === "completed").length;
      qEl.textContent = isEn ? `🎯 Quests: ${doneCnt}/${st.quests.length}` : `🎯 Квесты: ${doneCnt}/${st.quests.length}`;
      qEl.title = isEn ? "All mandatory bunker quests resolved" : "Все обязательные квесты завершены";
      qEl.style.borderColor = "#22c55e";
      qEl.style.color = "#86efac";
    }
  }
  const projs = st.bunker_projects || {};
  const pEl = document.getElementById("purifier-badge");
  if (pEl && projs.water_purifier) {
    const wp = projs.water_purifier;
    pEl.textContent = wp.completed ? (window.SZ_I18N ? window.SZ_I18N.t("purifierDone") : "💧 Очиститель ✓") : `💧 ${Math.round(wp.progress || 0)}%`;
    pEl.style.borderColor = wp.completed ? "#22c55e" : "#0ea5e9";
    pEl.title = `${wp.name}: ${wp.desc}`;
  }
  const arEl = document.getElementById("armory-badge");
  if (arEl && projs.airlock_armory) {
    const ar = projs.airlock_armory;
    arEl.textContent = ar.completed ? (window.SZ_I18N ? window.SZ_I18N.t("armoryDone") : "🛡️ Арсенал ✓") : `🛡️ ${Math.round(ar.progress || 0)}%`;
    arEl.style.borderColor = ar.completed ? "#22c55e" : "#a855f7";
    arEl.title = `${ar.name}: ${ar.desc}`;
  }
  const cb = document.getElementById("council-banner");
  if (cb) {
    const lc = st.last_council;
    const key = lc ? `${lc.day}|${lc.suspect}|${lc.text}` : "";
    if (lc && (st.council_banner_timer || 0) > 0 && key !== dismissedCouncilKey) {
      cb.classList.remove("hidden");
      const vColor = lc.verdict === "exile" ? "#ef4444" : (lc.verdict === "ban_suit" ? "#f59e0b" : "#22c55e");
      cb.style.borderColor = vColor;
      document.getElementById("council-title").textContent = isEnLang()
        ? `⚖️ BUNKER COUNCIL • Day ${lc.day} • Accused: ${lc.suspect}`
        : `⚖️ СОВЕТ БУНКЕРА • День ${lc.day} • Подсудимый: ${lc.suspect}`;
      document.getElementById("council-reason").textContent = `${tr("Повод", "Reason")}: ${lc.reason || tr("Напряжение в бункере", "Bunker tension")}`;
      const labels = isEnLang()
        ? { exile: "🚫 Exile", ban_suit: "🦺 Ban Suit", acquit: "✅ Acquit" }
        : { exile: "🚫 Изгнать", ban_suit: "🦺 Запрет скаф.", acquit: "✅ Оправдать" };
      const pills = (lc.vote_details || []).map((v) => `<span class="vote-pill ${escapeHtml(v.choice)}">${escapeHtml(v.voter)}: ${labels[v.choice] || v.choice}</span>`).join("");
      document.getElementById("council-votes").innerHTML = pills;
      const vEl = document.getElementById("council-verdict");
      vEl.style.borderLeftColor = vColor;
      vEl.textContent = lc.text || "";
    } else {
      cb.classList.add("hidden");
    }
  }
  const hEl = document.getElementById("hope-badge");
  if (hEl && typeof st.hope === "number") {
    hEl.textContent = `🌟 ${Math.round(st.hope)}%`;
  }
  const dEl = document.getElementById("discontent-badge");
  if (dEl && typeof st.discontent === "number") {
    dEl.textContent = `🔥 ${Math.round(st.discontent)}%`;
    dEl.style.borderColor = st.discontent >= 75 ? "#ef4444" : "#f97316";
    dEl.style.color = st.discontent >= 75 ? "#fca5a5" : "#fdba74";
  }
  const activeLaws = new Set(st.active_laws || []);
  document.querySelectorAll(".law-btn").forEach((btn) => {
    const on = activeLaws.has(btn.dataset.law);
    btn.classList.toggle("success", on);
    btn.classList.toggle("active", on);
  });
  const ob = document.getElementById("outcome-banner");
  if (ob) {
    if (st.game_outcome === "victory") {
      ob.classList.remove("hidden");
      ob.innerHTML = isEnLang()
        ? `<div><strong>🏆 VICTORY! EVACUATION BEACON LAUNCHED!</strong> Rescue signal sent on Day ${st.day}.</div>`
        : `<div><strong>🏆 ПОБЕДА! РАДИОМАЯК ЭВАКУАЦИИ ЗАПУЩЕН!</strong> Сигнал спасения отправлен на День ${st.day}.</div>`;
    } else if (st.game_outcome === "collapse") {
      ob.classList.remove("hidden");
      ob.innerHTML = isEnLang()
        ? `<div><strong>☠️ SECTOR ZERO COLLAPSE</strong> All residents died or were exiled (Day ${st.day}).</div>`
        : `<div><strong>☠️ КОЛЛАПС СЕКТОРА НОЛЬ</strong> Все жители погибли или изгнаны (День ${st.day}).</div>`;
    } else {
      ob.classList.add("hidden");
    }
  }
}

function renderMilestones(st) {
  const box = document.getElementById("milestones-feed");
  if (!box) return;
  const ms = (st.milestones || []).slice().reverse();
  if (!ms.length) {
    box.innerHTML = `<div class='muted'>${tr("Крупных сюжетных вех пока нет.", "No major story milestones yet.")}</div>`;
    return;
  }
  box.innerHTML = ms
    .map((m) => `<div><b>${tr("Д", "D")}${m.day}</b> • ${escapeHtml(m.title)} — <span class="muted">${escapeHtml(m.detail)}</span></div>`)
    .join("");
}

document.querySelectorAll(".chat-filter").forEach((btn) => {
  btn.addEventListener("click", () => {
    chatFilter = btn.dataset.cfilter || "all";
    document.querySelectorAll(".chat-filter").forEach((b) => b.classList.toggle("active", b === btn));
    if (latestState) renderChat(latestState);
  });
});

const btnSound = document.getElementById("btn-sound");
if (btnSound && window.SoundFX) {
  btnSound.addEventListener("click", () => {
    const m = window.SoundFX.toggleMute();
    btnSound.textContent = m ? "🔇" : "🔊";
  });
}

const btnCouncilClose = document.getElementById("btn-council-close");
if (btnCouncilClose) {
  btnCouncilClose.addEventListener("click", () => {
    const lc = latestState && latestState.last_council;
    if (lc) dismissedCouncilKey = `${lc.day}|${lc.suspect}|${lc.text}`;
    const cb = document.getElementById("council-banner");
    if (cb) cb.classList.add("hidden");
  });
}

const btnCouncil = document.getElementById("god-council");
if (btnCouncil) {
  btnCouncil.addEventListener("click", async () => {
    dismissedCouncilKey = "";
    btnCouncil.disabled = true;
    const prevTxt = btnCouncil.textContent;
    btnCouncil.textContent = tr("⚖️ Совет созывается...", "⚖️ Convening council...");
    await apiPost("/api/god/council");
    setTimeout(() => {
      btnCouncil.disabled = false;
      btnCouncil.textContent = prevTxt;
    }, 900);
  });
}

document.querySelectorAll(".law-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const law_id = btn.dataset.law;
    if (law_id) apiPost("/api/god/law", { law_id });
  });
});

let appliedLang = "";

function syncLangFromState(st) {
  if (!window.SZ_I18N || !st || !st.lang) return;
  if (st.lang !== appliedLang) {
    appliedLang = st.lang;
    window.SZ_I18N.applyI18n(st.lang);
    lastChatSig = "";
    lastEventsSig = "";
    loadCatalog();
    if (st.checkpoints) renderCheckpoints(st.checkpoints);
  }
}

const btnLang = document.getElementById("btn-lang");
if (btnLang) {
  btnLang.addEventListener("click", async () => {
    const next = (window.SZ_I18N && window.SZ_I18N.getLang() === "en") ? "ru" : "en";
    appliedLang = next;
    if (window.SZ_I18N) window.SZ_I18N.applyI18n(next);
    await apiPost("/api/lang", { lang: next });
    lastChatSig = "";
    lastEventsSig = "";
    loadCatalog();
    if (latestState) applyState(latestState);
  });
}
