// SECTOR ZERO v9 — Модульный 2D/2.5D Top-Down рендерер (Вариант А: OffscreenCanvas + Camera + ParticleSystem + LightingLayer)
// 52×30 тайлов (TILE=20 => 1040×600), 60 FPS интерполяция человечков, видимый лут и крафт, анти-наложение имён, Pan & Zoom + Мини-карта.

class TextureBank {
  constructor() {
    this.patterns = {};
  }

  _makeTile(w, h, drawFn) {
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const g = c.getContext("2d");
    drawFn(g, w, h);
    return c;
  }

  init(ctx) {
    // 1. Рифлёный стальной пол бункера со швами и заклёпками
    const steel = this._makeTile(40, 40, (g, w, h) => {
      g.fillStyle = "#19212e";
      g.fillRect(0, 0, w, h);
      g.fillStyle = "#1e2838";
      g.fillRect(1, 1, w - 2, h - 2);
      // Рифлёные насечки (diamond plate)
      g.strokeStyle = "rgba(148, 163, 184, 0.08)";
      g.lineWidth = 1;
      for (let y = 5; y < h; y += 10) {
        for (let x = 5; x < w; x += 10) {
          g.beginPath();
          g.moveTo(x - 2, y);
          g.lineTo(x + 2, y - 2);
          g.stroke();
        }
      }
      // Шов плиты
      g.strokeStyle = "rgba(6, 10, 18, 0.55)";
      g.strokeRect(0.5, 0.5, w - 1, h - 1);
      // Заклёпки по углам
      g.fillStyle = "rgba(203, 213, 225, 0.18)";
      for (const [rx, ry] of [[4, 4], [w - 4, 4], [4, h - 4], [w - 4, h - 4]]) {
        g.beginPath();
        g.arc(rx, ry, 1.1, 0, Math.PI * 2);
        g.fill();
      }
    });

    // 2. Потёртый бетон жилых комнат с микротрещинами
    const concrete = this._makeTile(48, 48, (g, w, h) => {
      g.fillStyle = "#1b2029";
      g.fillRect(0, 0, w, h);
      let s = 42;
      const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
      for (let i = 0; i < 65; i++) {
        g.fillStyle = r() > 0.5 ? "rgba(255,255,255,0.025)" : "rgba(0,0,0,0.08)";
        g.fillRect(r() * w, r() * h, 2 + r() * 3, 2 + r() * 3);
      }
      g.strokeStyle = "rgba(5, 8, 14, 0.28)";
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(6, 12);
      g.lineTo(15, 16);
      g.lineTo(22, 14);
      g.stroke();
      g.strokeStyle = "rgba(255,255,255,0.03)";
      g.strokeRect(0.5, 0.5, w - 1, h - 1);
    });

    // 3. Выжженная земля Пустоши с камнями и трещинами
    const dirt = this._makeTile(64, 64, (g, w, h) => {
      g.fillStyle = "#292017";
      g.fillRect(0, 0, w, h);
      let s = 911;
      const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
      for (let i = 0; i < 95; i++) {
        g.fillStyle = r() > 0.45 ? "rgba(180, 140, 95, 0.06)" : "rgba(18, 12, 7, 0.16)";
        g.beginPath();
        g.arc(r() * w, r() * h, 1 + r() * 2.4, 0, Math.PI * 2);
        g.fill();
      }
      g.strokeStyle = "rgba(15, 10, 5, 0.25)";
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(10, 44);
      g.lineTo(24, 38);
      g.lineTo(34, 46);
      g.stroke();
    });

    // 4. Потрескавшийся асфальт (Супермаркет / Конвой)
    const asphalt = this._makeTile(48, 48, (g, w, h) => {
      g.fillStyle = "#23252a";
      g.fillRect(0, 0, w, h);
      let s = 307;
      const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
      for (let i = 0; i < 80; i++) {
        g.fillStyle = r() > 0.5 ? "rgba(255,255,255,0.035)" : "rgba(0,0,0,0.12)";
        g.fillRect(r() * w, r() * h, 1.5, 1.5);
      }
      g.strokeStyle = "rgba(0,0,0,0.35)";
      g.beginPath();
      g.moveTo(4, 24);
      g.lineTo(18, 28);
      g.lineTo(31, 22);
      g.stroke();
    });

    // 5. Индустриальная жёлто-чёрная полоса (Шлюз / Переборка)
    const hazard = this._makeTile(16, 16, (g, w, h) => {
      g.fillStyle = "#18181b";
      g.fillRect(0, 0, w, h);
      g.strokeStyle = "#d97706";
      g.lineWidth = 5;
      g.beginPath();
      g.moveTo(-4, h + 4);
      g.lineTo(w + 4, -4);
      g.moveTo(-4, 4);
      g.lineTo(4, -4);
      g.moveTo(w - 4, h + 4);
      g.lineTo(w + 4, h - 4);
      g.stroke();
    });

    this.patterns.steel = ctx.createPattern(steel, "repeat");
    this.patterns.concrete = ctx.createPattern(concrete, "repeat");
    this.patterns.dirt = ctx.createPattern(dirt, "repeat");
    this.patterns.asphalt = ctx.createPattern(asphalt, "repeat");
    this.patterns.hazard = ctx.createPattern(hazard, "repeat");
  }
}

class CameraController {
  constructor(canvas) {
    this.canvas = canvas;
    this.zoom = 1.0;
    this.targetZoom = 1.0;
    this.ox = 0;
    this.oy = 0;
    this.dragging = false;
    this.lastX = 0;
    this.lastY = 0;
    this._bind();
  }

  _bind() {
    const c = this.canvas;
    c.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const rect = c.getBoundingClientRect();
      const sx = ((ev.clientX - rect.left) * c.width) / rect.width;
      const sy = ((ev.clientY - rect.top) * c.height) / rect.height;
      const wx = (sx - this.ox) / this.zoom;
      const wy = (sy - this.oy) / this.zoom;
      const factor = ev.deltaY < 0 ? 1.14 : 0.88;
      this.zoom = Math.max(0.95, Math.min(2.8, this.zoom * factor));
      this.ox = sx - wx * this.zoom;
      this.oy = sy - wy * this.zoom;
      this.clamp();
    }, { passive: false });

    c.addEventListener("contextmenu", (ev) => ev.preventDefault());
    c.addEventListener("mousedown", (ev) => {
      if (ev.button === 2 || ev.button === 1 || (ev.button === 0 && ev.shiftKey)) {
        this.dragging = true;
        this.lastX = ev.clientX;
        this.lastY = ev.clientY;
        c.style.cursor = "grabbing";
      }
    });
    window.addEventListener("mousemove", (ev) => {
      if (!this.dragging) return;
      const rect = c.getBoundingClientRect();
      const dx = ((ev.clientX - this.lastX) * c.width) / rect.width;
      const dy = ((ev.clientY - this.lastY) * c.height) / rect.height;
      this.lastX = ev.clientX;
      this.lastY = ev.clientY;
      this.ox += dx;
      this.oy += dy;
      this.clamp();
    });
    window.addEventListener("mouseup", () => {
      if (this.dragging) {
        this.dragging = false;
        c.style.cursor = "pointer";
      }
    });
    c.addEventListener("dblclick", () => this.reset());
  }

  reset() {
    this.zoom = 1.0;
    this.ox = 0;
    this.oy = 0;
  }

  clamp() {
    const W = this.canvas.width;
    const H = this.canvas.height;
    if (this.zoom <= 1.001) {
      this.zoom = 1.0;
      this.ox = 0;
      this.oy = 0;
      return;
    }
    const minOx = W - W * this.zoom;
    const minOy = H - H * this.zoom;
    this.ox = Math.max(minOx, Math.min(0, this.ox));
    this.oy = Math.max(minOy, Math.min(0, this.oy));
  }

  screenToWorld(clientX, clientY) {
    const rect = this.canvas.getBoundingClientRect();
    const sx = ((clientX - rect.left) * this.canvas.width) / rect.width;
    const sy = ((clientY - rect.top) * this.canvas.height) / rect.height;
    return {
      x: (sx - this.ox) / this.zoom,
      y: (sy - this.oy) / this.zoom,
    };
  }
}

class ParticleSystem {
  constructor() {
    this.particles = [];
    this.shockwaves = [];
    this.tracers = [];
    this.ash = [];
    for (let i = 0; i < 48; i++) {
      this.ash.push({
        x: 31 + Math.random() * 21,
        y: Math.random() * 30,
        vx: -0.35 - Math.random() * 0.45,
        vy: 0.1 + Math.random() * 0.25,
        r: 0.9 + Math.random() * 1.4,
        a: 0.14 + Math.random() * 0.24,
      });
    }
  }

  spawnSteam(x, y) {
    if (this.particles.length > 180) return;
    this.particles.push({
      kind: "steam", x, y,
      vx: (Math.random() - 0.5) * 6, vy: -10 - Math.random() * 8,
      r: 2 + Math.random() * 2.5, life: 1.4, maxLife: 1.4,
      color: "203, 213, 225",
    });
  }

  spawnSpark(x, y) {
    if (this.particles.length > 180) return;
    const ang = Math.random() * Math.PI * 2;
    const spd = 18 + Math.random() * 26;
    this.particles.push({
      kind: "spark", x, y,
      vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd,
      r: 1.4, life: 0.45, maxLife: 0.45,
      color: "251, 191, 36",
    });
  }

  spawnFootprint(x, y) {
    if (this.particles.length > 180) return;
    this.particles.push({
      kind: "dust", x, y,
      vx: (Math.random() - 0.5) * 4, vy: (Math.random() - 0.5) * 4,
      r: 2.2, life: 1.1, maxLife: 1.1,
      color: "168, 140, 105",
    });
  }

