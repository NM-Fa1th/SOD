// ---------- Процедурні спрайти персонажів (порт sprites.py) ----------
const SW = 16, SH = 24, FRAMES = 9, IDLE0 = 0, WALK0 = 2, ATK0 = 6, VIEWS = 8;
const STRIDE_M = 1.5, ATTACK_S = 0.3, SPRITE_W_M = 1.17, SPRITE_H_M = 1.75;
const VIEW_PHI = [[90, false], [45, false], [0, false], [45, true], [90, true], [135, true], [180, false], [135, false]];
const SKINS = [[255, 224, 196], [240, 200, 165], [224, 172, 130], [198, 134, 95], [160, 105, 70], [120, 78, 52], [90, 58, 40]];
const HAIRS = [[30, 24, 20], [60, 40, 25], [100, 65, 35], [150, 105, 50], [205, 170, 90], [170, 60, 35], [150, 150, 150], [35, 35, 55]];
const PANTS = [[55, 70, 110], [40, 45, 60], [90, 80, 60], [70, 70, 72], [60, 85, 60], [110, 90, 70], [30, 30, 34]];
const SHOES = [[40, 30, 25], [30, 30, 32], [110, 110, 115], [70, 45, 30]];
const BODIES = { normal: [8, 7, 3, 2], broad: [10, 7, 3, 3], slim: [6, 8, 2, 2], short: [7, 5, 3, 2] };

function hsv(h, s, v) {
  h = ((h % 1) + 1) % 1; const i = Math.floor(h * 6), f = h * 6 - i, p = v * (1 - s), q = v * (1 - f * s), t = v * (1 - (1 - f) * s);
  const [r, g, b] = [[v, t, p], [q, v, p], [p, v, t], [p, q, v], [t, p, v], [v, p, q]][i % 6];
  return [Math.floor(r * 255), Math.floor(g * 255), Math.floor(b * 255)];
}
const clamp255 = v => Math.max(0, Math.min(255, Math.floor(v)));
function randomLook(rng, zombie = false) {
  const shirt = hsv(rng.random(), rng.uniform(0.25, 0.75), rng.uniform(0.45, 0.9));
  const sk = rng.pick(SKINS);
  const look = {
    skin: sk.map(c => clamp255(c + rng.int(-8, 8))), hair: rng.pick(HAIRS), hair_style: rng.pick(["short", "long", "bald", "cap", "short"]),
    shirt, long_sleeves: rng.random() < 0.5, pants: rng.pick(PANTS), shoes: rng.pick(SHOES), body: rng.pick(["normal", "normal", "broad", "slim", "short"]),
    backpack: rng.random() < 0.6 ? null : hsv(rng.random(), 0.5, 0.5), cap: hsv(rng.random(), rng.uniform(0.3, 0.8), rng.uniform(0.4, 0.8)),
    belt: rng.random() < 0.5, zombie, wounds: [],
  };
  if (zombie) {
    const k = rng.uniform(0.8, 1.0), m = [0.8, 1.0, 0.72];
    look.skin = look.skin.map((c, i) => clamp255(c * k * m[i]));
    look.shirt = shirt.map(c => Math.floor(c * 0.7)); look.backpack = null;
    const n = rng.int(1, 3); for (let i = 0; i < n; i++) look.wounds.push([rng.int(0, 7), rng.int(0, 6), rng.random() < 0.5]);
  }
  return look;
}
const shade = (c, k) => c.map(v => clamp255(v * k));
function rnd(x) { const f = Math.floor(x), d = x - f; return d < 0.5 ? f : d > 0.5 ? f + 1 : (f % 2 === 0 ? f : f + 1); }   // як round у Python

