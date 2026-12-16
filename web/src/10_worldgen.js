// ---------- Генерація світу (порт worldgen.py) ----------
const ROAD_NONE = 0, ROAD_MAIN = 1, ROAD_SIDE = 2, ROAD_STREET = 3, ROAD_DIRT = 4;
const BIOME_NAMES = CONFIG.BIOMES.map(b => b.name);
const CM = CONFIG.CELL_M;

class Base {
  constructor(x, y, radius, kind, elong, rot, harm) { this.x = x; this.y = y; this.radius = radius; this.kind = kind; this.elong = elong; this.rot = rot; this.harm = harm; }
  static from(o) { return new Base(o.x, o.y, o.radius, o.kind, o.elong, o.rot, o.harm); }
  edge(dx, dy) {
    const a = this.radius * Math.sqrt(this.elong), b = this.radius / Math.sqrt(this.elong);
    const th = Math.atan2(dy, dx), t = th - this.rot;
    const r = a * b / Math.sqrt((b * Math.cos(t)) ** 2 + (a * Math.sin(t)) ** 2);
    let m = 1;
    for (const [k, amp, ph] of this.harm) m += amp * Math.cos(k * th + ph);
    return r * Math.max(m, 0.55);
  }
  inside(dx, dy, shrink = 0) { return Math.hypot(dx, dy) <= this.edge(dx, dy) - shrink; }
  get reach() { let s = 0; for (const h of this.harm) s += h[1]; return Math.ceil(this.radius * Math.sqrt(this.elong) * (1 + s)) + 1; }
}

function randomShape(rng, kind, radius) {
  const sh = CONFIG.BASES.shape[kind];
  const elong = rng.uniform(sh.elong[0], sh.elong[1]);
  const ks = rng.shuffle([2, 3, 4, 5, 6]).slice(0, rng.int(sh.harmonics[0], sh.harmonics[1]));
  const harm = ks.map(k => [k, rng.uniform(sh.amp[0], sh.amp[1]) / (1 + 0.15 * (k - 2)), rng.uniform(0, 2 * Math.PI)]);
  return new Base(0, 0, radius, kind, elong, rng.uniform(0, Math.PI), harm);
}

const LAYERS = ["biomes", "bases", "roads", "buildings", "nature", "streets", "dirt"];

function waterMask(biome) {
  const ids = []; CONFIG.BIOMES.forEach((b, i) => { if (b.name === "water") ids.push(i); });
  const m = new Uint8Array(biome.length);
  for (let i = 0; i < biome.length; i++) if (ids.includes(biome[i])) m[i] = 1;
  return m;
}

function generateBiomes(rng, size) {
  const cfg = CONFIG.BIOME_NOISE;
  let noise = valueNoise(rng, size, cfg.scale, cfg.octaves, cfg.persistence);
  noise = warpField(rng, noise, size, CONFIG.WARP.biome.amp, CONFIG.WARP.biome.scale);
  const biome = new Uint8Array(size * size), taken = new Uint8Array(size * size);
  const wn = CONFIG.WATER_NOISE;
  CONFIG.BIOMES.forEach((b, i) => {
    if (!b.overlay) return;
    let n2 = valueNoise(rng, size, wn.scale, wn.octaves, wn.persistence);
    n2 = warpField(rng, n2, size, CONFIG.WARP.water.amp, CONFIG.WARP.water.scale);
    const thr = quantile(n2, b.percent / 100);
    for (let k = 0; k < n2.length; k++) if (n2[k] <= thr && !taken[k]) { biome[k] = i; taken[k] = 1; }
  });
  const land = []; CONFIG.BIOMES.forEach((b, i) => { if (!b.overlay) land.push(i); });
  const pcts = land.map(i => CONFIG.BIOMES[i].percent), tot = pcts.reduce((a, b) => a + b, 0);
  const vals = []; for (let k = 0; k < noise.length; k++) if (!taken[k]) vals.push(noise[k]);
  const arr = Float64Array.from(vals);
  const thr = []; let cum = 0;
  for (let i = 0; i < land.length - 1; i++) { cum += pcts[i] / tot; thr.push(quantile(arr, cum)); }
  for (let k = 0; k < noise.length; k++) {
    if (taken[k]) continue;
    let band = 0; while (band < thr.length && thr[band] <= noise[k]) band++;
    biome[k] = land[band];
  }
  return biome;
}

