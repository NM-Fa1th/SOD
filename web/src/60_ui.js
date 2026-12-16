// ---------- Інтерфейс: заставка, меню, гра, карта ----------
const OUT_COLORS = { dumpster: [60, 90, 70], crate_out: [150, 120, 70] };
const TITLE = "ЗАПУСТІННЯ", SUBTITLE = "виживання в зоні зараження";
const $ = id => document.getElementById(id);
const rgb = (c, k = 1, a = 1) => `rgba(${Math.min(255, c[0] * k) | 0},${Math.min(255, c[1] * k) | 0},${Math.min(255, c[2] * k) | 0},${a})`;

const UI = {
  mode: "splash", seed: CONFIG.SEED, state: null, data: null, worker: null, busy: false,
  W: 0, H: 0, dpr: 1, cv: null, ctx: null, ground: null, mapCv: null, canopy: null,
  atlas: new Map(), zAtlas: [], keys: {}, stick: { id: -1, x0: 0, y0: 0, vx: 0, vy: 0 },
  sprintHeld: false, attackHeld: false, interactOnce: false, last: 0, t: 0,
  map: { cx: 1000, cy: 1000, z: 0.4, ptrs: new Map(), pinch: 0 }, fps: 0, fpsN: 0, fpsT: 0, showFps: false,
};

function atlasCanvas(look) {
  const w = FRAMES * SW, h = VIEWS * SH, c = document.createElement("canvas"); c.width = w; c.height = h;
  c.getContext("2d").putImageData(new ImageData(buildAtlas(look), w, h), 0, 0); return c;
}

// ---------- Підготовка шарів після генерації ----------
function makeGround(world) {
  const S = world.size, N = S * CM, c = document.createElement("canvas"); c.width = N; c.height = N;
  const x = c.getContext("2d"), img = x.createImageData(N, N), d = img.data, pal = CONFIG.BIOMES.map(b => b.color);
  const RC = { 1: [150, 150, 148], 2: [150, 120, 80], 3: [120, 120, 118], 4: [120, 90, 56] };
  for (let cy = 0; cy < S; cy++) for (let cx = 0; cx < S; cx++) {
    const i = cy * S + cx, b = world.biome[i], r = world.roads[i], base = r ? RC[r] : pal[b];
    for (let py = 0; py < CM; py++) for (let px = 0; px < CM; px++) {
      const X = cx * CM + px, Y = cy * CM + py, h = ((X * 73856093) ^ (Y * 19349663)) >>> 0, k = 0.94 + (h % 100) / 800;
      const o = (Y * N + X) * 4; d[o] = base[0] * k; d[o + 1] = base[1] * k; d[o + 2] = base[2] * k; d[o + 3] = 255;
    }
  }
  x.putImageData(img, 0, 0); return c;
}
function makeCanopy() {
  const c = document.createElement("canvas"); c.width = c.height = 64; const x = c.getContext("2d");
  const g = x.createRadialGradient(26, 26, 4, 32, 32, 32); g.addColorStop(0, "#3f8a3f"); g.addColorStop(0.7, "#2c6a2e"); g.addColorStop(1, "#1f4f24");
  x.fillStyle = g; x.beginPath(); x.arc(32, 32, 31, 0, 7); x.fill();
  x.fillStyle = "rgba(90,170,80,.35)"; for (let i = 0; i < 6; i++) { x.beginPath(); x.arc(14 + (i * 37 % 36), 14 + (i * 23 % 30), 7, 0, 7); x.fill(); }
  return c;
}
function mapCanvas(img) {
  const n = Math.sqrt(img.length / 4), c = document.createElement("canvas"); c.width = c.height = n;
  c.getContext("2d").putImageData(new ImageData(img, n, n), 0, 0); return c;
}