function paint(look, phiDeg, anim, t) {
  const phi = phiDeg * Math.PI / 180, s = Math.sin(phi), c = Math.cos(phi), img = new Uint8ClampedArray(SW * SH * 4);
  const [tw, legLen, legW, armW] = BODIES[look.body], zomb = look.zombie, cx = 7.5;
  const px = (x, y, col) => { if (x >= 0 && x < SW && y >= 0 && y < SH) { const o = (y * SW + x) * 4; img[o] = col[0]; img[o + 1] = col[1]; img[o + 2] = col[2]; img[o + 3] = 255; } };
  function rect(x0, y0, x1, y1, col, shadeBottom = true) {
    x0 = Math.max(rnd(x0), 0); y0 = Math.max(rnd(y0), 0); x1 = Math.min(rnd(x1), SW); y1 = Math.min(rnd(y1), SH);
    if (x1 <= x0 || y1 <= y0) return;
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) px(x, y, (shadeBottom && y1 - y0 >= 3 && y === y1 - 1) ? shade(col, 0.78) : col);
  }
  function line(x0, y0, x1, y1, col) { const n = Math.floor(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0))) + 1; for (let i = 0; i <= n; i++) { const tt = i / Math.max(n, 1); px(rnd(x0 + (x1 - x0) * tt), rnd(y0 + (y1 - y0) * tt), col); } }
  let bob = 0, headDy = 0, legF = 0, armF = 0, armFR = null, lean = 0;
  if (anim === "walk") { const sw = Math.sin(2 * Math.PI * t); legF = 2.6 * sw; armF = -2.2 * sw; bob = Math.abs(sw) < 0.45 ? -1 : 0; }
  else if (anim === "idle") headDy = t >= 0.5 ? 1 : 0;
  else if (anim === "atk") { const k = rnd(t * 2); armFR = [-2.5, 5.0, 2.0][k]; lean = [-0.5, 1.2, 0.4][k]; }
  if (zomb) { armF = 3.2 + (anim === "walk" ? 0.8 * Math.sin(2 * Math.PI * t) : 0); if (armFR === null) armFR = armF; }
  const proj = (u, f) => { f += lean; return [cx + u * c + f * s, (f * c - u * s) * 0.6]; };
  const footY = 22, hipY = footY - legLen, torsoH = 7, torsoY0 = hipY - torsoH + bob + 1;
  const { skin, shirt, pants, shoes } = look, sleeve = (look.long_sleeves || zomb) ? shirt : skin;
  const legs = [];
  for (const sgn of [-1, 1]) { const f = legF * sgn, [x, dy] = proj(sgn * (legW / 2 + 0.2), f); legs.push([dy, x]); }
  legs.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  for (const [dy, x] of legs) {
    const y1 = footY + dy;
    rect(x - legW / 2, hipY + dy * 0.5, x + legW / 2, y1, pants);
    rect(x - legW / 2 - (Math.abs(s) > 0.7 ? 0.4 : 0), y1 - 2, x + legW / 2 + (Math.abs(s) > 0.5 ? 1.2 * (s > 0 ? 1 : 0) : 0), y1, shoes, false);
  }
  const parts = [], armY0 = torsoY0 + 1;
  for (const sgn of [-1, 1]) {
    const f = (sgn === 1 && armFR !== null) ? armFR : (!zomb ? armF * sgn : armF), [x, dy] = proj(sgn * (tw / 2 + armW / 2 - 0.3), f);
    parts.push([dy, "arm", x, sgn]);
  }
  parts.push([0, "torso"]);
  if (look.backpack) { const [x, dy] = proj(0, -3.0); parts.push([dy - 0.05, "pack", x]); }
  parts.sort((a, b) => a[0] - b[0]);
  const wt = Math.max(tw * Math.abs(c) + 5 * Math.abs(s), 4); let hand = null;
  for (const p of parts) {
    if (p[1] === "torso") {
      rect(cx - wt / 2, torsoY0, cx + wt / 2, hipY + 1, shirt);
      if (look.belt) rect(cx - wt / 2, hipY - 1, cx + wt / 2, hipY, shade(pants, 0.7), false);
      if (c > 0.2) for (const [wx, wy, blood] of look.wounds) {
        const x = Math.trunc(cx - wt / 2) + wx % Math.max(Math.trunc(wt), 1), y = torsoY0 + 1 + wy % torsoH;
        if (x >= 0 && x < SW && y >= 0 && y < SH && img[(y * SW + x) * 4 + 3]) px(x, y, blood ? [110, 20, 20] : shade(shirt, 0.55));
      }
    } else if (p[1] === "arm") {
      const [dy, , x, sgn] = p, y0 = armY0 + dy, y1 = y0 + 6;
      rect(x - armW / 2, y0, x + armW / 2, y0 + 3, sleeve);
      rect(x - armW / 2, y0 + 3, x + armW / 2, y1, (look.long_sleeves && !zomb) ? sleeve : skin);
      rect(x - armW / 2, y1 - 1, x + armW / 2, y1, skin, false);
      if (sgn === 1) hand = [x, y1 - 1];
    } else rect(p[2] - 3, torsoY0 + 1, p[2] + 3, torsoY0 + 7, look.backpack);
  }
  if (anim === "atk" && hand && !zomb) {
    const k = rnd(t * 2), L = [3, 7, 4][k], ex = hand[0] + s * L, ey = hand[1] + c * L * 0.6 - (k === 1 ? 2 : 0);
    line(hand[0], hand[1], ex, ey, [125, 85, 45]); px(rnd(ex), rnd(ey), [170, 130, 80]);
  }
  let hw = Math.max(rnd(6 * Math.abs(c) + 5 * Math.abs(s)), 5);
  const hy0 = torsoY0 - 6 + headDy + (bob ? 1 : 0), hcx = cx + s * 0.6, hx0 = rnd(hcx - hw / 2), hair = look.hair, style = look.hair_style, face = c > 0.2;
  rect(hx0, hy0, hx0 + hw, hy0 + 6, skin);
  if (style === "long" && c < 0.5) { const bx = hcx - s * 1.5; rect(bx - (hw - 1) / 2, hy0 + 2, bx + (hw - 1) / 2, hy0 + 10, hair); rect(hx0, hy0, hx0 + hw, hy0 + 6, skin); }
  if (style !== "bald") {
    const col = style === "cap" ? look.cap : hair;
    for (let yy = 0; yy < 6; yy++) for (let xx = 0; xx < hw; xx++) {
      const rear = s * (xx - (hw - 1) / 2) < -0.4 && Math.abs(s) > 0.3;
      if (yy < 2 || c < -0.2 || rear) px(hx0 + xx, hy0 + yy, col);
    }
    if (style === "cap") {
      if (face) rect(hx0 - 1 + s, hy0 + 2, hx0 + hw + 1 + s, hy0 + 3, shade(col, 0.7), false);
      else if (Math.abs(s) > 0.5) rect(hx0 + hw, hy0 + 2, hx0 + hw + 2, hy0 + 3, shade(col, 0.7), false);
    }
  }
  if (face) for (const u of [-1.5, 1.5]) if (2.5 * c - u * s > -0.5) px(rnd(hcx + u * c + 2.5 * s - 0.5), hy0 + 3, zomb ? [150, 20, 20] : [25, 25, 30]);
  const a = new Uint8Array(SW * SH); for (let i = 0; i < a.length; i++) a[i] = img[i * 4 + 3] > 0 ? 1 : 0;
  const edge = [];
  for (let y = 0; y < SH; y++) for (let x = 0; x < SW; x++) {
    if (a[y * SW + x]) continue;
    if ((y > 0 && a[(y - 1) * SW + x]) || (y < SH - 1 && a[(y + 1) * SW + x]) || (x > 0 && a[y * SW + x - 1]) || (x < SW - 1 && a[y * SW + x + 1])) edge.push([x, y]);
  }
  for (const [x, y] of edge) px(x, y, [22, 20, 26]);
  return img;
}