function placeBases(rng, biome) {
  const cfg = CONFIG.BASES, size = Math.sqrt(biome.length) | 0;
  const bw = BIOME_NAMES.map(n => cfg.biome_weight[n] || 0);
  const water = waterMask(biome);
  let anyWater = false; for (let i = 0; i < water.length; i++) if (water[i]) { anyWater = true; break; }
  const distWater = anyWater ? distanceTransform(water, size, size) : new Float32Array(size * size).fill(1e9);
  const dist = new Float64Array(size * size).fill(Infinity);
  const bases = [];
  const nTown = Math.min(cfg.town_count, cfg.max_count);
  const kinds = rng.shuffle([...Array(nTown).fill("town"), ...Array(cfg.max_count - nTown).fill("village")]);
  for (const kind of kinds) {
    const [r0, r1] = kind === "town" ? cfg.radius_cells_town : cfg.radius_cells;
    const r = rng.int(r0, r1), shape = randomShape(rng, kind, r), ext = shape.reach, e = Math.max(cfg.edge_margin, ext + 3);
    const w = new Float64Array(size * size);
    for (let y = e; y < size - e; y++) for (let x = e; x < size - e; x++) {
      const i = y * size + x;
      if (distWater[i] < ext) continue;
      let v = bw[biome[i]];
      if (v <= 0) continue;
      if (bases.length) {
        if (dist[i] < cfg.min_dist) continue;
        let ok = true;
        for (const ob of bases) if (Math.hypot(x - ob.x, y - ob.y) < ob.reach + ext * 0.8 + 4) { ok = false; break; }
        if (!ok) continue;
        v *= Math.pow(Math.min(Math.max(dist[i] / cfg.ref_dist, 0), 1), cfg.dist_power);
      }
      w[i] = v;
    }
    const idx = rng.weighted(w);
    if (idx < 0) break;
    shape.y = (idx / size) | 0; shape.x = idx % size;
    bases.push(shape);
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) { const d = Math.hypot(x - shape.x, y - shape.y), i = y * size + x; if (d < dist[i]) dist[i] = d; }
  }
  return bases;
}

function roadGraph(rng, bases, extra) {
  const n = bases.length; if (n < 2) return [];
  const d = (i, j) => Math.hypot(bases[i].x - bases[j].x, bases[i].y - bases[j].y);
  const inTree = new Set([0]), edges = [];
  while (inTree.size < n) {
    let best = null;
    for (const i of inTree) for (let j = 0; j < n; j++) if (!inTree.has(j)) { const dd = d(i, j); if (!best || dd < best[0]) best = [dd, i, j]; }
    edges.push([best[1], best[2]]); inTree.add(best[2]);
  }
  const used = new Set(edges.map(e => Math.min(e[0], e[1]) + "," + Math.max(e[0], e[1])));
  const rest = [];
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) if (!used.has(i + "," + j)) rest.push([d(i, j), i, j]);
  rest.sort((a, b) => a[0] - b[0]);
  const pool = rest.slice(0, Math.max(extra * 2, extra));
  if (pool.length && extra > 0) {
    const pick = rng.shuffle(pool.map((_, k) => k)).slice(0, Math.min(extra, pool.length));
    for (const k of pick) edges.push([pool[k][1], pool[k][2]]);
  }
  return edges;
}

function markPath(path, roads, cost, kind, discount) {
  for (const i of path) if (roads[i] === ROAD_NONE) { roads[i] = kind; cost[i] *= discount; }
}

