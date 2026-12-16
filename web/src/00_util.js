// ---------- Утиліти: ГВЧ, шум, відстані, купа, інтерполяція ----------
"use strict";

function hashSeed(str) {            // cyrb53 -> 32 біти
  let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
  for (let i = 0; i < str.length; i++) {
    const ch = str.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (h1 ^ h2) >>> 0;
}

class RNG {
  constructor(seed, tag) { this.s = hashSeed(seed + ":" + tag) >>> 0; }
  random() {                         // mulberry32
    let t = (this.s += 0x6D2B79F5) >>> 0;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  uniform(a, b) { return a + (b - a) * this.random(); }
  int(lo, hi) { return lo + Math.floor(this.random() * (hi - lo + 1)); }      // включно
  pick(arr) { return arr[Math.floor(this.random() * arr.length)]; }
  shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(this.random() * (i + 1)); const t = a[i]; a[i] = a[j]; a[j] = t; } return a; }
  perm(n) { const a = new Array(n); for (let i = 0; i < n; i++) a[i] = i; return this.shuffle(a); }
  poisson(lam) {
    if (lam <= 0) return 0;
    const L = Math.exp(-lam); let k = 0, p = 1;
    do { k++; p *= this.random(); } while (p > L);
    return k - 1;
  }
  normal() { let u = 0, v = 0; while (u === 0) u = this.random(); v = this.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
  // індекс за вагами (cdf будується один раз через makeCdf)
  weighted(w) { let tot = 0; for (let i = 0; i < w.length; i++) tot += w[i]; if (tot <= 0) return -1; let r = this.random() * tot; for (let i = 0; i < w.length; i++) { r -= w[i]; if (r < 0) return i; } return w.length - 1; }
}

function makeCdf(w) { const c = new Float64Array(w.length); let s = 0; for (let i = 0; i < w.length; i++) { s += w[i]; c[i] = s; } return c; }
function searchRight(cdf, v) { let lo = 0, hi = cdf.length; while (lo < hi) { const m = (lo + hi) >> 1; if (cdf[m] <= v) lo = m + 1; else hi = m; } return lo; }

function curve(points, d) {        // лінійна інтерполяція; поза межами - крайні значення
  if (d <= points[0][0]) return points[0][1];
  for (let i = 1; i < points.length; i++) {
    if (d <= points[i][0]) { const [x0, y0] = points[i - 1], [x1, y1] = points[i]; return y0 + (y1 - y0) * (d - x0) / (x1 - x0); }
  }
  return points[points.length - 1][1];
}
function curveMap(points, dist) { const o = new Float64Array(dist.length); for (let i = 0; i < dist.length; i++) o[i] = curve(points, dist[i]); return o; }

// ---------- Value noise ----------
function noiseLayer(rng, size, k) {
  const gw = k + 2, g = new Float64Array(gw * gw);
  for (let i = 0; i < g.length; i++) g[i] = rng.random();
  const ix = new Int32Array(size), tt = new Float64Array(size);
  for (let i = 0; i < size; i++) { const x = k * i / size; ix[i] = Math.floor(x); const t = x - ix[i]; tt[i] = t * t * (3 - 2 * t); }
  const out = new Float64Array(size * size);
  for (let y = 0; y < size; y++) {
    const r0 = ix[y] * gw, r1 = (ix[y] + 1) * gw, ty = tt[y];
    for (let x = 0; x < size; x++) {
      const c0 = ix[x], tx = tt[x];
      out[y * size + x] = (g[r0 + c0] * (1 - tx) + g[r0 + c0 + 1] * tx) * (1 - ty) + (g[r1 + c0] * (1 - tx) + g[r1 + c0 + 1] * tx) * ty;
    }
  }
  return out;
}
function valueNoise(rng, size, scale, octaves, persistence) {
  const out = new Float64Array(size * size);
  let amp = 1, total = 0;
  for (let o = 0; o < octaves; o++) {
    const l = noiseLayer(rng, size, Math.max(1, Math.floor(scale * 2 ** o)));
    for (let i = 0; i < out.length; i++) out[i] += amp * l[i];
    total += amp; amp *= persistence;
  }
  for (let i = 0; i < out.length; i++) out[i] /= total;
  return out;
}
function warpField(rng, field, n, amp, scale) {
  const dx = valueNoise(rng, n, scale, 3, 0.5), dy = valueNoise(rng, n, scale, 3, 0.5);
  const out = new Float64Array(n * n);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const i = y * n + x;
    const sx = Math.min(Math.max(x + (dx[i] - 0.5) * 2 * amp, 0), n - 1.001);
    const sy = Math.min(Math.max(y + (dy[i] - 0.5) * 2 * amp, 0), n - 1.001);
    const x0 = Math.floor(sx), y0 = Math.floor(sy), fx = sx - x0, fy = sy - y0, j = y0 * n + x0;
    out[i] = (field[j] * (1 - fx) + field[j + 1] * fx) * (1 - fy) + (field[j + n] * (1 - fx) + field[j + n + 1] * fx) * fy;
  }
  return out;
}
function quantile(arr, q) {          // arr: TypedArray; q 0..1 (лінійна інтерполяція як у numpy)
  const s = Float64Array.from(arr).sort();
  const pos = q * (s.length - 1), lo = Math.floor(pos), hi = Math.min(lo + 1, s.length - 1);
  return s[lo] + (s[hi] - s[lo]) * (pos - lo);
}