// ---------- Генерація (воркер) ----------
function setProgress(f, t) { $("bar").style.width = (f * 100).toFixed(0) + "%"; $("status").textContent = t || ""; }
function startGeneration() {
  if (UI.busy) return; UI.busy = true; $("menu-btns").style.opacity = .4; $("progress").style.display = "block"; setProgress(0, "Генерація світу...");
  const done = d => { UI.busy = false; $("progress").style.display = "none"; $("menu-btns").style.opacity = 1; startGame(d); };
  const fail = m => { UI.busy = false; $("menu-btns").style.opacity = 1; $("status").textContent = "Помилка: " + m; };
  let worker = null;
  try { worker = new Worker(URL.createObjectURL(new Blob([$("bundle").textContent], { type: "text/javascript" }))); } catch (e) { worker = null; }
  if (worker) {
    worker.onmessage = e => { const m = e.data; if (m.type === "progress") setProgress(m.f, m.t); else if (m.type === "done") { worker.terminate(); done(m.data); } else fail(m.message); };
    worker.onerror = e => { fail(e.message || "worker"); };
    worker.postMessage({ seed: UI.seed });
  } else {
    setTimeout(() => { try { done(buildStatic(UI.seed, (f, t) => setProgress(f, t))); } catch (e) { fail(String(e)); } }, 30);
  }
}
function startGame(data) {
  UI.data = data; UI.state = new GameState(data); const st = UI.state;
  UI.ground = makeGround(st.world); UI.mapCv = mapCanvas(data.mapImg); UI.canopy = UI.canopy || makeCanopy();
  UI.atlas = new Map(); UI.player = atlasCanvas(st.look); UI.zAtlas = [];
  const zr = new RNG(st.world.seed, "zlooks"); for (let i = 0; i < ZOMBIE_LOOKS; i++) UI.zAtlas.push(atlasCanvas(randomLook(zr, true)));
  $("btn-continue").disabled = false; setMode("game");
}

// ---------- Режими / екрани ----------
function setMode(m) {
  UI.mode = m;
  for (const id of ["splash", "menu", "pause"]) $(id).style.display = (id === m) ? "flex" : "none";
  $("hud").style.display = (m === "game") ? "block" : "none";
  $("mapui").style.display = (m === "map") ? "block" : "none";
  if (m === "map") { const s = UI.state; UI.map.cx = s.px; UI.map.cy = s.py; UI.map.z = Math.max(UI.map.z, Math.min(UI.W, UI.H) / 2000); fitMapZoom(); }
  UI.stick.id = -1; UI.stick.vx = UI.stick.vy = 0; $("stick").style.display = "none";
}
function fitMapZoom() { const min = Math.min(UI.W, UI.H) / 2000; UI.map.z = Math.min(Math.max(UI.map.z, min), 4); }

function resize() {
  UI.dpr = Math.min(window.devicePixelRatio || 1, 2); UI.W = innerWidth; UI.H = innerHeight;
  UI.cv.width = UI.W * UI.dpr; UI.cv.height = UI.H * UI.dpr; UI.cv.style.width = UI.W + "px"; UI.cv.style.height = UI.H + "px";
  UI.ctx.setTransform(UI.dpr, 0, 0, UI.dpr, 0, 0); UI.ctx.imageSmoothingEnabled = false;
}