function generateRoads(rng, biome, bases) {
  const cfg = CONFIG.ROADS, size = Math.sqrt(biome.length) | 0, N = size * size;
  const bc = BIOME_NAMES.map(n => cfg.biome_cost[n] ?? 3.0);
  const base = new Float64Array(N); let bmin = Infinity;
  for (let i = 0; i < N; i++) { base[i] = bc[biome[i]]; if (base[i] < bmin) bmin = base[i]; }
  const strength = cfg.noise_strength, disc = cfg.road_discount, hmin = bmin * (1 - strength) * disc, hw = cfg.astar_weight;
  const pathCost = () => { const n = valueNoise(rng, size, cfg.noise_scale, 3, 0.5); for (let i = 0; i < N; i++) n[i] = base[i] * (1 + strength * (n[i] - 0.5) * 2); return n; };
  const roads = new Uint8Array(N);
  for (const [i, j] of roadGraph(rng, bases, cfg.extra_edges)) {
    const a = bases[i], b = bases[j];
    markPath(astar(pathCost(), size, [a.y, a.x], [b.y, b.x], hmin, hw), roads, base, ROAD_MAIN, disc);
  }
  let any = false; for (let i = 0; i < N; i++) if (roads[i]) { any = true; break; }
  if (!any) return roads;
  const sw = BIOME_NAMES.map(n => cfg.side_biome_weight[n] || 0), [lo, hi] = cfg.side_len, m = cfg.side_margin;
  for (let s = 0; s < cfg.side_roads; s++) {
    const px = [], py = [];
    for (let i = 0; i < N; i++) if (roads[i]) { py.push((i / size) | 0); px.push(i % size); }
    const cand = [], w = [];
    for (let c = 0; c < 400; c++) {
      const cy = rng.int(m, size - m - 1), cx = rng.int(m, size - m - 1);
      let best = Infinity, bi = 0;
      for (let k = 0; k < px.length; k++) { const dy = cy - py[k], dx = cx - px[k], dd = dy * dy + dx * dx; if (dd < best) { best = dd; bi = k; } }
      const dmin = Math.sqrt(best);
      cand.push([cy, cx, bi]); w.push(sw[biome[cy * size + cx]] * ((dmin >= lo && dmin <= hi) ? 1 : 0));
    }
    const k = rng.weighted(w); if (k < 0) continue;
    const [cy, cx, bi] = cand[k];
    markPath(astar(pathCost(), size, [py[bi], px[bi]], [cy, cx], hmin, hw), roads, base, ROAD_SIDE, disc);
  }
  return roads;
}