function buildAtlas(look) {          // Uint8ClampedArray (VIEWS*SH) x (FRAMES*SW) x 4
  const W = FRAMES * SW, out = new Uint8ClampedArray(VIEWS * SH * W * 4), cache = new Map();
  VIEW_PHI.forEach(([phi, mirror], k) => {
    for (let f = 0; f < FRAMES; f++) {
      const key = phi + "_" + f; let fr = cache.get(key);
      if (!fr) { fr = f < WALK0 ? paint(look, phi, "idle", f * 0.5) : f < ATK0 ? paint(look, phi, "walk", (f - WALK0) / 4) : paint(look, phi, "atk", (f - ATK0) / 2); cache.set(key, fr); }
      for (let y = 0; y < SH; y++) for (let x = 0; x < SW; x++) {
        const sx = mirror ? SW - 1 - x : x, so = (y * SW + sx) * 4, d = ((k * SH + y) * W + f * SW + x) * 4;
        out[d] = fr[so]; out[d + 1] = fr[so + 1]; out[d + 2] = fr[so + 2]; out[d + 3] = fr[so + 3];
      }
    }
  });
  return out;
}
function viewIndex(heading) { return ((rnd(heading * 180 / Math.PI / 45) % 8) + 8) % 8; }
function frameIndex(moving, phase, atkLeft = 0, idleT = 0) {
  if (atkLeft > 0) return ATK0 + Math.min(2, Math.floor((1 - atkLeft / ATTACK_S) * 3));
  if (moving) return WALK0 + (Math.floor((phase % 1) * 4) % 4 + 4) % 4;
  return IDLE0 + Math.floor(idleT / 0.6) % 2;
}