// ---------- Рендер гри ----------
function drawChar(ctx, atlas, x, y, sc, moving, phase, atk, idleT, heading) {
  const fr = frameIndex(moving, phase, atk, idleT), vw = viewIndex(heading), w = SPRITE_W_M * sc, h = SPRITE_H_M * sc;
  ctx.fillStyle = "rgba(0,0,0,.25)"; ctx.beginPath(); ctx.ellipse(x, y, 0.4 * sc, 0.2 * sc, 0, 0, 7); ctx.fill();
  ctx.drawImage(atlas, fr * SW, vw * SH, SW, SH, x - w / 2, y - h * 0.86, w, h);
}
function renderGame() {
  const { ctx, W, H, state: st } = UI, sc = Math.max(12, Math.min(W, H) / 17), hw = W / sc / 2, hh = H / sc / 2;
  const cx = Math.min(Math.max(st.px, hw), st.sizeM - hw), cy = Math.min(Math.max(st.py, hh), st.sizeM - hh);
  const X = x => (x - cx) * sc + W / 2, Y = y => (y - cy) * sc + H / 2, x0 = cx - hw, x1 = cx + hw, y0 = cy - hh, y1 = cy + hh;
  ctx.imageSmoothingEnabled = false; ctx.fillStyle = "#111"; ctx.fillRect(0, 0, W, H);
  ctx.drawImage(UI.ground, x0, y0, W / sc, H / sc, 0, 0, W, H);
  const geo = st.geo, world = st.world;
  // вода — вже у ґрунті як біом; видимі будівлі
  const vis = []; for (let i = 0; i < geo.nb; i++) { const r = geo.rects; if (r[i * 4 + 2] >= x0 && r[i * 4] <= x1 && r[i * 4 + 3] >= y0 && r[i * 4 + 1] <= y1) vis.push(i); }
  // лут надворі
  for (let j = lowerBound(geo.outX0, x0 - 6); j < st.outdoor.length && geo.outX0[j] <= x1; j++) {
    const f = st.outdoor[j]; if (f.y1 < y0 || f.y0 > y1) continue;
    ctx.fillStyle = rgb(f.color || OUT_COLORS[f.kind] || [120, 120, 120], f.searched ? 0.6 : 1); ctx.fillRect(X(f.x0), Y(f.y0), (f.x1 - f.x0) * sc, (f.y1 - f.y0) * sc);
    ctx.strokeStyle = (f.loot && !f.searched) ? "#ffd24a" : "rgba(0,0,0,.45)"; ctx.lineWidth = (f.loot && !f.searched) ? 2 : 1; ctx.strokeRect(X(f.x0), Y(f.y0), (f.x1 - f.x0) * sc, (f.y1 - f.y0) * sc);
  }
  // каміння
  const R = world.rocks; ctx.fillStyle = "#86868c";
  for (let i = lowerBound3(R, x0 - 4); i < R.length / 3 && R[i * 3] <= x1 + 4; i++) { const ry = R[i * 3 + 1]; if (ry < y0 - 4 || ry > y1 + 4) continue; const r = R[i * 3 + 2]; ctx.beginPath(); ctx.ellipse(X(R[i * 3]), Y(ry), r * sc, r * sc * 0.8, 0, 0, 7); ctx.fill(); }
  // стовбури
  const T = world.trees; ctx.fillStyle = "#4a3320"; const tl = lowerBound3(T, x0 - 4);
  for (let i = tl; i < T.length / 3 && T[i * 3] <= x1 + 4; i++) { const ty = T[i * 3 + 1]; if (ty < y0 - 4 || ty > y1 + 4) continue; ctx.beginPath(); ctx.arc(X(T[i * 3]), Y(ty), 0.3 * sc, 0, 7); ctx.fill(); }
  // інтер'єр поточної будівлі
  const cb = st.curBuilding;
  if (cb >= 0) {
    const it = st.interiors[cb], b = world.buildings[cb];
    ctx.fillStyle = "#2a2622"; ctx.fillRect(X(b.x), Y(b.y), b.w * sc, b.h * sc);
    for (const [ax, ay, bx, by, ty] of it.rooms) { ctx.fillStyle = rgb(FLOOR_COLORS[ty] || [180, 170, 150]); ctx.fillRect(X(ax), Y(ay), (bx - ax) * sc, (by - ay) * sc); }
    for (const f of it.furn) {
      ctx.fillStyle = rgb(CATALOG[f.kind][2]); ctx.fillRect(X(f.x0), Y(f.y0), (f.x1 - f.x0) * sc, (f.y1 - f.y0) * sc);
      const gold = f.loot && !f.searched; ctx.strokeStyle = gold ? "#ffd24a" : "rgba(0,0,0,.4)"; ctx.lineWidth = gold ? 2 : 1; ctx.strokeRect(X(f.x0), Y(f.y0), (f.x1 - f.x0) * sc, (f.y1 - f.y0) * sc);
    }
    ctx.fillStyle = "#4b4038"; for (const [ax, ay, bx, by] of it.walls) ctx.fillRect(X(ax), Y(ay), (bx - ax) * sc, (by - ay) * sc);
  }
  // персонажі (за y)
  const list = [], zs = st.zombies, zv = zs.view(cx, cy, hw, hh);
  for (const i of zv) {
    let hidden = false; for (const k of vis) if (k !== cb) { const r = geo.rects; if (zs.x[i] > r[k * 4] && zs.x[i] < r[k * 4 + 2] && zs.y[i] > r[k * 4 + 1] && zs.y[i] < r[k * 4 + 3]) { hidden = true; break; } }
    if (!hidden) list.push([zs.y[i], i]);
  }
  list.push([st.py, -1]); list.sort((a, b) => a[0] - b[0]);
  for (const [y, i] of list) {
    if (i < 0) { drawChar(ctx, UI.player, X(st.px), Y(st.py), sc, st.moved, st.walkPhase, st.atkAnim, st.animT, st.heading); if (st.hurtT > 0) { ctx.fillStyle = "rgba(255,0,0,.3)"; ctx.fillRect(X(st.px) - 8, Y(st.py) - sc * 1.4, 16, sc * 1.4); } }
    else { drawChar(ctx, UI.zAtlas[zs.look[i]], X(zs.x[i]), Y(zs.y[i]), sc, zs.moving[i], zs.phase[i], zs.atk[i], UI.t + zs.phase[i], zs.heading[i]); }
  }
  if (st.attackFlash > 0) { ctx.strokeStyle = "rgba(255,255,255,.7)"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(X(st.px), Y(st.py) - sc * 0.6, CONFIG.PLAYER.melee_range * sc, st.heading - 0.8, st.heading + 0.8); ctx.stroke(); }
  // дахи
  for (const k of vis) {
    if (k === cb) continue; const b = world.buildings[k], c = CONFIG.BUILDINGS[b.kind].color;
    ctx.fillStyle = rgb(c, 0.8); ctx.fillRect(X(b.x), Y(b.y), b.w * sc, b.h * sc); ctx.strokeStyle = rgb(c, 0.45); ctx.lineWidth = 2; ctx.strokeRect(X(b.x), Y(b.y), b.w * sc, b.h * sc);
    ctx.fillStyle = rgb(c, 0.95); ctx.fillRect(X(b.x) + 3, Y(b.y) + 3, b.w * sc - 6, b.h * sc - 6);
    ctx.fillStyle = "#3a2a1c"; const dw = 1.6 * sc, mx = X(b.x + b.w / 2), my = Y(b.y + b.h / 2);
    if (b.door === "N") ctx.fillRect(mx - dw / 2, Y(b.y) - 2, dw, 5); else if (b.door === "S") ctx.fillRect(mx - dw / 2, Y(b.y + b.h) - 3, dw, 5);
    else if (b.door === "W") ctx.fillRect(X(b.x) - 2, my - dw / 2, 5, dw); else ctx.fillRect(X(b.x + b.w) - 3, my - dw / 2, 5, dw);
  }
  // крони дерев
  for (let i = tl; i < T.length / 3 && T[i * 3] <= x1 + 6; i++) {
    const tx = T[i * 3], ty = T[i * 3 + 1], r = T[i * 3 + 2]; if (ty < y0 - 6 || ty > y1 + 6) continue;
    ctx.globalAlpha = Math.hypot(tx - st.px, ty - st.py) < r ? 0.5 : 0.93;
    ctx.drawImage(UI.canopy, X(tx) - r * sc, Y(ty) - r * sc, 2 * r * sc, 2 * r * sc);
  }
  ctx.globalAlpha = 1;
  // HUD
  ctx.fillStyle = "rgba(0,0,0,.5)"; ctx.fillRect(8, 8, 190, 34);
  ctx.fillStyle = "#333"; ctx.fillRect(14, 14, 178, 10); ctx.fillRect(14, 28, 178, 8);
  ctx.fillStyle = "#d33"; ctx.fillRect(14, 14, 178 * Math.max(0, st.hp) / CONFIG.PLAYER.hp, 10);
  ctx.fillStyle = st.exhausted ? "#a85" : "#4ac"; ctx.fillRect(14, 28, 178 * st.stamina / CONFIG.PLAYER.stamina, 8);
  ctx.font = "13px sans-serif"; ctx.fillStyle = "#fff"; ctx.textAlign = "left";
  ctx.fillStyle = "rgba(0,0,0,.5)"; ctx.fillRect(8, 46, Math.min(W - 16, 420), 20); ctx.fillStyle = "#fff"; ctx.fillText(st.inventoryText() + "  ☠ " + st.kills, 12, 61);
  ctx.textAlign = "center";
  if (st.search) { const w = 160, p = st.searchT / st.searchDur; ctx.fillStyle = "rgba(0,0,0,.6)"; ctx.fillRect(W / 2 - w / 2, H / 2 - 60, w, 14); ctx.fillStyle = "#ffd24a"; ctx.fillRect(W / 2 - w / 2 + 2, H / 2 - 58, (w - 4) * p, 10); }
  else if (st.foundT > 0) { ctx.font = "bold 16px sans-serif"; ctx.fillStyle = "#000"; ctx.fillText(st.foundText, W / 2 + 1, H / 2 - 59); ctx.fillStyle = "#ffe08a"; ctx.fillText(st.foundText, W / 2, H / 2 - 60); }
  if (st.msgT > 0) { ctx.font = "bold 22px sans-serif"; ctx.fillStyle = "#f66"; ctx.fillText("Ви загинули. Нова спроба...", W / 2, H / 2); }
  if (UI.showFps) { ctx.textAlign = "left"; ctx.font = "12px monospace"; ctx.fillStyle = "#ff0"; ctx.fillText(UI.fps.toFixed(0) + " fps", 10, H - 10); }
  $("btn-search").style.display = (st.search || st.nearContainer()) ? "block" : "none";
}