function lineOffsets(rng, spacing, limit) {
  const pos = [0];
  for (const sign of [1, -1]) { let p = 0; for (;;) { p += sign * rng.int(spacing[0], spacing[1]); if (Math.abs(p) > limit) break; pos.push(p); } }
  return pos.sort((a, b) => a - b);
}
function paintSegment(roads, size, x0, y0, x1, y1) {
  if (y0 === y1) { const a = Math.max(Math.min(x0, x1), 0), b = Math.min(Math.max(x0, x1), size - 1); if (y0 < 0 || y0 >= size) return; for (let x = a; x <= b; x++) if (roads[y0 * size + x] === ROAD_NONE) roads[y0 * size + x] = ROAD_STREET; }
  else { const a = Math.max(Math.min(y0, y1), 0), b = Math.min(Math.max(y0, y1), size - 1); if (x0 < 0 || x0 >= size) return; for (let y = a; y <= b; y++) if (roads[y * size + x0] === ROAD_NONE) roads[y * size + x0] = ROAD_STREET; }
}
function edgeAlong(b, off, sign, horizontal, margin) {
  let last = 0;
  for (let t = 0; t <= b.reach; t++) { const dx = horizontal ? sign * t : off, dy = horizontal ? off : sign * t; if (b.inside(dx, dy, margin)) last = sign * t; }
  return last;
}
function baseStreets(rng, b, roads, size) {
  const cfg = CONFIG.STREETS, mg = cfg.margin, R = b.reach - mg;
  let axisH = null, xs, ys, keepExtra, keepStub;
  if (b.kind === "town") {
    const t = cfg.town; xs = lineOffsets(rng, t.spacing, R); ys = lineOffsets(rng, t.spacing, R); keepExtra = t.keep_extra; keepStub = t.keep_stub;
  } else {
    const v = cfg.village; axisH = rng.random() < 0.5; const offs = [0];
    const nb = rng.int(v.branches[0], v.branches[1]);
    for (let q = 0; q < nb; q++) { const o = rng.int(4, Math.max(5, R - 2) - 1) * (rng.random() < 0.5 ? -1 : 1); if (offs.every(p => Math.abs(o - p) >= 6)) offs.push(o); }
    offs.sort((a, c) => a - c);
    if (axisH) { xs = offs; ys = [0]; } else { xs = [0]; ys = offs; }
    keepExtra = 1.0; keepStub = v.keep_stub;
  }
  let nodes = new Set();
  xs.forEach((dx, i) => ys.forEach((dy, j) => { if (b.inside(dx, dy, mg)) nodes.add(i + "," + j); }));
  const parse = k => k.split(",").map(Number);
  if (nodes.size) {
    let c0 = null, bd = Infinity;
    for (const k of nodes) { const [i, j] = parse(k), d = xs[i] ** 2 + ys[j] ** 2; if (d < bd) { bd = d; c0 = k; } }
    const comp = new Set([c0]), stack = [c0];
    while (stack.length) { const [i, j] = parse(stack.pop()); for (const nb of [[i + 1, j], [i - 1, j], [i, j + 1], [i, j - 1]]) { const k = nb.join(","); if (nodes.has(k) && !comp.has(k)) { comp.add(k); stack.push(k); } } }
    nodes = comp;
  }
  const edges = [];
  for (const k of nodes) { const [i, j] = parse(k); if (nodes.has((i + 1) + "," + j)) edges.push([k, (i + 1) + "," + j]); if (nodes.has(i + "," + (j + 1))) edges.push([k, i + "," + (j + 1)]); }
  const parent = new Map([...nodes].map(n => [n, n]));
  const find = n => { while (parent.get(n) !== n) { parent.set(n, parent.get(parent.get(n))); n = parent.get(n); } return n; };
  const keep = [];
  for (const k of rng.perm(edges.length)) {
    const [a, c] = edges[k], ra = find(a), rc = find(c);
    if (ra !== rc) { parent.set(ra, rc); keep.push(edges[k]); } else if (rng.random() < keepExtra) keep.push(edges[k]);
  }
  for (const [a, c] of keep) { const [i1, j1] = parse(a), [i2, j2] = parse(c); paintSegment(roads, size, b.x + xs[i1], b.y + ys[j1], b.x + xs[i2], b.y + ys[j2]); }
  const stub = (x0, y0, x1, y1, always) => { if (always || rng.random() < keepStub) paintSegment(roads, size, b.x + x0, b.y + y0, b.x + x1, b.y + y1); };
  ys.forEach((dy, j) => {
    const row = [...nodes].map(parse).filter(p => p[1] === j).map(p => p[0]).sort((a, c) => a - c);
    if (row.length) { const always = axisH === true; stub(xs[row[0]], dy, edgeAlong(b, dy, -1, true, mg), dy, always); stub(xs[row[row.length - 1]], dy, edgeAlong(b, dy, 1, true, mg), dy, always); }
  });
  xs.forEach((dx, i) => {
    const col = [...nodes].map(parse).filter(p => p[0] === i).map(p => p[1]).sort((a, c) => a - c);
    if (col.length) { const always = axisH === false; stub(dx, ys[col[0]], dx, edgeAlong(b, dx, -1, false, mg), always); stub(dx, ys[col[col.length - 1]], dx, edgeAlong(b, dx, 1, false, mg), always); }
  });
}
function generateStreets(rng, bases, roads, size) { const r = roads.slice(); for (const b of bases) baseStreets(rng, b, r, size); return r; }

function baseDistance(bases, size) {
  const d = new Float64Array(size * size).fill(1e9);
  for (const b of bases) for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const dx = x - b.x, dy = y - b.y, v = Math.max(Math.hypot(dx, dy) - b.edge(dx, dy), 0), i = y * size + x;
    if (v < d[i]) d[i] = v;
  }
  return d;
}
function pickDoor(rng, roadPts, distHere, cy, cx, bx, by) {
  if (roadPts.length && distHere <= 15) {
    let bi = 0, bd = Infinity;
    for (let k = 0; k < roadPts.length; k++) { const dy = roadPts[k][0] - cy, dx = roadPts[k][1] - cx, d = dy * dy + dx * dx; if (d < bd) { bd = d; bi = k; } }
    const dx = (roadPts[bi][1] + 0.5) * CM - bx, dy = (roadPts[bi][0] + 0.5) * CM - by;
    return Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "E" : "W") : (dy > 0 ? "S" : "N");
  }
  return "NESW"[rng.int(0, 3)];
}