  spawnShockwave(x, y, color = "#f59e0b") {
    this.shockwaves.push({ x, y, r: 6, maxR: 54, life: 0.9, maxLife: 0.9, color });
  }

  spawnTracer(x1, y1, x2, y2) {
    this.tracers.push({ x1, y1, x2, y2, life: 0.22, maxLife: 0.22 });
  }

  updateAndDraw(ctx, st, T, dt) {
    // 1. Дрейфующий пепел в Пустоши
    ctx.save();
    for (const m of this.ash) {
      m.x += m.vx * dt * (st.storm_active ? 3.8 : 1.0);
      m.y += m.vy * dt * (st.storm_active ? 2.4 : 1.0);
      if (m.x < 31.2) m.x = 51.8;
      if (m.y > 29.8) m.y = 0.5;
      ctx.fillStyle = st.storm_active
        ? `rgba(251, 191, 36, ${Math.min(0.85, m.a * 1.9)})`
        : `rgba(214, 211, 209, ${m.a})`;
      ctx.beginPath();
      ctx.arc(m.x * T, m.y * T, m.r, 0, Math.PI * 2);
      ctx.fill();
    }

    // 2. Пар, искры, пылевые следы
    const nextP = [];
    for (const p of this.particles) {
      p.life -= dt;
      if (p.life <= 0) continue;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      const t = p.life / p.maxLife;
      const rr = p.kind === "steam" ? p.r * (1.8 - t * 0.8) : p.r;
      ctx.fillStyle = `rgba(${p.color}, ${(t * (p.kind === "steam" ? 0.24 : 0.75)).toFixed(2)})`;
      ctx.beginPath();
      ctx.arc(p.x, p.y, rr, 0, Math.PI * 2);
      ctx.fill();
      nextP.push(p);
    }
    this.particles = nextP;

    // 3. Ударные волны (аирдроп / бунт)
    const nextSw = [];
    for (const sw of this.shockwaves) {
      sw.life -= dt;
      if (sw.life <= 0) continue;
      const prog = 1 - sw.life / sw.maxLife;
      const curR = sw.r + (sw.maxR - sw.r) * prog;
      ctx.strokeStyle = sw.color;
      ctx.globalAlpha = 1 - prog;
      ctx.lineWidth = 2.5 * (1 - prog * 0.6);
      ctx.beginPath();
      ctx.arc(sw.x, sw.y, curR, 0, Math.PI * 2);
      ctx.stroke();
      nextSw.push(sw);
    }
    ctx.globalAlpha = 1;
    this.shockwaves = nextSw;

    // 4. Трассеры выстрелов
    const nextTr = [];
    for (const tr of this.tracers) {
      tr.life -= dt;
      if (tr.life <= 0) continue;
      ctx.globalAlpha = tr.life / tr.maxLife;
      ctx.strokeStyle = "#fde047";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(tr.x1, tr.y1);
      ctx.lineTo(tr.x2, tr.y2);
      ctx.stroke();
      nextTr.push(tr);
    }
    ctx.globalAlpha = 1;
    ctx.restore();
    this.tracers = nextTr;
  }
}

class LightingLayer {
  constructor(w, h) {
    this.canvas = document.createElement("canvas");
    this.canvas.width = w;
    this.canvas.height = h;
    this.ctx = this.canvas.getContext("2d");
  }

  render(mainCtx, st, map, smoothAgents, W, H, T, animT) {
    if (this.canvas.width !== W || this.canvas.height !== H) {
      this.canvas.width = W;
      this.canvas.height = H;
    }
    const lctx = this.ctx;
    const isBlackout = !st.power_on;
    const isNight = st.phase === "night";

    // 1. Лёгкий дневной/вечерний тинт и освещение комнат (screen)
    if (st.power_on && !isNight) {
      mainCtx.save();
      mainCtx.globalCompositeOperation = "screen";
      for (const r of map.rooms) {
        if (r.zone === "wasteland") continue;
        const cx = ((r.x1 + r.x2 + 1) * 0.5) * T;
        const cy = ((r.y1 + r.y2 + 1) * 0.5) * T;
        const rad = Math.max(r.x2 - r.x1 + 1, r.y2 - r.y1 + 1) * T * 0.62;
        const g = mainCtx.createRadialGradient(cx, cy, 4, cx, cy, rad);
        if (r.id === "medbay") {
          g.addColorStop(0, "rgba(56, 189, 248, 0.16)");
          g.addColorStop(1, "rgba(56, 189, 248, 0)");
        } else if (r.id === "generator") {
          const flk = 0.12 + 0.04 * Math.sin(animT * 7);
          g.addColorStop(0, `rgba(245, 158, 11, ${flk})`);
          g.addColorStop(1, "rgba(245, 158, 11, 0)");
        } else if (r.id === "airlock") {
          const strb = 0.08 + 0.08 * Math.sin(animT * 5);
          g.addColorStop(0, `rgba(251, 146, 60, ${strb})`);
          g.addColorStop(1, "rgba(251, 146, 60, 0)");
        } else {
          g.addColorStop(0, "rgba(254, 243, 199, 0.11)");
          g.addColorStop(1, "rgba(254, 243, 199, 0)");
        }
        mainCtx.fillStyle = g;
        mainCtx.fillRect(r.x1 * T, r.y1 * T, (r.x2 - r.x1 + 1) * T, (r.y2 - r.y1 + 1) * T);
      }
      mainCtx.restore();
    }

    if (st.phase === "evening") {
      mainCtx.fillStyle = "rgba(217, 119, 6, 0.09)";
      mainCtx.fillRect(31 * T, 0, W - 31 * T, H);
    } else if (st.phase === "morning") {
      mainCtx.fillStyle = "rgba(56, 189, 248, 0.05)";
      mainCtx.fillRect(31 * T, 0, W - 31 * T, H);
    }

    // 2. Полноценная карта темноты + направленные конусы фонариков при блэкауте / ночью
    if (!isBlackout && !isNight) return;

    lctx.globalCompositeOperation = "source-over";
    lctx.clearRect(0, 0, W, H);
    lctx.fillStyle = isBlackout ? "rgba(3, 6, 14, 0.84)" : "rgba(7, 12, 26, 0.42)";
    lctx.fillRect(0, 0, isBlackout ? 31 * T : W, H);
    if (isBlackout) {
      lctx.fillStyle = "rgba(5, 9, 20, 0.45)";
      lctx.fillRect(31 * T, 0, W - 31 * T, H);
    }

    // Вырезаем конусы фонариков и мягкие ореолы вокруг жителей
    lctx.globalCompositeOperation = "destination-out";
    for (const a of st.agents || []) {
      if (!a.alive) continue;
      const sp = smoothAgents[a.id] || { x: a.x, y: a.y };
      const ax = (sp.x + 0.5) * T;
      const ay = (sp.y + 0.5) * T;
      const angle = typeof a.facing === "number" ? a.facing : 0;

      const halo = lctx.createRadialGradient(ax, ay, 6, ax, ay, isBlackout ? 50 : 38);
      halo.addColorStop(0, "rgba(0,0,0,0.96)");
      halo.addColorStop(1, "rgba(0,0,0,0)");
      lctx.fillStyle = halo;
      lctx.beginPath();
      lctx.arc(ax, ay, isBlackout ? 50 : 38, 0, Math.PI * 2);
      lctx.fill();

      const coneLen = isBlackout ? 145 : 98;
      const cone = lctx.createRadialGradient(ax, ay, 8, ax, ay, coneLen);
      cone.addColorStop(0, "rgba(0,0,0,0.92)");
      cone.addColorStop(0.65, "rgba(0,0,0,0.55)");
      cone.addColorStop(1, "rgba(0,0,0,0)");
      lctx.fillStyle = cone;
      lctx.beginPath();
      lctx.moveTo(ax, ay);
      lctx.arc(ax, ay, coneLen, angle - 0.44, angle + 0.44);
      lctx.closePath();
      lctx.fill();
    }

    // Аварийный стробоскоп в Шлюзе при блэкауте
    if (isBlackout) {
      const em = lctx.createRadialGradient(28.5 * T, 14.5 * T, 6, 28.5 * T, 14.5 * T, 80);
      em.addColorStop(0, "rgba(0,0,0,0.88)");
      em.addColorStop(1, "rgba(0,0,0,0)");
      lctx.fillStyle = em;
      lctx.beginPath();
      lctx.arc(28.5 * T, 14.5 * T, 80, 0, Math.PI * 2);
      lctx.fill();
    }

    mainCtx.drawImage(this.canvas, 0, 0);

    // Объёмный тёплый луч фонарика поверх темноты (screen)
    mainCtx.save();
    mainCtx.globalCompositeOperation = "screen";
    for (const a of st.agents || []) {
      if (!a.alive) continue;
      const sp = smoothAgents[a.id] || { x: a.x, y: a.y };
      const ax = (sp.x + 0.5) * T;
      const ay = (sp.y + 0.5) * T;
      const angle = typeof a.facing === "number" ? a.facing : 0;
      const coneLen = isBlackout ? 132 : 84;
      const beam = mainCtx.createRadialGradient(ax, ay, 6, ax, ay, coneLen);
      beam.addColorStop(0, isBlackout ? "rgba(253, 224, 71, 0.24)" : "rgba(253, 224, 71, 0.10)");
      beam.addColorStop(1, "rgba(253, 224, 71, 0)");
      mainCtx.fillStyle = beam;
      mainCtx.beginPath();
      mainCtx.moveTo(ax, ay);
      mainCtx.arc(ax, ay, coneLen, angle - 0.38, angle + 0.38);
      mainCtx.closePath();
      mainCtx.fill();
    }
    if (isBlackout) {
      const pulse = 0.16 + 0.14 * Math.sin(animT * 6);
      const rg = mainCtx.createRadialGradient(28.5 * T, 14.5 * T, 4, 28.5 * T, 14.5 * T, 80);
      rg.addColorStop(0, `rgba(239, 68, 68, ${pulse})`);
      rg.addColorStop(1, "rgba(239, 68, 68, 0)");
      mainCtx.fillStyle = rg;
      mainCtx.beginPath();
      mainCtx.arc(28.5 * T, 14.5 * T, 80, 0, Math.PI * 2);
      mainCtx.fill();
    }
    mainCtx.restore();
  }
}