// ---------- Карта ----------
function drawMapScreen() {
  const { ctx, W, H, map: m, state: st } = UI; ctx.fillStyle = "#0b0b0e"; ctx.fillRect(0, 0, W, H);
  ctx.imageSmoothingEnabled = false; const z = m.z, s = z * 2000 / UI.mapCv.width;
  ctx.drawImage(UI.mapCv, W / 2 - m.cx * z, H / 2 - m.cy * z, UI.mapCv.width * s, UI.mapCv.height * s);
  const px = W / 2 + (st.px - m.cx) * z, py = H / 2 + (st.py - m.cy) * z, p = 1 + 0.5 * Math.sin(UI.t * 4);
  ctx.strokeStyle = "rgba(255,255,80," + (0.8 - 0.4 * (p - 1)) + ")"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(px, py, 9 * p, 0, 7); ctx.stroke();
  ctx.save(); ctx.translate(px, py); ctx.rotate(st.heading); ctx.fillStyle = "#ffe84a"; ctx.strokeStyle = "#000"; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.moveTo(9, 0); ctx.lineTo(-6, 6); ctx.lineTo(-3, 0); ctx.lineTo(-6, -6); ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.restore();
  ctx.fillStyle = "rgba(0,0,0,.55)"; ctx.fillRect(8, 8, 150, 22); ctx.fillStyle = "#fff"; ctx.font = "13px sans-serif"; ctx.textAlign = "left";
  ctx.fillText("Масштаб ×" + (z / (Math.min(W, H) / 2000)).toFixed(1), 14, 24);
}
function mapZoom(f, ax, ay) {
  const m = UI.map, wx = m.cx + (ax - UI.W / 2) / m.z, wy = m.cy + (ay - UI.H / 2) / m.z;
  m.z = Math.min(Math.max(m.z * f, Math.min(UI.W, UI.H) / 2000), 4);
  m.cx = wx - (ax - UI.W / 2) / m.z; m.cy = wy - (ay - UI.H / 2) / m.z;
}