function placeBuildings(rng, biome, bases, roads) {
  const b = CONFIG.BUILD, size = Math.sqrt(biome.length) | 0, N = size * size, msize = size * CM, roadGap = b.road_gap_m;
  const distBase = baseDistance(bases, size), towns = bases.filter(x => x.kind === "town");
  const distTown = towns.length ? baseDistance(towns, size) : new Float64Array(N).fill(1e9);
  const roadMask = new Uint8Array(N), roadPts = [];
  for (let i = 0; i < N; i++) if (roads[i] > 0) { roadMask[i] = 1; roadPts.push([(i / size) | 0, i % size]); }
  const distRoad = roadPts.length ? distanceTransform(roadMask, size, size) : new Float32Array(N).fill(1e9);
  const water = waterMask(biome);
  const occRoad = new Uint8Array(msize * msize), occBld = new Uint8Array(msize * msize);
  for (let y = 0; y < msize; y++) for (let x = 0; x < msize; x++) { const i = ((y / CM) | 0) * size + ((x / CM) | 0); if (roadMask[i] || water[i]) occRoad[y * msize + x] = 1; }
  const any = (arr, x0, y0, x1, y1) => { for (let y = y0; y < y1; y++) { const r = y * msize; for (let x = x0; x < x1; x++) if (arr[r + x]) return true; } return false; };
  const buildings = [], stats = {};
  const kinds = Object.entries(CONFIG.BUILDINGS).sort((a, c) => a[1].count - c[1].count);
  for (const [kind, c] of kinds) {
    const bw = BIOME_NAMES.map(n => c.biome_weight[n] || 0), w = new Float64Array(N);
    for (let i = 0; i < N; i++) {
      let v = bw[biome[i]]; if (v <= 0) continue;
      v *= curve(c.base_curve, distBase[i]) * curve(c.road_curve, distRoad[i]);
      v *= 1 + (c.town_boost || 0) * curve(b.town_falloff, distTown[i]);
      w[i] = v;
    }
    const cdf = makeCdf(w); let placed = 0; const target = c.count;
    if (cdf[N - 1] > 0) {
      const [[w0, w1], [h0, h1]] = c.size; let tries = 0;
      while (placed < target && tries < target * b.attempts) {
        tries++;
        const idx = Math.min(searchRight(cdf, rng.random() * cdf[N - 1]), N - 1), cy = (idx / size) | 0, cx = idx % size;
        const px = Math.floor((cx + rng.random()) * CM), py = Math.floor((cy + rng.random()) * CM);
        const bwm = rng.int(w0, w1), bhm = rng.int(h0, h1), x0 = px - (bwm >> 1), y0 = py - (bhm >> 1);
        const gap = distTown[idx] === 0 ? b.town_gap_m : b.gap_m, m = Math.max(gap, roadGap);
        if (x0 - m < 0 || y0 - m < 0 || x0 + bwm + m > msize || y0 + bhm + m > msize) continue;
        if (any(occBld, x0 - gap, y0 - gap, x0 + bwm + gap, y0 + bhm + gap)) continue;
        if (any(occRoad, x0 - roadGap, y0 - roadGap, x0 + bwm + roadGap, y0 + bhm + roadGap)) continue;
        for (let y = y0; y < y0 + bhm; y++) occBld.fill(1, y * msize + x0, y * msize + x0 + bwm);
        buildings.push({ kind, x: x0, y: y0, w: bwm, h: bhm, door: pickDoor(rng, roadPts, distRoad[idx], cy, cx, x0 + bwm / 2, y0 + bhm / 2) });
        placed++;
      }
    }
    stats[kind] = [placed, target];
  }
  return { buildings, stats };
}

function doorCell(b, blocked, size) {
  const [px, py] = { N: [b.x + (b.w >> 1), b.y - 1], S: [b.x + (b.w >> 1), b.y + b.h + 1], W: [b.x - 1, b.y + (b.h >> 1)], E: [b.x + b.w + 1, b.y + (b.h >> 1)] }[b.door];
  const cy = Math.min(Math.max(Math.floor(py / CM), 0), size - 1), cx = Math.min(Math.max(Math.floor(px / CM), 0), size - 1);
  let best = null;
  for (let dy = -3; dy <= 3; dy++) for (let dx = -3; dx <= 3; dx++) {
    const y = cy + dy, x = cx + dx;
    if (y >= 0 && y < size && x >= 0 && x < size && !blocked[y * size + x]) { const d = dy * dy + dx * dx; if (!best || d < best[0]) best = [d, y, x]; }
  }
  return best ? [best[1], best[2]] : null;
}