const LOOT_ICONS = {
  wood: "🪵",
  stone: "🪨",
  iron: "⛓️",
  copper: "🟠",
  cloth: "🧵",
  scrap: "🔩",
  electronics: "🔌",
  crystal: "💎",
  rations: "🥫",
  water: "💧",
  fuel: "⛽",
  filters: "🫧",
  antirad: "🧪",
  medkits: "➕",
  blueprint_scrap: "📜",
  goods: "📦",
};

const ROLE_ICONS = {
  "Инженер": "🔧",
  "Сталкер": "🧭",
  "Медик": "⚕️",
  "Хакер": "💻",
  "Интендант": "📋",
  "Охранник": "🛡️",
  "Engineer": "🔧",
  "Stalker": "🧭",
  "Medic": "⚕️",
  "Hacker": "💻",
  "Quartermaster": "📋",
  "Guard": "🛡️",
};

function _isEnCanvas(st) {
  if (st && st.lang) return st.lang === "en";
  return !!(window.SZ_I18N && window.SZ_I18N.getLang() === "en");
}

class SectorZeroRenderer {
  constructor(canvas, onSelectAgent) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onSelectAgent = onSelectAgent;
    this.tile = 20;
    this.state = null;
    this.map = null;
    this.selectedAgentId = null;
    this.animT = 0;
    this.airdropMode = false;
    this.activeFx = [];
    this.lastFxId = 0;
    this.knownDropIds = new Set();
    this.smoothAgents = {};
    this._steamTimer = 0;
    this._sparkTimer = 0;

    this.textures = new TextureBank();
    this.textures.init(this.ctx);
    this.camera = new CameraController(canvas);
    this.particles = new ParticleSystem();
    this.lighting = new LightingLayer(canvas.width, canvas.height);

    this.craters = [
      { x: 34.5, y: 9.0, r: 15 },
      { x: 41.2, y: 9.2, r: 17 },
      { x: 41.4, y: 17.0, r: 16 },
      { x: 32.5, y: 17.2, r: 14 },
      { x: 50.4, y: 16.5, r: 15 },
    ];