// ---------- Відстані: chamfer 2 проходи (1 / sqrt2) ----------
function distanceTransform(mask, w, h) {   // mask: Uint8Array (1 = джерело). Повертає Float32Array
  const d = new Float32Array(w * h), SQ = Math.SQRT2;
  for (let i = 0; i < d.length; i++) d[i] = mask[i] ? 0 : 1e9;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * w + x; let v = d[i];
    if (x > 0) v = Math.min(v, d[i - 1] + 1);
    if (y > 0) {
      v = Math.min(v, d[i - w] + 1);
      if (x > 0) v = Math.min(v, d[i - w - 1] + SQ);
      if (x < w - 1) v = Math.min(v, d[i - w + 1] + SQ);
    }
    d[i] = v;
  }
  for (let y = h - 1; y >= 0; y--) for (let x = w - 1; x >= 0; x--) {
    const i = y * w + x; let v = d[i];
    if (x < w - 1) v = Math.min(v, d[i + 1] + 1);
    if (y < h - 1) {
      v = Math.min(v, d[i + w] + 1);
      if (x < w - 1) v = Math.min(v, d[i + w + 1] + SQ);
      if (x > 0) v = Math.min(v, d[i + w - 1] + SQ);
    }
    d[i] = v;
  }
  return d;
}

// Розмиття рухомим середнім (як у Python: країв повторюється), кілька проходів
function blurAxis(a, w, h, r, horizontal) {
  const k = 2 * r + 1, out = new Float32Array(w * h);
  if (horizontal) {
    for (let y = 0; y < h; y++) {
      const base = y * w; let s = 0;
      for (let i = -r; i <= r; i++) s += a[base + Math.min(Math.max(i, 0), w - 1)];
      for (let x = 0; x < w; x++) {
        out[base + x] = s / k;
        s += a[base + Math.min(x + r + 1, w - 1)] - a[base + Math.max(x - r, 0)];
      }
    }
  } else {
    for (let x = 0; x < w; x++) {
      let s = 0;
      for (let i = -r; i <= r; i++) s += a[Math.min(Math.max(i, 0), h - 1) * w + x];
      for (let y = 0; y < h; y++) {
        out[y * w + x] = s / k;
        s += a[Math.min(y + r + 1, h - 1) * w + x] - a[Math.max(y - r, 0) * w + x];
      }
    }
  }
  return out;
}
function boxBlur(a, w, h, r, passes = 2) {
  if (r <= 0) return a;
  for (let p = 0; p < passes; p++) { a = blurAxis(a, w, h, r, false); a = blurAxis(a, w, h, r, true); }
  return a;
}

// ---------- A* (бінарна купа на typed arrays) ----------
const SQRT2 = Math.SQRT2;
const DIRS = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, SQRT2], [1, -1, SQRT2], [-1, 1, SQRT2], [-1, -1, SQRT2]];
function astar(cost, size, start, goal, hmin, hweight) {     // start/goal = [y, x]; повертає масив індексів y*size+x
  const n = size * size, gy = goal[0], gx = goal[1], s = start[0] * size + start[1], t = gy * size + gx;
  const g = new Float32Array(n).fill(Infinity), prev = new Int32Array(n).fill(-1), closed = new Uint8Array(n);
  let cap = 1 << 16, hf = new Float64Array(cap), hi = new Int32Array(cap), hn = 0;
  const hk = hmin * hweight;
  function push(f, i) {
    if (hn === cap) { cap *= 2; const nf = new Float64Array(cap), ni = new Int32Array(cap); nf.set(hf); ni.set(hi); hf = nf; hi = ni; }
    let c = hn++;
    while (c > 0) { const p = (c - 1) >> 1; if (hf[p] <= f) break; hf[c] = hf[p]; hi[c] = hi[p]; c = p; }
    hf[c] = f; hi[c] = i;
  }
  function pop() {
    const top = hi[0]; hn--;
    if (hn > 0) {
      const f = hf[hn], i = hi[hn]; let c = 0;
      for (;;) {
        let l = 2 * c + 1; if (l >= hn) break;
        if (l + 1 < hn && hf[l + 1] < hf[l]) l++;
        if (hf[l] >= f) break;
        hf[c] = hf[l]; hi[c] = hi[l]; c = l;
      }
      hf[c] = f; hi[c] = i;
    }
    return top;
  }
  g[s] = 0; push(0, s);
  while (hn > 0) {
    const i = pop();
    if (closed[i]) continue;
    if (i === t) break;
    closed[i] = 1;
    const y = (i / size) | 0, x = i - y * size, gi = g[i];
    for (let k = 0; k < 8; k++) {
      const d = DIRS[k], nx = x + d[0], ny = y + d[1];
      if (nx < 0 || ny < 0 || nx >= size || ny >= size) continue;
      const ni = ny * size + nx;
      if (closed[ni]) continue;
      const ng = gi + d[2] * cost[ni];
      if (ng < g[ni]) {
        g[ni] = ng; prev[ni] = i;
        const ax = Math.abs(nx - gx), ay = Math.abs(ny - gy);
        push(ng + (ax + ay + (SQRT2 - 2) * Math.min(ax, ay)) * hk, ni);
      }
    }
  }
  const path = []; let i = t;
  while (i !== -1) { path.push(i); i = prev[i]; }
  return path.reverse();
}