function generateDirtRoads(rng, biome, bases, roads0, buildings) {
  const rc = CONFIG.ROADS, dc = CONFIG.DIRT, size = Math.sqrt(biome.length) | 0, N = size * size, roads = roads0.slice();
  const bc = BIOME_NAMES.map(n => rc.biome_cost[n] ?? 3.0), strength = rc.noise_strength, disc = rc.road_discount;
  const base = new Float64Array(N), blocked = new Uint8Array(N), water = waterMask(biome);
  for (let i = 0; i < N; i++) base[i] = roads[i] > 0 ? bc[biome[i]] * disc : bc[biome[i]];
  for (const b of buildings) for (let y = Math.floor(b.y / CM); y <= Math.floor((b.y + b.h - 1) / CM); y++) for (let x = Math.floor(b.x / CM); x <= Math.floor((b.x + b.w - 1) / CM); x++) blocked[y * size + x] = 1;
  let bmin = Infinity;
  for (let i = 0; i < N; i++) { if (water[i]) blocked[i] = 1; if (!blocked[i] && base[i] < bmin) bmin = base[i]; }
  const hmin = bmin * (1 - strength) * disc;
  for (let i = 0; i < N; i++) if (blocked[i]) base[i] = dc.blocked_cost;
  const hw = rc.astar_weight, distBase = baseDistance(bases, size), roadMask = new Uint8Array(N);
  for (let i = 0; i < N; i++) if (roads[i] > 0) roadMask[i] = 1;
  const distRoad = distanceTransform(roadMask, size, size), cands = [];
  for (const b of buildings) {
    const cy = Math.floor((b.y + (b.h >> 1)) / CM), cx = Math.floor((b.x + (b.w >> 1)) / CM), i = cy * size + cx;
    if (distBase[i] > 0 && distRoad[i] >= dc.min_road_dist) cands.push([distRoad[i], b]);
  }
  cands.sort((a, c) => a[0] - c[0]);
  let py = [], px = [];
  for (let i = 0; i < N; i++) if (roads[i] > 0) { py.push((i / size) | 0); px.push(i % size); }
  for (const [, b] of cands) {
    const start = doorCell(b, blocked, size);
    if (!start || !px.length) continue;
    let bd = Infinity, k = 0;
    for (let q = 0; q < px.length; q++) { const d = Math.hypot(py[q] - start[0], px[q] - start[1]); if (d < bd) { bd = d; k = q; } }
    if (bd <= 2) continue;
    const noise = valueNoise(rng, size, rc.noise_scale, 3, 0.5);
    for (let i = 0; i < N; i++) noise[i] = base[i] * (1 + strength * (noise[i] - 0.5) * 2);
    const path = astar(noise, size, start, [py[k], px[k]], hmin, hw);
    for (const i of path) if (roads[i] === ROAD_NONE) { roads[i] = ROAD_DIRT; base[i] *= disc; py.push((i / size) | 0); px.push(i % size); }
  }
  return roads;
}

function smoothClump(n, lo, hi, floor) { const t = Math.min(Math.max((n - lo) / (hi - lo), 0), 1); return floor + (1 - floor) * (t * t * (3 - 2 * t)); }