// ---------- Заставка ----------
let splashChars = null;
function renderSplash() {
  const { ctx, W, H } = UI; ctx.fillStyle = "#14161a"; ctx.fillRect(0, 0, W, H);
  if (!splashChars) {
    const r = new RNG(7, "splash"); splashChars = [];
    for (let i = 0; i < 10; i++) { const z = i % 3 === 2, lk = randomLook(r, z); splashChars.push({ a: atlasCanvas(lk), z, x: r.random() * 1.4, y: 0.62 + r.random() * 0.3, v: (z ? 0.04 : 0.06) + r.random() * 0.03, ph: r.random() * 3 }); }
    splashChars.sort((a, b) => a.y - b.y);
  }
  const sc = Math.min(W / 14, 60);
  for (const c of splashChars) {
    c.x += c.v * 0.016; if (c.x > 1.15) c.x = -0.15; const ph = c.ph + UI.t * 2.2;
    drawChar(ctx, c.a, c.x * W, c.y * H, sc, 1, ph, 0, 0, 0);
  }
  const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "rgba(20,22,26,.9)"); g.addColorStop(0.5, "rgba(20,22,26,0)"); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
}

// ---------- Основний цикл ----------
function frame(ts) {
  const dt = Math.min((ts - UI.last) / 1000 || 0.016, 0.1); UI.last = ts; UI.t += dt;
  UI.fpsN++; UI.fpsT += dt; if (UI.fpsT >= 0.5) { UI.fps = UI.fpsN / UI.fpsT; UI.fpsN = 0; UI.fpsT = 0; }
  if (UI.mode === "game") {
    let vx = UI.stick.vx, vy = UI.stick.vy; const k = UI.keys;
    const kx = (k.d || k.arrowright ? 1 : 0) - (k.a || k.arrowleft ? 1 : 0), ky = (k.s || k.arrowdown ? 1 : 0) - (k.w || k.arrowup ? 1 : 0);
    if (kx || ky) { const l = Math.hypot(kx, ky); vx = kx / l; vy = ky / l; }
    const sprint = UI.sprintHeld || k.shift, attack = UI.attackHeld || k[" "], steps = Math.ceil(dt / 0.05);
    for (let i = 0; i < steps; i++) UI.state.update(vx, vy, dt / steps, sprint, attack, i === 0 && UI.interactOnce);
    UI.interactOnce = false; renderGame();
  } else if (UI.mode === "map") drawMapScreen();
  else renderSplash();
  requestAnimationFrame(frame);
}