    canvas.addEventListener("click", (ev) => this._handleClick(ev));
  }

  setState(state) {
    this.state = state;
    if (state.map) {
      this.map = state.map;
      this.canvas.width = this.map.width * this.tile;
      this.canvas.height = this.map.height * this.tile;
    }
    // Триггерим ударную волну при новом аирдропе
    for (const gd of state.ground_drops || []) {
      if (!this.knownDropIds.has(gd.id)) {
        this.knownDropIds.add(gd.id);
        this.particles.spawnShockwave(gd.x * this.tile, gd.y * this.tile, "#f59e0b");
      }
    }
  }

  setSelected(agentId) {
    this.selectedAgentId = agentId;
  }

  _handleClick(ev) {
    if (this.airdropMode || !this.state || !this.state.agents) return;
    const pt = this.camera.screenToWorld(ev.clientX, ev.clientY);
    let best = null;
    let bestDist = 24;
    for (const a of this.state.agents) {
      const sp = this.smoothAgents[a.id] || { x: a.x, y: a.y };
      const ax = (sp.x + 0.5) * this.tile;
      const ay = (sp.y + 0.5) * this.tile;
      const d = Math.hypot(pt.x - ax, pt.y - ay);
      if (d < bestDist) {
        bestDist = d;
        best = a;
      }
    }
    if (best && this.onSelectAgent) {
      this.selectedAgentId = best.id;
      this.onSelectAgent(best.id);
    }
  }

  _fitText(ctx, text, maxW) {
    if (ctx.measureText(text).width <= maxW) return text;
    let t = text;
    while (t.length > 3 && ctx.measureText(t + "…").width > maxW) t = t.slice(0, -1);
    return t + "…";
  }

  _updateSmoothAgents(st, dt) {
    const T = this.tile;
    for (const a of st.agents || []) {
      let sp = this.smoothAgents[a.id];
      if (!sp) {
        sp = { x: a.x, y: a.y, stepAccum: 0 };
        this.smoothAgents[a.id] = sp;
      }
      const dx = a.x - sp.x;
      const dy = a.y - sp.y;
      const dist = Math.hypot(dx, dy);
      if (dist > 6) {
        sp.x = a.x;
        sp.y = a.y;
      } else {
        const k = Math.min(1, dt * 14);
        sp.x += dx * k;
        sp.y += dy * k;
        if (dist > 0.04) {
          sp.stepAccum += dist;
          if (sp.stepAccum > 0.55 && a.x >= 30.5) {
            sp.stepAccum = 0;
            this.particles.spawnFootprint((sp.x + 0.5) * T, (sp.y + 0.7) * T);
          }
        }
      }
      // Трассеры выстрелов при бое с монстром
      if (a.alive && a.activity && (a.activity.startsWith("Бой:") || a.activity.startsWith("Fighting:")) && Math.random() < dt * 2.5) {
        const mob = (st.monsters || []).find((m) => m.alive && Math.hypot(m.x - a.x, m.y - a.y) < 4.5);
        if (mob) {
          this.particles.spawnTracer((sp.x + 0.5) * T, (sp.y + 0.4) * T, mob.x * T, mob.y * T);
        }
      }
    }
  }

  draw(dt = 0.033) {
    this.animT += dt;
    const ctx = this.ctx;
    const st = this.state;
    const map = this.map;
    if (!st || !map) return;

    const T = this.tile;
    const W = map.width * T;
    const H = map.height * T;

    this._updateSmoothAgents(st, dt);

    // Периодические частицы пара и искр
    this._steamTimer += dt;
    if (this._steamTimer >= 0.45 && st.power_on) {
      this._steamTimer = 0;
      this.particles.spawnSteam(4.8 * T, 13.5 * T);
      this.particles.spawnSteam(13.2 * T, 10.6 * T);
    }
    this._sparkTimer += dt;
    if (this._sparkTimer >= 0.35 && (st.generator_integrity < 75 || !st.power_on)) {
      this._sparkTimer = 0;
      this.particles.spawnSpark(5.5 * T, 15.0 * T);
    }

    ctx.fillStyle = "#0b0f17";
    ctx.fillRect(0, 0, W, H);

    // === Применяем камеру Pan & Zoom ===
    ctx.save();
    ctx.translate(this.camera.ox, this.camera.oy);
    ctx.scale(this.camera.zoom, this.camera.zoom);

    // 1. Процедурные текстуры пола (Бункер + Пустошь)
    ctx.fillStyle = this.textures.patterns.steel || "#18202c";
    ctx.fillRect(0, 0, 31 * T, H);
    ctx.fillStyle = this.textures.patterns.dirt || "#282017";
    ctx.fillRect(31 * T, 0, W - 31 * T, H);

    // Кратеры Пустоши
    for (const c of this.craters) {
      const cg = ctx.createRadialGradient(c.x * T, c.y * T, 2, c.x * T, c.y * T, c.r);
      cg.addColorStop(0, "rgba(10, 7, 4, 0.45)");
      cg.addColorStop(0.75, "rgba(25, 18, 12, 0.25)");
      cg.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = cg;
      ctx.beginPath();
      ctx.arc(c.x * T, c.y * T, c.r, 0, Math.PI * 2);
      ctx.fill();
    }

    const agentsById = {};
    for (const a of st.agents) agentsById[a.id] = a;

    // 2. Комнаты с текстурами, 2.5D-пропсами, видимым лутом и скрафченными предметами
    for (const r of map.rooms) {
      this._drawRoom(ctx, r, st, agentsById, T);
    }

    // 3. Объёмные 2.5D стены с передней гранью и контактной тенью
    this._draw25DWalls(ctx, map, T);

    // 4. Индустриальная переборка между Бункером и Пустошью
    ctx.fillStyle = this.textures.patterns.hazard || "#d97706";
    ctx.fillRect(31 * T - 3, 18, 6, H - 22);
    ctx.strokeStyle = "#090d14";
    ctx.lineWidth = 1;
    ctx.strokeRect(31 * T - 3, 18, 6, H - 22);

    // 5. Двери
    this._drawDoors(ctx, st, agentsById, T);

    // 6. Тела погибших и аирдропы на земле
    this._drawCorpsesAndDrops(ctx, st, T);

    // 7. Монстры Пустоши
    for (const m of st.monsters || []) {
      if (m.alive) this._drawMonster(ctx, m, T);
    }

    // 8. Траектория выбранного жителя
    const sel = st.agents.find((a) => a.id === this.selectedAgentId);
    if (sel && sel.alive && sel.path && sel.path.length > 0) {
      const sp = this.smoothAgents[sel.id] || { x: sel.x, y: sel.y };
      ctx.save();
      ctx.strokeStyle = sel.color;
      ctx.globalAlpha = 0.78;
      ctx.lineWidth = 2;
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo((sp.x + 0.5) * T, (sp.y + 0.5) * T);
      for (const pt of sel.path) ctx.lineTo((pt[0] + 0.5) * T, (pt[1] + 0.5) * T);
      ctx.stroke();
      const last = sel.path[sel.path.length - 1];
      ctx.setLineDash([]);
      ctx.beginPath();
      ctx.arc((last[0] + 0.5) * T, (last[1] + 0.5) * T, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = sel.color;
      ctx.fill();
      ctx.restore();
    }

    // 9. Человечки (детализированные спрайты сверху/3/4)
    for (const a of st.agents) {
      this._drawHumanoidAgent(ctx, a, T);
    }

    // 10. Умные бейджи имён с анти-наложением (Collision Avoidance)
    this._drawSmartNameplates(ctx, st, T);

    // 11. Радиомаяк эвакуации
    this._drawBeacon(ctx, st, T);

    // 12. Буря и система частиц
    if (st.storm_active) {
      ctx.fillStyle = "rgba(180, 105, 18, 0.16)";
      ctx.fillRect(31 * T, 0, W - 31 * T, H);
      ctx.strokeStyle = "rgba(251, 191, 36, 0.30)";
      ctx.lineWidth = 1.2;
      for (let i = 0; i < 28; i++) {
        const sx = 31 * T + ((i * 73 + this.animT * 290) % (W - 31 * T));
        const sy = (i * 47 + this.animT * 105) % H;
        ctx.beginPath();
        ctx.moveTo(sx, sy);
        ctx.lineTo(sx + 30, sy + 11);
        ctx.stroke();
      }
    }
    this.particles.updateAndDraw(ctx, st, T, dt);

    // 13. Полноценный слой освещения (лампы + неон + стробоскоп + фонарики)
    this.lighting.render(ctx, st, map, this.smoothAgents, W, H, T, this.animT);

    // 14. Всплывающие FX-теги
    this._drawFloatingFx(ctx, st, T, dt);

    // 15. Подсказка режима аирдропа
    if (this.airdropMode) {
      ctx.save();
      ctx.strokeStyle = "#f59e0b";
      ctx.lineWidth = 2.5;
      ctx.setLineDash([7, 5]);
      ctx.strokeRect(31 * T + 4, 22, W - 31 * T - 10, H - 28);
      ctx.restore();
    }

    ctx.restore(); // Конец трансформации камеры

    // 16. Кинематографичная виньетка (поверх экрана)
    const vig = ctx.createRadialGradient(W * 0.5, H * 0.5, Math.min(W, H) * 0.4, W * 0.5, H * 0.5, Math.max(W, H) * 0.68);
    vig.addColorStop(0, "rgba(0,0,0,0)");
    vig.addColorStop(1, "rgba(2, 6, 15, 0.36)");
    ctx.fillStyle = vig;
    ctx.fillRect(0, 0, W, H);

    // 17. Заголовки зон и подсказка камеры
    ctx.fillStyle = "rgba(9, 13, 22, 0.78)";
    ctx.fillRect(14, 3, 415, 16);
    ctx.fillRect(32 * T, 3, 330, 16);
    const isEn = _isEnCanvas(st);
    ctx.fillStyle = "#cbd5e1";
    ctx.font = "bold 10.5px Inter, system-ui, sans-serif";
    ctx.fillText(
      isEn
        ? "UNDERGROUND BUNKER • COMPARTMENTS, CRAFT, BARTER & BEACON"
        : "ПОДЗЕМНЫЙ БУНКЕР • ОТСЕКИ, КРАФТ, БАРТЕР И РАДИОМАЯК",
      20, 14
    );
    ctx.fillStyle = "#f59e0b";
    ctx.fillText(
      isEn
        ? "RADIOACTIVE WASTELAND • LOOT, VEINS & MONSTERS"
        : "РАДИОАКТИВНАЯ ПУСТОШЬ • ЛУТ, ЖИЛЫ И МОНСТРЫ",
      32 * T + 6, 14
    );

    if (this.airdropMode) {
      ctx.fillStyle = "rgba(245, 158, 11, 0.95)";
      ctx.font = "bold 12px Inter, sans-serif";
      ctx.fillText(
        isEn
          ? "🎯 AIRDROP MODE: click anywhere in the Wasteland"
          : "🎯 РЕЖИМ АИРДРОПА: кликните по любой точке Пустоши",
        32 * T + 6, H - 12
      );
    }

    // 18. Мини-карта в правом нижнем углу
    this._drawMinimap(ctx, st, W, H, T);
  }

  _draw25DWalls(ctx, map, T) {
    const tiles = map.tiles;
    const h = map.height;
    const w = map.width;
    // Контактная тень от стен на пол снизу
    ctx.fillStyle = "rgba(0, 0, 0, 0.34)";
    for (let y = 0; y < h - 1; y++) {
      for (let x = 0; x < w; x++) {
        if (tiles[y][x] === 1 && tiles[y + 1][x] !== 1) {
          ctx.fillRect(x * T, (y + 1) * T, T, 7);
        }
      }
    }
    // Тело стены: верхняя крышка + 8px передняя грань (2.5D глубина)
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        if (tiles[y][x] !== 1) continue;
        const px = x * T;
        const py = y * T;
        const isBunker = x < 31;
        const southOpen = y + 1 < h && tiles[y + 1][x] !== 1;
        // Верхняя грань
        ctx.fillStyle = isBunker ? "#283447" : "#3a3128";
        ctx.fillRect(px, py, T, southOpen ? T - 8 : T);
        // Светлая фаска сверху
        ctx.fillStyle = isBunker ? "#3b4c66" : "#4e4337";
        ctx.fillRect(px, py, T, 2);
        // Объёмная передняя 2.5D-грань 8px
        if (southOpen) {
          ctx.fillStyle = isBunker ? "#161e2b" : "#251e18";
          ctx.fillRect(px, py + T - 8, T, 8);
          ctx.fillStyle = isBunker ? "rgba(148,163,184,0.16)" : "rgba(214,180,140,0.12)";
          ctx.fillRect(px, py + T - 8, T, 1.5);
        }
      }
    }
  }

  _drawRoom(ctx, r, st, agentsById, T) {
    const rx = r.x1 * T;
    const ry = r.y1 * T;
    const rw = (r.x2 - r.x1 + 1) * T;
    const rh = (r.y2 - r.y1 + 1) * T;

    // Выбор процедурного паттерна пола по типу зоны
    if (r.owner_id) {
      ctx.fillStyle = this.textures.patterns.concrete || "#1b2029";
    } else if (r.id === "poi_market" || r.id === "poi_convoy") {
      ctx.fillStyle = this.textures.patterns.asphalt || "#23252a";
    } else if (r.zone === "wasteland") {
      ctx.fillStyle = this.textures.patterns.dirt || "#292017";
    } else {
      ctx.fillStyle = this.textures.patterns.steel || "#19212e";
    }
    ctx.fillRect(rx, ry, rw, rh);

    // Цветовая тонировка комнаты
    ctx.fillStyle = r.color;
    ctx.globalAlpha = r.zone === "wasteland" ? 0.34 : 0.42;
    ctx.fillRect(rx, ry, rw, rh);
    ctx.globalAlpha = 1.0;

    // Внутренний периметр (ambient occlusion)
    let border = "rgba(148,163,184,0.32)";
    if (r.zone === "airlock") border = "#f59e0b";
    else if (r.zone === "wasteland") border = "rgba(245,158,11,0.45)";
    else if (r.owner_id && agentsById[r.owner_id]) border = agentsById[r.owner_id].color + "99";
    ctx.strokeStyle = border;
    ctx.lineWidth = r.zone === "airlock" ? 2.2 : 1.3;
    ctx.strokeRect(rx + 0.5, ry + 0.5, rw - 1, rh - 1);

    // Радиационная утечка
    if (st.room_leaks && st.room_leaks[r.id]) {
      const pulse = 0.14 + 0.1 * Math.sin(this.animT * 5);
      ctx.fillStyle = `rgba(132, 204, 22, ${pulse})`;
      ctx.fillRect(rx, ry, rw, rh);
    }

    // Уникальные пропсы комнат
    if (r.owner_id && agentsById[r.owner_id]) {
      this._drawPrivateRoomProps(ctx, agentsById[r.owner_id], rx, ry, rw, rh);
    } else if (r.id === "generator") {
      this._drawGeneratorProps(ctx, st, rx, ry, rw, rh);
    } else if (r.id === "common") {
      this._drawCommonProps(ctx, st, rx, ry, rw, rh);
    } else if (r.id === "medbay") {
      this._drawMedbayProps(ctx, rx, ry, rw, rh);
    } else if (r.id === "airlock") {
      this._drawAirlockProps(ctx, st, rx, ry, rw, rh);
    } else if (r.zone === "wasteland") {
      this._drawWastelandPoiProps(ctx, r, st, rx, ry, rw, rh);
    }

    // Аккуратная плашка названия комнаты
    ctx.font = "bold 9.5px Inter, system-ui, sans-serif";
    const maxW = r.zone === "wasteland" ? rw - 46 : rw - 10;
    const shortName = r.id === "airlock" ? (_isEnCanvas(st) ? "Airlock" : "Шлюз") : this._fitText(ctx, r.name, maxW);
    const boxW = Math.min(rw - 6, ctx.measureText(shortName).width + 10);
    ctx.fillStyle = "rgba(8, 12, 20, 0.84)";
    ctx.fillRect(rx + 3, ry + 3, boxW, 14);
    ctx.fillStyle = r.owner_id && agentsById[r.owner_id] ? agentsById[r.owner_id].color : "#e2e8f0";
    ctx.fillText(shortName, rx + 7, ry + 13);

    if (r.zone === "wasteland") {
      ctx.fillStyle = "#a3e635";
      ctx.font = "bold 9px Inter, sans-serif";
      ctx.fillText(`☢${r.rad_per_10s}`, rx + rw - 36, ry + 13);
    }
  }

  _drawPrivateRoomProps(ctx, agent, rx, ry, rw, rh) {
    const built = new Set(agent.built_items || []);
    const isEn = _isEnCanvas(this.state);
    const slots = [
      { key: "bed", x: rx + 8, y: ry + 22, w: 48, h: 30, label: isEn ? "Bed" : "Кровать" },
      { key: "workbench", x: rx + rw - 56, y: ry + 22, w: 48, h: 28, label: isEn ? "Bench" : "Верстак" },
      { key: "locker", x: rx + 8, y: ry + rh - 38, w: 36, h: 30, label: isEn ? "Locker" : "Шкаф" },
      { key: "station", x: rx + rw - 58, y: ry + rh - 40, w: 50, h: 32, label: isEn ? "Station" : "Станок" },
    ];

    for (const s of slots) {
      if (!built.has(s.key)) {
        ctx.save();
        ctx.strokeStyle = "rgba(148,163,184,0.22)";
        ctx.setLineDash([3, 3]);
        ctx.strokeRect(s.x, s.y, s.w, s.h);
        ctx.fillStyle = "rgba(148,163,184,0.34)";
        ctx.font = "8px Inter, sans-serif";
        ctx.fillText(s.label, s.x + 4, s.y + s.h / 2 + 3);
        ctx.restore();
        continue;
      }

      // Контактная тень под мебелью
      ctx.fillStyle = "rgba(0,0,0,0.36)";
      ctx.fillRect(s.x + 3, s.y + 4, s.w, s.h);

      if (s.key === "bed") {
        // Реалистичная кровать: деревянный каркас, изголовье, подушка, одеяло цвета жителя
        ctx.fillStyle = "#5c3d28";
        ctx.fillRect(s.x, s.y, s.w, s.h);
        ctx.fillStyle = "#785035";
        ctx.fillRect(s.x, s.y, 5, s.h); // изголовье
        ctx.fillStyle = "#f1f5f9";
        ctx.fillRect(s.x + 7, s.y + 4, 10, s.h - 8); // подушка
        ctx.fillStyle = agent.color;
        ctx.fillRect(s.x + 18, s.y + 3, s.w - 21, s.h - 6); // одеяло
        ctx.fillStyle = "rgba(255,255,255,0.22)";
        ctx.fillRect(s.x + 18, s.y + 3, 4, s.h - 6); // отворот одеяла
        ctx.strokeStyle = "#1e293b";
        ctx.strokeRect(s.x, s.y, s.w, s.h);
      } else if (s.key === "workbench") {
        // Верстак с синим чертежом, тисками и инструментом
        ctx.fillStyle = "#7c5230";
        ctx.fillRect(s.x, s.y, s.w, s.h);
        ctx.fillStyle = "#9a683e";
        ctx.fillRect(s.x + 2, s.y + 2, s.w - 4, 5);
        ctx.fillStyle = "#0284c7";
        ctx.fillRect(s.x + 5, s.y + 8, 17, 13); // чертёж
        ctx.strokeStyle = "rgba(255,255,255,0.65)";
        ctx.strokeRect(s.x + 7, s.y + 10, 13, 9);
        ctx.fillStyle = "#cbd5e1";
        ctx.fillRect(s.x + 27, s.y + 9, 14, 4); // ключ
        ctx.fillStyle = "#475569";
        ctx.fillRect(s.x + 33, s.y + 17, 10, 8); // тиски
        ctx.strokeStyle = "#1e293b";
        ctx.strokeRect(s.x, s.y, s.w, s.h);
      } else if (s.key === "locker") {
        // Бронированный шкафчик с замком и решёткой вентиляции
        ctx.fillStyle = "#334155";
        ctx.fillRect(s.x, s.y, s.w, s.h);
        ctx.fillStyle = "#475569";
        ctx.fillRect(s.x + 3, s.y + 3, s.w - 6, s.h - 6);
        ctx.fillStyle = "#1e293b";
        ctx.fillRect(s.x + 6, s.y + 6, 12, 2);
        ctx.fillRect(s.x + 6, s.y + 10, 12, 2);
        ctx.fillStyle = "#22c55e";
        ctx.fillRect(s.x + s.w - 9, s.y + 6, 4, 5);
        ctx.strokeStyle = "#0f172a";
        ctx.strokeRect(s.x, s.y, s.w, s.h);
      } else if (s.key === "station") {
        // Уникальный станок роли с экраном и рабочим индикатором
        ctx.fillStyle = "#1e293b";
        ctx.fillRect(s.x, s.y, s.w, s.h);
        ctx.fillStyle = agent.color;
        ctx.globalAlpha = 0.28;
        ctx.fillRect(s.x + 3, s.y + 3, s.w - 6, s.h - 6);
        ctx.globalAlpha = 1;
        ctx.fillStyle = "#0f172a";
        ctx.fillRect(s.x + 6, s.y + 6, 20, 12);
        ctx.fillStyle = "#38bdf8";
        ctx.fillRect(s.x + 8, s.y + 8, 16, 8);
        const led = Math.sin(this.animT * 5) > 0 ? "#22c55e" : "#f59e0b";
        ctx.fillStyle = led;
        ctx.beginPath();
        ctx.arc(s.x + s.w - 10, s.y + 10, 3, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = agent.color;
        ctx.strokeRect(s.x, s.y, s.w, s.h);
      }
    }

    // Отображение скрафченных предметов жителя прямо на полу/полке в комнате!
    const bag = agent.crafted_bag || [];
    if (bag.length > 0) {
      const show = bag.slice(-4);
      const sx = rx + 50;
      const sy = ry + rh - 24;
      ctx.fillStyle = "rgba(15, 23, 42, 0.78)";
      ctx.fillRect(sx - 4, sy - 11, show.length * 16 + 6, 16);
      ctx.strokeStyle = "rgba(56, 189, 248, 0.35)";
      ctx.strokeRect(sx - 4, sy - 11, show.length * 16 + 6, 16);
      ctx.font = "11px sans-serif";
      show.forEach((item, idx) => {
        const lower = String(item).toLowerCase();
        let ic = "📦";
        if (lower.includes("меч") || lower.includes("копь") || lower.includes("пистол") || lower.includes("нож") || lower.includes("blade") || lower.includes("spear") || lower.includes("pistol") || lower.includes("knife") || lower.includes("baton") || lower.includes("club")) ic = "⚔️";
        else if (lower.includes("брон") || lower.includes("щит") || lower.includes("шлем") || lower.includes("armor") || lower.includes("shield") || lower.includes("helmet") || lower.includes("vest")) ic = "🛡️";
        else if (lower.includes("аптеч") || lower.includes("антирад") || lower.includes("стим") || lower.includes("medkit") || lower.includes("rad") || lower.includes("stim") || lower.includes("serum")) ic = "🧪";
        else if (lower.includes("плата") || lower.includes("датчик") || lower.includes("чип") || lower.includes("board") || lower.includes("sensor") || lower.includes("chip") || lower.includes("relay")) ic = "🔌";
        else if (lower.includes("скаф") || lower.includes("фильтр") || lower.includes("suit") || lower.includes("filter") || lower.includes("visor") || lower.includes("seal")) ic = "🧰";
        else if (lower.includes("кристал") || lower.includes("ядро") || lower.includes("crystal") || lower.includes("core") || lower.includes("relic")) ic = "💎";
        ctx.fillText(ic, sx + idx * 16, sy + 1);
      });
    }
  }

  _drawGeneratorProps(ctx, st, rx, ry, rw, rh) {
    // Трубы вдоль левой стены
    ctx.fillStyle = "#334155";
    ctx.fillRect(rx + 8, ry + 24, 10, rh - 36);
    ctx.fillStyle = "#475569";
    ctx.fillRect(rx + 10, ry + 24, 3, rh - 36);

    // Вращающаяся турбина и пульсирующее ядро реактора
    const cx = rx + rw * 0.56;
    const cy = ry + rh * 0.52;
    ctx.fillStyle = "rgba(0,0,0,0.45)";
    ctx.beginPath();
    ctx.arc(cx + 3, cy + 4, 28, 0, Math.PI * 2);
    ctx.fill();

    ctx.fillStyle = "#1e293b";
    ctx.beginPath();
    ctx.arc(cx, cy, 28, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = st.power_on ? "#f59e0b" : "#ef4444";
    ctx.lineWidth = 2.5;
    ctx.stroke();

    // Лопасти турбины
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(st.power_on ? this.animT * 2.8 : 0.4);
    ctx.strokeStyle = "#94a3b8";
    ctx.lineWidth = 3.5;
    for (let i = 0; i < 4; i++) {
      ctx.rotate(Math.PI / 2);
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(19, 0);
      ctx.stroke();
    }
    ctx.restore();

    // Ядро
    const glow = st.power_on ? (0.65 + 0.35 * Math.sin(this.animT * 6)) : 0.2;
    ctx.fillStyle = st.power_on ? `rgba(56, 189, 248, ${glow})` : "rgba(239, 68, 68, 0.55)";
    ctx.beginPath();
    ctx.arc(cx, cy, 9, 0, Math.PI * 2);
    ctx.fill();

    // Шкала целостности генератора
    ctx.fillStyle = "#0f172a";
    ctx.fillRect(rx + 16, ry + rh - 18, rw - 32, 7);
    const pct = Math.max(0, Math.min(1, (st.generator_integrity || 0) / 100));
    ctx.fillStyle = pct > 0.5 ? "#22c55e" : pct > 0.25 ? "#f59e0b" : "#ef4444";
    ctx.fillRect(rx + 16, ry + rh - 18, (rw - 32) * pct, 7);
  }

  _drawCommonProps(ctx, st, rx, ry, rw, rh) {
    // Стол переговоров в центре Общего зала
    const tx = rx + rw * 0.36;
    const ty = ry + rh * 0.48;
    ctx.fillStyle = "rgba(0,0,0,0.35)";
    ctx.beginPath();
    ctx.ellipse(tx + 3, ty + 4, 46, 22, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#334155";
    ctx.beginPath();
    ctx.ellipse(tx, ty, 46, 22, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "#64748b";
    ctx.lineWidth = 2;
    ctx.stroke();
    // Стулья вокруг стола
    ctx.fillStyle = "#475569";
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2;
      ctx.beginPath();
      ctx.arc(tx + Math.cos(a) * 53, ty + Math.sin(a) * 29, 5, 0, Math.PI * 2);
      ctx.fill();
    }

    // Раздатчик пайков и воды сверху
    const dx = rx + rw - 66;
    const dy = ry + 22;
    ctx.fillStyle = "#1e293b";
    ctx.fillRect(dx, dy, 54, 24);
    ctx.strokeStyle = st.poisoned_dispenser ? "#84cc16" : "#38bdf8";
    ctx.lineWidth = 1.6;
    ctx.strokeRect(dx, dy, 54, 24);
    ctx.font = "11px sans-serif";
    ctx.fillText("🥫💧", dx + 11, dy + 16);

    // Токсичное облако если раздатчик отравлен саботажником (SS13)
    if (st.poisoned_dispenser) {
      const p = 0.5 + 0.5 * Math.sin(this.animT * 6);
      ctx.fillStyle = `rgba(132, 204, 22, ${0.25 + p * 0.25})`;
      ctx.beginPath();
      ctx.arc(dx + 27, dy + 12, 16 + p * 5, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  _drawMedbayProps(ctx, rx, ry, rw, rh) {
    // Медицинский крест на полу
    const cx = rx + rw * 0.5;
    const cy = ry + rh * 0.52;
    ctx.fillStyle = "rgba(34, 197, 94, 0.14)";
    ctx.fillRect(cx - 18, cy - 5, 36, 10);
    ctx.fillRect(cx - 5, cy - 18, 10, 36);

    // Две крио/мед-капсулы
    for (const oy of [26, rh - 52]) {
      ctx.fillStyle = "#1e293b";
      ctx.fillRect(rx + 10, ry + oy, rw - 20, 22);
      ctx.fillStyle = "rgba(56, 189, 248, 0.26)";
      ctx.fillRect(rx + 14, ry + oy + 4, rw - 28, 14);
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 1.2;
      ctx.strokeRect(rx + 10, ry + oy, rw - 20, 22);
    }

    // Анимированный монитор ЭКГ
    const mx = rx + 12;
    const my = ry + rh * 0.5 - 10;
    ctx.fillStyle = "#090d16";
    ctx.fillRect(mx, my, rw - 24, 18);
    ctx.strokeStyle = "#22c55e";
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    for (let i = 0; i < rw - 28; i += 3) {
      const phase = ((i * 0.25 + this.animT * 6) % 8);
      const spike = phase > 3.5 && phase < 4.5 ? -6 : phase >= 4.5 && phase < 5.2 ? 4 : 0;
      const py = my + 9 + spike;
      if (i === 0) ctx.moveTo(mx + 2 + i, py);
      else ctx.lineTo(mx + 2 + i, py);
    }
    ctx.stroke();
  }

  _drawAirlockProps(ctx, st, rx, ry, rw, rh) {
    // Стойка с висящими скафандрами + шкалы прочности
    const suits = st.suits || [];
    suits.forEach((s, idx) => {
      const sx = rx + 12;
      const sy = ry + 26 + idx * 32;
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(sx, sy, rw - 24, 24);
      ctx.strokeStyle = s.owner_id ? "#475569" : "#f59e0b";
      ctx.strokeRect(sx, sy, rw - 24, 24);
      if (!s.owner_id && s.in_bunker) {
        // Силуэт висящего скафандра
        ctx.fillStyle = "#eab308";
        ctx.beginPath();
        ctx.arc(sx + 12, sy + 10, 5, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#38bdf8";
        ctx.fillRect(sx + 9, sy + 8, 6, 3);
        ctx.fillStyle = "#ca8a04";
        ctx.fillRect(sx + 7, sy + 14, 10, 7);
      } else {
        ctx.fillStyle = "#64748b";
        ctx.font = "8px Inter, sans-serif";
        ctx.fillText(_isEnCanvas(st) ? "OUT" : "ВЗЯТ", sx + 4, sy + 15);
      }
      // Полоска прочности скафандра
      const pct = Math.max(0, Math.min(1, (s.integrity || 0) / 100));
      ctx.fillStyle = "#1e293b";
      ctx.fillRect(sx + 24, sy + 9, rw - 54, 6);
      ctx.fillStyle = pct > 0.6 ? "#22c55e" : pct > 0.3 ? "#f59e0b" : "#ef4444";
      ctx.fillRect(sx + 24, sy + 9, (rw - 54) * pct, 6);
    });
  }

  _drawWastelandPoiProps(ctx, r, st, rx, ry, rw, rh) {
    // Уникальные декорации локации Пустоши
    if (r.id === "poi_forest") {
      // Деревья в Роще
      for (const [ox, oy] of [[24, 34], [rw - 30, 38], [32, rh - 36], [rw - 28, rh - 34]]) {
        ctx.fillStyle = "rgba(0,0,0,0.35)";
        ctx.beginPath();
        ctx.arc(rx + ox + 3, ry + oy + 4, 13, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#14532d";
        ctx.beginPath();
        ctx.arc(rx + ox, ry + oy, 13, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#166534";
        ctx.beginPath();
        ctx.arc(rx + ox - 3, ry + oy - 3, 8, 0, Math.PI * 2);
        ctx.fill();
      }
    } else if (r.id === "poi_quarry") {
      // Валуны в Карьере
      for (const [ox, oy, rad] of [[28, 38, 12], [rw - 34, 42, 14], [rw * 0.5, rh - 34, 11]]) {
        ctx.fillStyle = "#475569";
        ctx.beginPath();
        ctx.arc(rx + ox, ry + oy, rad, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#64748b";
        ctx.beginPath();
        ctx.arc(rx + ox - 3, ry + oy - 3, rad * 0.55, 0, Math.PI * 2);
        ctx.fill();
      }
    } else if (r.id === "poi_iron_vein") {
      // Рудные жилы с металлическим блеском
      for (const [ox, oy] of [[30, 40], [rw - 34, 46], [42, rh - 34]]) {
        ctx.fillStyle = "#334155";
        ctx.fillRect(rx + ox - 10, ry + oy - 7, 20, 14);
        ctx.fillStyle = "#94a3b8";
        ctx.fillRect(rx + ox - 6, ry + oy - 3, 7, 4);
        ctx.fillStyle = "#f97316";
        ctx.fillRect(rx + ox + 2, ry + oy, 5, 3);
      }
    } else if (r.id === "poi_market") {
      // Стеллажи Супермаркета
      ctx.fillStyle = "#334155";
      for (let i = 0; i < 3; i++) {
        ctx.fillRect(rx + 18 + i * 38, ry + 28, 14, rh - 66);
      }
    } else if (r.id === "poi_convoy") {
      // Ржавые остовы машин
      for (const [ox, oy] of [[24, 34], [rw - 62, rh - 52]]) {
        ctx.fillStyle = "#7c2d12";
        ctx.fillRect(rx + ox, ry + oy, 42, 18);
        ctx.fillStyle = "#1e293b";
        ctx.fillRect(rx + ox + 10, ry + oy + 3, 18, 12);
        ctx.fillStyle = "#090d14";
        ctx.fillRect(rx + ox + 4, ry + oy - 2, 8, 3);
        ctx.fillRect(rx + ox + 30, ry + oy - 2, 8, 3);
      }
    } else if (r.id === "poi_pharmacy") {
      // Прилавки Аптеки и зелёный крест
      ctx.fillStyle = "rgba(34, 197, 94, 0.16)";
      ctx.fillRect(rx + rw * 0.5 - 14, ry + rh * 0.5 - 4, 28, 8);
      ctx.fillRect(rx + rw * 0.5 - 4, ry + rh * 0.5 - 14, 8, 28);
    } else if (r.id === "poi_military") {
      // Запечатанные военные контейнеры (цветные ящики с замком)
      const ctrs = (st.containers || []).filter((c) => c.poi_id === "poi_military");
      ctrs.forEach((c, idx) => {
        const cx = rx + 16 + (idx % 3) * 34;
        const cy = ry + 32 + Math.floor(idx / 3) * 34;
        ctx.fillStyle = c.opened ? "#334155" : (c.color === "red" ? "#991b1b" : c.color === "blue" ? "#1e40af" : "#92400e");
        ctx.fillRect(cx, cy, 24, 18);
        ctx.strokeStyle = c.opened ? "#64748b" : "#fbbf24";
        ctx.strokeRect(cx, cy, 24, 18);
        ctx.font = "9px sans-serif";
        ctx.fillStyle = "#fff";
        ctx.fillText(c.opened ? "🔓" : "🔒", cx + 6, cy + 12);
      });
    }

    // ВИДИМЫЙ ЛУТ НА КАРТЕ (реальные иконки оставшихся ресурсов в локации!)
    const poi = st.pois && st.pois[r.id];
    if (poi && poi.loot) {
      const items = Object.entries(poi.loot).filter(([, qty]) => qty > 0);
      if (items.length > 0) {
        const barH = 18;
        ctx.fillStyle = "rgba(8, 12, 20, 0.84)";
        ctx.fillRect(rx + 3, ry + rh - barH - 2, rw - 6, barH);
        ctx.font = "bold 9.5px Inter, sans-serif";
        let curX = rx + 7;
        for (const [k, qty] of items.slice(0, 4)) {
          const ic = LOOT_ICONS[k] || "📦";
          const txt = `${ic}${qty}`;
          const tw = ctx.measureText(txt).width + 7;
          if (curX + tw > rx + rw - 4) break;
          ctx.fillStyle = "#fde68a";
          ctx.fillText(txt, curX, ry + rh - 7);
          curX += tw;
        }
      } else {
        ctx.fillStyle = "rgba(8,12,20,0.75)";
        ctx.fillRect(rx + 3, ry + rh - 17, 56, 14);
        ctx.fillStyle = "#64748b";
        ctx.font = "9px Inter, sans-serif";
        ctx.fillText(_isEnCanvas(st) ? "Empty" : "Пусто", rx + 8, ry + rh - 7);
      }
    }
  }

  _drawDoors(ctx, st, agentsById, T) {
    for (const d of st.doors || []) {
      const dx = d.x * T;
      const dy = d.y * T;
      ctx.fillStyle = d.jammed
        ? "#ef4444"
        : d.is_airlock
        ? (st.power_on ? "#f59e0b" : "#78350f")
        : d.owner_id && agentsById[d.owner_id]
        ? agentsById[d.owner_id].color
        : "#475569";
      ctx.fillRect(dx + 2, dy + 2, T - 4, T - 4);
      ctx.strokeStyle = "#090d14";
      ctx.lineWidth = 1.5;
      ctx.strokeRect(dx + 2, dy + 2, T - 4, T - 4);
      if (d.jammed) {
        ctx.fillStyle = "#fff";
        ctx.font = "bold 10px sans-serif";
        ctx.fillText("✕", dx + 6, dy + 14);
      }
    }
  }

  _drawMonster(ctx, m, T) {
    const mx = m.x * T;
    const my = m.y * T;
    const bob = Math.sin(this.animT * 6 + m.patrol_phase) * 1.6;
    ctx.save();
    // Тень
    ctx.fillStyle = "rgba(0,0,0,0.45)";
    ctx.beginPath();
    ctx.ellipse(mx, my + 7, 10, 5, 0, 0, Math.PI * 2);
    ctx.fill();
    // Аура тира
    ctx.fillStyle = m.color + "33";
    ctx.beginPath();
    ctx.arc(mx, my + bob, 12, 0, Math.PI * 2);
    ctx.fill();
    // Тело монстра
    ctx.fillStyle = m.color;
    ctx.strokeStyle = "#090d14";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.arc(mx, my + bob, 8.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.font = "11px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(m.icon || "👾", mx, my + 4 + bob);
    // HP-бар
    const pct = Math.max(0, Math.min(1, m.hp / Math.max(1, m.max_hp)));
    ctx.fillStyle = "#0f172a";
    ctx.fillRect(mx - 12, my - 15, 24, 4);
    ctx.fillStyle = "#ef4444";
    ctx.fillRect(mx - 12, my - 15, 24 * pct, 4);
    ctx.restore();
  }

  _drawHumanoidAgent(ctx, a, T) {
    const sp = this.smoothAgents[a.id] || { x: a.x, y: a.y };
    const px = (sp.x + 0.5) * T;
    const py = (sp.y + 0.5) * T;
    const selected = a.id === this.selectedAgentId;
    const facing = typeof a.facing === "number" ? a.facing : 0;
    const moving = a.path && a.path.length > 0;
    const bob = a.alive && moving ? Math.sin(this.animT * 14) * 1.5 : (a.alive ? Math.sin(this.animT * 3 + px) * 0.5 : 0);
    const armSwing = moving ? Math.sin(this.animT * 14) * 3 : 0;

    ctx.save();
    if (!a.alive) ctx.globalAlpha = 0.4;

    // 1. Контактная тень под ногами
    ctx.fillStyle = "rgba(0, 0, 0, 0.45)";
    ctx.beginPath();
    ctx.ellipse(px, py + 7, 9, 4.5, 0, 0, Math.PI * 2);
    ctx.fill();

    // 2. Кольцо выделения или нервного срыва
    if (selected) {
      ctx.strokeStyle = "#fde047";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(px, py + 2, 13.5, 0, Math.PI * 2);
      ctx.stroke();
    }
    if (a.alive && (a.mental_break || (a.stress || 0) >= 80)) {
      const spulse = 0.45 + 0.45 * Math.sin(this.animT * 8);
      ctx.strokeStyle = `rgba(239, 68, 68, ${spulse})`;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(px, py + 1, 14 + spulse * 3, 0, Math.PI * 2);
      ctx.stroke();
    }

    // 3. Человечек видом сверху/3/4 (плечи, руки, голова, причёска/скафандр)
    ctx.translate(px, py + bob);

    const hasSuit = Boolean(a.suit_id);
    const bodyCol = hasSuit ? "#eab308" : a.color;

    // Ноги (при ходьбе)
    ctx.fillStyle = hasSuit ? "#a16207" : "#1e293b";
    ctx.fillRect(-4.5, 3 + armSwing * 0.35, 3.5, 5);
    ctx.fillRect(1, 3 - armSwing * 0.35, 3.5, 5);

    // Кислородный баллон за спиной в скафандре
    if (hasSuit) {
      ctx.fillStyle = "#cbd5e1";
      ctx.strokeStyle = "#0f172a";
      ctx.lineWidth = 1;
      ctx.fillRect(-6, -3, 12, 6);
      ctx.strokeRect(-6, -3, 12, 6);
    }

    // Плечи и торс (униформа роли)
    ctx.fillStyle = bodyCol;
    ctx.strokeStyle = "#090d14";
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.roundRect(-7.5, -2.5, 15, 8.5, 4);
    ctx.fill();
    ctx.stroke();

    // Анимированные руки по бокам
    ctx.fillStyle = hasSuit ? "#ca8a04" : "#f1c29b";
    ctx.beginPath();
    ctx.arc(-8.2, 1.5 + armSwing * 0.4, 2.3, 0, Math.PI * 2);
    ctx.arc(8.2, 1.5 - armSwing * 0.4, 2.3, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Оружие / инструмент в правой руке если есть weapon_bonus или работа
    if (a.alive && (a.weapon_bonus > 0 || a.work_progress > 0)) {
      ctx.fillStyle = a.weapon_bonus >= 8 ? "#94a3b8" : "#cbd5e1";
      ctx.fillRect(8, -1 - armSwing * 0.4, 6, 2.4);
    }

    // Голова
    if (hasSuit) {
      // Шлем скафандра + стеклянный визор с бликом
      ctx.fillStyle = "#fef08a";
      ctx.beginPath();
      ctx.arc(0, -6.5, 6.2, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      const vx = Math.cos(facing) * 2.0;
      const vy = Math.sin(facing) * 1.2;
      ctx.fillStyle = "#0ea5e9";
      ctx.beginPath();
      ctx.ellipse(vx, -6.2 + vy, 4.0, 2.7, 0, 0, Math.PI * 2);
      ctx.fill();
      // Блик на стекле визора
      ctx.fillStyle = "rgba(255,255,255,0.75)";
      ctx.beginPath();
      ctx.arc(vx - 1.4, -7.0 + vy, 1.1, 0, Math.PI * 2);
      ctx.fill();
    } else {
      // Голова, причёска и глаза по направлению взгляда
      ctx.fillStyle = "#f4c7a1";
      ctx.beginPath();
      ctx.arc(0, -6.5, 5.4, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      // Причёска
      ctx.fillStyle = a.hair || "#1f2937";
      ctx.beginPath();
      ctx.arc(0, -7.8, 5.3, Math.PI, Math.PI * 2);
      ctx.fill();
      // Направленные глаза
      const ex = Math.cos(facing) * 1.8;
      const ey = Math.sin(facing) * 1.0;
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(-2.2 + ex, -6.6 + ey, 1.4, 1.6);
      ctx.fillRect(1.0 + ex, -6.6 + ey, 1.4, 1.6);
    }

    ctx.restore();

    // Полоска прогресса работы над головой
    if (a.alive && a.work_progress > 0 && a.work_progress < 1) {
      const bw = 28;
      const bx = px - bw / 2;
      const by = py - 21;
      ctx.fillStyle = "rgba(8, 12, 20, 0.9)";
      ctx.fillRect(bx - 1, by - 1, bw + 2, 6);
      ctx.fillStyle = "#38bdf8";
      ctx.fillRect(bx, by, bw * a.work_progress, 4);
    }

    // Иконка текущей активности справа от головы
    if (a.alive && a.activity_icon) {
      ctx.font = "11px sans-serif";
      ctx.fillText(a.activity_icon, px + 9, py - 9);
    }
  }

  _drawSmartNameplates(ctx, st, T) {
    ctx.save();
    ctx.font = "bold 9.5px Inter, system-ui, sans-serif";
    const items = [];
    for (const a of st.agents || []) {
      const sp = this.smoothAgents[a.id] || { x: a.x, y: a.y };
      const px = (sp.x + 0.5) * T;
      const py = (sp.y + 0.5) * T;
      const ric = ROLE_ICONS[a.role] || "•";
      const label = a.alive ? `${ric} ${a.name}` : `${a.name} ☠`;
      const w = ctx.measureText(label).width + 10;
      const h = 15;
      items.push({
        a, px, py, label, w, h,
        bx: px - w / 2,
        by: py + 10,
      });
    }

    // Итеративное разведение пересекающихся бейджей (Collision Avoidance: конец «АлисаГром»!)
    for (let iter = 0; iter < 5; iter++) {
      for (let i = 0; i < items.length; i++) {
        for (let j = i + 1; j < items.length; j++) {
          const A = items[i];
          const B = items[j];
          const ox = Math.min(A.bx + A.w, B.bx + B.w) - Math.max(A.bx, B.bx);
          const oy = Math.min(A.by + A.h + 4, B.by + B.h + 4) - Math.max(A.by, B.by);
          if (ox > 0 && oy > 0) {
            if (oy < ox) {
              const shift = oy * 0.55 + 1;
              if (A.by <= B.by) { A.by -= shift; B.by += shift; }
              else { A.by += shift; B.by -= shift; }
            } else {
              const shift = ox * 0.52 + 1;
              if (A.bx <= B.bx) { A.bx -= shift; B.bx += shift; }
              else { A.bx += shift; B.bx -= shift; }
            }
          }
        }
      }
    }

    for (const it of items) {
      const sel = it.a.id === this.selectedAgentId;
      // Тонкий указатель если бейдж смещён
      if (Math.hypot(it.bx + it.w / 2 - it.px, it.by - (it.py + 10)) > 6) {
        ctx.strokeStyle = "rgba(148, 163, 184, 0.45)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(it.px, it.py + 7);
        ctx.lineTo(it.bx + it.w / 2, it.by);
        ctx.stroke();
      }
      // Полупрозрачная капсула
      ctx.fillStyle = sel ? "rgba(30, 41, 59, 0.94)" : "rgba(8, 12, 22, 0.84)";
      ctx.strokeStyle = sel ? "#fde047" : (it.a.color + "88");
      ctx.lineWidth = sel ? 1.4 : 1;
      ctx.beginPath();
      ctx.roundRect(it.bx, it.by, it.w, it.h, 5);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = sel ? "#fde047" : "#f8fafc";
      ctx.textAlign = "center";
      ctx.fillText(it.label, it.bx + it.w / 2, it.by + 10.5);
      ctx.textAlign = "left";

      // Мини-полоска HP под капсулой
      if (it.a.alive) {
        const hpPct = Math.max(0, Math.min(1, it.a.hp / 100));
        ctx.fillStyle = "#0f172a";
        ctx.fillRect(it.bx + 4, it.by + it.h + 1, it.w - 8, 2.5);
        ctx.fillStyle = hpPct > 0.5 ? "#22c55e" : hpPct > 0.25 ? "#f59e0b" : "#ef4444";
        ctx.fillRect(it.bx + 4, it.by + it.h + 1, (it.w - 8) * hpPct, 2.5);
      }
    }
    ctx.restore();
  }

  _drawCorpsesAndDrops(ctx, st, T) {
    for (const cp of st.corpses || []) {
      const cx = cp.x * T;
      const cy = cp.y * T;
      const pulse = 0.55 + 0.35 * Math.sin(this.animT * 5);
      ctx.save();
      ctx.fillStyle = `rgba(239, 68, 68, ${pulse * 0.35})`;
      ctx.beginPath();
      ctx.arc(cx, cy, 12, 0, Math.PI * 2);
      ctx.fill();
      ctx.font = "14px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("☠️", cx, cy + 5);
      ctx.fillStyle = "#fca5a5";
      ctx.font = "bold 9px Inter, sans-serif";
      ctx.fillText(cp.name, cx, cy - 11);
      ctx.restore();
    }
    for (const gd of st.ground_drops || []) {
      const gx = gd.x * T;
      const gy = gd.y * T;
      const pulse = 0.6 + 0.4 * Math.sin(this.animT * 6);
      ctx.save();
      ctx.strokeStyle = `rgba(245, 158, 11, ${pulse})`;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(gx, gy, 11 + pulse * 4, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = "#78350f";
      ctx.fillRect(gx - 8, gy - 8, 16, 16);
      ctx.strokeStyle = "#fbbf24";
      ctx.strokeRect(gx - 8, gy - 8, 16, 16);
      const icon = gd.special === "pistol" ? "🔫" : gd.special === "kompromat" ? "💾" : "📦";
      ctx.font = "12px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(icon, gx, gy + 4);
      ctx.restore();
    }
  }

  _drawBeacon(ctx, st, T) {
    const b = st.beacon;
    if (!b) return;
    const bx = 19.8 * T;
    const by = 16.4 * T;
    ctx.save();
    ctx.fillStyle = "#0f172a";
    ctx.fillRect(bx - 16, by - 14, 32, 28);
    ctx.strokeStyle = b.completed ? "#22c55e" : "#38bdf8";
    ctx.lineWidth = 1.6;
    ctx.strokeRect(bx - 16, by - 14, 32, 28);
    const pulse = (this.animT * 1.4) % 1;
    ctx.strokeStyle = b.completed
      ? `rgba(34, 197, 94, ${0.85 - pulse * 0.75})`
      : `rgba(56, 189, 248, ${0.6 - pulse * 0.55})`;
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.arc(bx, by - 2, 6 + pulse * (b.completed ? 30 : 18), 0, Math.PI * 2);
    ctx.stroke();
    ctx.font = "13px Inter, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("📡", bx, by + 3);
    ctx.fillStyle = "#0f172a";
    ctx.fillRect(bx - 18, by + 16, 36, 5);
    ctx.fillStyle = b.completed ? "#22c55e" : "#38bdf8";
    ctx.fillRect(bx - 18, by + 16, 36 * Math.min(1, (b.progress || 0) / 100), 5);
    ctx.fillStyle = "#bae6fd";
    ctx.font = "bold 8px Inter, sans-serif";
    ctx.fillText(`${Math.round(b.progress || 0)}%`, bx, by + 29);
    ctx.restore();
  }

  _drawFloatingFx(ctx, st, T, dt) {
    for (const fx of st.floating_texts || []) {
      if (fx.id > this.lastFxId) {
        this.lastFxId = fx.id;
        this.activeFx.push({
          x: fx.x * T, y: fx.y * T - 12,
          text: fx.text, color: fx.color || "#f8fafc",
          life: 1.7, maxLife: 1.7,
        });
      }
    }
    const nextFx = [];
    ctx.save();
    ctx.font = "bold 10px Inter, sans-serif";
    ctx.textAlign = "center";
    for (const item of this.activeFx) {
      item.life -= dt;
      if (item.life <= 0) continue;
      item.y -= dt * 18;
      ctx.globalAlpha = Math.max(0, Math.min(1, item.life / item.maxLife));
      ctx.fillStyle = "rgba(2, 6, 23, 0.78)";
      const w = ctx.measureText(item.text).width + 8;
      ctx.fillRect(item.x - w / 2, item.y - 10, w, 13);
      ctx.fillStyle = item.color;
      ctx.fillText(item.text, item.x, item.y);
      nextFx.push(item);
    }
    ctx.restore();
    this.activeFx = nextFx;
  }

  _drawMinimap(ctx, st, W, H, T) {
    const mw = 136;
    const mh = 78;
    const mx = W - mw - 10;
    const my = H - mh - 10;
    const sx = mw / W;
    const sy = mh / H;

    ctx.save();
    ctx.fillStyle = "rgba(7, 11, 20, 0.86)";
    ctx.strokeStyle = "rgba(100, 116, 139, 0.55)";
    ctx.lineWidth = 1.2;
    ctx.fillRect(mx, my, mw, mh);
    ctx.strokeRect(mx, my, mw, mh);

    // Разделение Бункер / Пустошь
    ctx.fillStyle = "rgba(30, 41, 59, 0.65)";
    ctx.fillRect(mx + 1, my + 1, 31 * T * sx, mh - 2);
    ctx.fillStyle = "rgba(69, 46, 26, 0.55)";
    ctx.fillRect(mx + 31 * T * sx, my + 1, (W - 31 * T) * sx - 1, mh - 2);

    // Точки жителей
    for (const a of st.agents || []) {
      if (!a.alive) continue;
      const sp = this.smoothAgents[a.id] || { x: a.x, y: a.y };
      ctx.fillStyle = a.color;
      ctx.beginPath();
      ctx.arc(mx + (sp.x + 0.5) * T * sx, my + (sp.y + 0.5) * T * sy, 2.4, 0, Math.PI * 2);
      ctx.fill();
    }
    // Точки монстров
    ctx.fillStyle = "#ef4444";
    for (const m of st.monsters || []) {
      if (!m.alive) continue;
      ctx.fillRect(mx + m.x * T * sx - 1.5, my + m.y * T * sy - 1.5, 3, 3);
    }

    // Рамка текущего окна камеры при зуме
    if (this.camera.zoom > 1.02) {
      const vx = (-this.camera.ox / this.camera.zoom) * sx;
      const vy = (-this.camera.oy / this.camera.zoom) * sy;
      const vw = (W / this.camera.zoom) * sx;
      const vh = (H / this.camera.zoom) * sy;
      ctx.strokeStyle = "#fde047";
      ctx.lineWidth = 1.2;
      ctx.strokeRect(mx + vx, my + vy, vw, vh);
    }

    ctx.fillStyle = "rgba(148, 163, 184, 0.78)";
    ctx.font = "8px Inter, sans-serif";
    ctx.fillText(`x${this.camera.zoom.toFixed(1)} • ${_isEnCanvas(st) ? "RMB: pan" : "ПКМ: сдвиг"}`, mx + 4, my + mh - 3);
    ctx.restore();
  }
}