function placeNature(rng, biome, bases, roads, buildings) {
  const nc = CONFIG.NATURE, size = Math.sqrt(biome.length) | 0, N = size * size, tc = nc.tree_cell_m, k = CM / tc, F = size * k;
  const water = waterMask(biome);
  // зони без дерев: біля доріг і будівель
  const roadF = new Uint8Array(F * F);
  for (let y = 0; y < F; y++) for (let x = 0; x < F; x++) if (roads[((y / k) | 0) * size + ((x / k) | 0)] > 0) roadF[y * F + x] = 1;
  const dr = distanceTransform(roadF, F, F), clear = new Uint8Array(F * F);
  for (let i = 0; i < clear.length; i++) if (dr[i] * tc <= nc.road_clear_m) clear[i] = 1;
  const m = nc.building_clear_m;
  for (const b of buildings) {
    const y0 = Math.max(Math.floor((b.y - m) / tc), 0), y1 = Math.min(Math.floor((b.y + b.h + m) / tc) + 1, F), x0 = Math.max(Math.floor((b.x - m) / tc), 0), x1 = Math.min(Math.floor((b.x + b.w + m) / tc) + 1, F);
    for (let y = y0; y < y1; y++) clear.fill(1, y * F + x0, y * F + x1);
  }
  // густина дерев
  const zone = new Float32Array(N).fill(1);
  for (const b of bases) for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) if (b.inside(x - b.x, y - b.y)) zone[y * size + x] = nc.base_factor[b.kind];
  const tb = BIOME_NAMES.map(n => nc.tree_biome[n] || 0);
  let dens = new Float32Array(F * F);
  for (let y = 0; y < F; y++) for (let x = 0; x < F; x++) { const i = ((y / k) | 0) * size + ((x / k) | 0); dens[y * F + x] = tb[biome[i]] * zone[i]; }
  dens = boxBlur(dens, F, F, Math.floor(nc.blur_m / tc));
  const clump = valueNoise(rng, F, nc.clump_scale, 4, 0.55);
  for (let y = 0; y < F; y++) for (let x = 0; x < F; x++) {
    const i = y * F + x;
    if (water[((y / k) | 0) * size + ((x / k) | 0)] || clear[i]) { dens[i] = 0; continue; }
    dens[i] *= smoothClump(clump[i], nc.clump_range[0], nc.clump_range[1], nc.clump_floor);
  }
  const msz = size * CM - 0.5, [r0, r1] = nc.tree_radius, tl = [];
  for (let y = 0; y < F; y++) for (let x = 0; x < F; x++) {
    if (rng.random() < nc.tree_max_p * dens[y * F + x]) {
      const tx = Math.min(Math.round((x + rng.random()) * tc * 2) / 2, msz), ty = Math.min(Math.round((y + rng.random()) * tc * 2) / 2, msz);
      if (water[Math.floor(ty / CM) * size + Math.floor(tx / CM)]) { rng.random(); continue; }
      tl.push(tx, ty, r0 + (r1 - r0) * rng.random());
    }
  }
  const trees = Float32Array.from(tl);
  // каміння
  const distBase = baseDistance(bases, size), rb = BIOME_NAMES.map(n => nc.rock_biome[n] || 0);
  const rn = valueNoise(rng, size, nc.rock_clump_scale, 3, 0.55), rl = [], [q0, q1] = nc.rock_radius;
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const i = y * size + x, w = rb[biome[i]] * curve(nc.rock_base_curve, distBase[i]) * smoothClump(rn[i], nc.rock_clump_range[0], nc.rock_clump_range[1], nc.rock_clump_floor);
    const cnt = rng.poisson(nc.rock_rate * w);
    for (let c = 0; c < cnt; c++) {
      const rx = Math.min(Math.round((x + rng.random()) * CM * 2) / 2, msz), ry = Math.min(Math.round((y + rng.random()) * CM * 2) / 2, msz), rr = q0 + (q1 - q0) * rng.random() ** 3;
      const ci = Math.min(Math.max(Math.floor(ry / tc), 0), F - 1) * F + Math.min(Math.max(Math.floor(rx / tc), 0), F - 1);
      if (!clear[ci]) rl.push(rx, ry, rr);
    }
  }
  return { trees, rocks: Float32Array.from(rl) };
}

function generateWorld(seed, progress) {
  const step = (f, t) => progress && progress(f, t);
  const R = {}; LAYERS.forEach(n => R[n] = new RNG(seed, n));
  const size = CONFIG.MAP_CELLS;
  step(0.02, "Біоми й озера...");
  const biome = generateBiomes(R.biomes, size);
  step(0.12, "Бази...");
  const bases = placeBases(R.bases, biome);
  step(0.18, "Дороги між базами...");
  let roads = generateRoads(R.roads, biome, bases);
  step(0.45, "Вулиці...");
  roads = generateStreets(R.streets, bases, roads, size);
  step(0.50, "Будівлі...");
  const { buildings, stats } = placeBuildings(R.buildings, biome, bases, roads);
  step(0.70, "Ґрунтові дороги...");
  roads = generateDirtRoads(R.dirt, biome, bases, roads, buildings);
  step(0.88, "Дерева й каміння...");
  const { trees, rocks } = placeNature(R.nature, biome, bases, roads, buildings);
  step(1.0, "Готово");
  return { seed, size, biome, bases, roads, buildings, stats, trees, rocks };
}