// ---------- Ввід ----------
function bindHold(id, on, off) {
  const el = $(id); el.addEventListener("pointerdown", e => { e.preventDefault(); el.setPointerCapture(e.pointerId); on(); });
  for (const t of ["pointerup", "pointercancel", "lostpointercapture"]) el.addEventListener(t, () => off());
}
function bindInput() {
  const cv = UI.cv;
  cv.addEventListener("pointerdown", e => {
    if (UI.mode === "splash") { setMode("menu"); return; }
    if (UI.mode === "game" && UI.stick.id < 0 && e.clientX < UI.W * 0.6) {
      UI.stick.id = e.pointerId; UI.stick.x0 = e.clientX; UI.stick.y0 = e.clientY; UI.stick.vx = UI.stick.vy = 0; cv.setPointerCapture(e.pointerId);
      const s = $("stick"); s.style.display = "block"; s.style.left = e.clientX + "px"; s.style.top = e.clientY + "px"; $("knob").style.transform = "translate(0,0)";
    } else if (UI.mode === "map") { UI.map.ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY }); cv.setPointerCapture(e.pointerId); UI.map.pinch = 0; }
  });
  cv.addEventListener("pointermove", e => {
    if (UI.mode === "game" && e.pointerId === UI.stick.id) {
      const R = 55, dx = e.clientX - UI.stick.x0, dy = e.clientY - UI.stick.y0, l = Math.hypot(dx, dy), m = Math.min(1, l / R);
      UI.stick.vx = l > 6 ? dx / l * m : 0; UI.stick.vy = l > 6 ? dy / l * m : 0;
      const kx = l > 0 ? dx / l * Math.min(l, R) : 0, ky = l > 0 ? dy / l * Math.min(l, R) : 0; $("knob").style.transform = `translate(${kx}px,${ky}px)`;
    } else if (UI.mode === "map" && UI.map.ptrs.has(e.pointerId)) {
      const P = UI.map.ptrs, old = P.get(e.pointerId); P.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (P.size === 1) { UI.map.cx -= (e.clientX - old.x) / UI.map.z; UI.map.cy -= (e.clientY - old.y) / UI.map.z; }
      else if (P.size === 2) { const [a, b] = [...P.values()], d = Math.hypot(a.x - b.x, a.y - b.y); if (UI.map.pinch) mapZoom(d / UI.map.pinch, (a.x + b.x) / 2, (a.y + b.y) / 2); UI.map.pinch = d; }
    }
  });
  const up = e => { if (e.pointerId === UI.stick.id) { UI.stick.id = -1; UI.stick.vx = UI.stick.vy = 0; $("stick").style.display = "none"; } UI.map.ptrs.delete(e.pointerId); UI.map.pinch = 0; };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  cv.addEventListener("wheel", e => { if (UI.mode === "map") { e.preventDefault(); mapZoom(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.clientX, e.clientY); } }, { passive: false });
  addEventListener("keydown", e => {
    const k = e.key.toLowerCase(); UI.keys[k] = true;
    if (UI.mode === "splash") setMode("menu");
    else if (UI.mode === "game") { if (k === "e") UI.interactOnce = true; if (k === "escape" || k === "p") setMode("pause"); if (k === "m") setMode("map"); if (k === "f") UI.showFps = !UI.showFps; if (k === " " || k.startsWith("arrow")) e.preventDefault(); }
    else if (UI.mode === "pause" && (k === "escape" || k === "p")) setMode("game");
    else if (UI.mode === "map" && (k === "escape" || k === "m")) setMode("game");
  });
  addEventListener("keyup", e => { UI.keys[e.key.toLowerCase()] = false; });
  addEventListener("blur", () => { UI.keys = {}; UI.sprintHeld = UI.attackHeld = false; });
  bindHold("btn-sprint", () => UI.sprintHeld = true, () => UI.sprintHeld = false);
  bindHold("btn-attack", () => UI.attackHeld = true, () => UI.attackHeld = false);
  $("btn-search").addEventListener("pointerdown", e => { e.preventDefault(); UI.interactOnce = true; });
  $("btn-menu").onclick = () => setMode("pause"); $("btn-map").onclick = () => setMode("map");
  $("btn-resume").onclick = () => setMode("game"); $("btn-pmap").onclick = () => setMode("map"); $("btn-tomenu").onclick = () => setMode("menu");
  $("map-back").onclick = () => setMode("game"); $("map-in").onclick = () => mapZoom(1.5, UI.W / 2, UI.H / 2); $("map-out").onclick = () => mapZoom(1 / 1.5, UI.W / 2, UI.H / 2);
  $("map-me").onclick = () => { UI.map.cx = UI.state.px; UI.map.cy = UI.state.py; };
  const showSeed = () => { $("seed").textContent = "Seed: " + UI.seed; };
  $("seed-prev").onclick = () => { UI.seed = (UI.seed - 1 + 2 ** 31) % 2 ** 31; showSeed(); };
  $("seed-next").onclick = () => { UI.seed = (UI.seed + 1) % 2 ** 31; showSeed(); };
  $("seed-rand").onclick = () => { UI.seed = Math.floor(Math.random() * 1e6); showSeed(); };
  $("btn-new").onclick = startGeneration; $("btn-continue").onclick = () => { if (UI.state) setMode("game"); };
  $("btn-quit").onclick = () => { try { window.close(); } catch (e) { } setMode("splash"); };
  showSeed();
}

function bootUI() {
  UI.cv = $("c"); UI.ctx = UI.cv.getContext("2d", { alpha: false }); resize(); addEventListener("resize", resize);
  $("title").textContent = TITLE; $("subtitle").textContent = SUBTITLE; $("menu-title").textContent = TITLE;
  bindInput(); setMode("splash"); requestAnimationFrame(frame);
}
if (typeof window !== "undefined") { window.UI = UI; window.addEventListener("DOMContentLoaded", bootUI); }
