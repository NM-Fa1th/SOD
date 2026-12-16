// ---------- Інтер'єри й лут надворі (порт interiors.py і outdoor.py) ----------
const ICELL = 0.5, FREE = 0, WALL = 1, FURN = 2;
// назва: [ширина, висота в клітинках, колір, тип лута]
const CATALOG = {
  bed: [3, 4, [205, 170, 175], null], wardrobe: [3, 1, [130, 95, 60], "wardrobe"], dresser: [2, 1, [150, 110, 70], "dresser"],
  couch: [5, 2, [120, 130, 160], null], table: [4, 3, [165, 125, 80], null], tv: [2, 1, [60, 60, 70], null],
  fridge: [2, 2, [225, 230, 235], "fridge"], cupboard: [3, 1, [150, 115, 75], "cupboard"], counter: [5, 2, [190, 190, 195], "counter"],
  tub: [4, 2, [210, 225, 235], null], toilet: [1, 1, [235, 235, 235], null], shelf: [6, 1, [110, 120, 140], "shelf"],
  crate: [2, 2, [150, 120, 70], "crate"], bag: [2, 1, [105, 85, 60], "bag"],
};
const FLOOR_COLORS = { living: [190, 165, 130], kitchen: [200, 205, 210], bedroom: [215, 190, 195], bath: [190, 220, 230], storage: [160, 155, 150], shop: [205, 200, 190], pharmacy: [215, 225, 225], warehouse: [150, 150, 145], office: [185, 170, 140], camp: [170, 150, 110] };

function rectsFromMask(mask, W, H) {   // мінімум прямокутників, що покривають клітинки маски (x0,y0,x1,y1)
  const out = [], open = new Map();
  for (let y = 0; y <= H; y++) {
    const runs = new Set();
    if (y < H) {
      let x = 0;
      while (x < W) { if (mask[y * W + x]) { let e = x; while (e < W && mask[y * W + e]) e++; runs.add(x + "," + e); x = e; } else x++; }
    }
    for (const key of [...open.keys()]) if (!runs.has(key)) { const [a, b] = key.split(",").map(Number); out.push([a, open.get(key), b, y]); open.delete(key); }
    for (const key of runs) if (!open.has(key)) open.set(key, y);
  }
  return out;
}

function forbidden(doorways, x0, y0, x1, y1, axis) {
  const bad = new Set();
  for (const [orient, fixed, lo, hi] of doorways) {
    if (axis === "v" && orient === "h" && (fixed === y0 - 1 || fixed === y1)) for (let c = lo - 1; c <= hi + 1; c++) bad.add(c);
    if (axis === "h" && orient === "v" && (fixed === x0 - 1 || fixed === x1)) for (let c = lo - 1; c <= hi + 1; c++) bad.add(c);
  }
  return bad;
}

function splitRooms(rng, grid, W, H, kind, doorways) {
  const cfg = CONFIG.INTERIOR, plan = cfg.plan[kind], mr = cfg.min_room_cells, dc = cfg.door_cells, leaves = [];
  function rec(x0, y0, x1, y1, depth) {
    const w = x1 - x0, h = y1 - y0, canV = w >= 2 * mr + 1, canH = h >= 2 * mr + 1;
    if (depth >= plan.splits || !(canV || canH) || w * h / 4 < plan.min_area || rng.random() > plan.p) { leaves.push([x0, y0, x1, y1]); return; }
    let axes = [];
    if (canV) axes.push("v"); if (canH) axes.push("h");
    if (axes.length === 2) axes = ((w >= h) === (rng.random() < 0.75)) ? ["v", "h"] : ["h", "v"];
    for (const axis of axes) {
      let lo, hi, cand = [];
      if (axis === "v") { lo = x0 + mr; hi = x1 - mr - 1; } else { lo = y0 + mr; hi = y1 - mr - 1; }
      const bad = forbidden(doorways, x0, y0, x1, y1, axis);
      for (let c = lo; c <= hi; c++) if (!bad.has(c)) cand.push(c);
      if (!cand.length) continue;
      const mid = (lo + hi) / 2;
      cand.sort((a, b) => Math.abs(a - mid) - Math.abs(b - mid));
      const c = cand[rng.int(0, Math.max(1, Math.min(cand.length, 5)) - 1)];
      if (axis === "v") {
        const g0 = rng.int(y0 + 1, y1 - dc - 1);
        for (let y = y0; y < y1; y++) grid[y * W + c] = WALL;
        for (let y = g0; y < g0 + dc; y++) grid[y * W + c] = FREE;
        doorways.push(["v", c, g0, g0 + dc - 1]);
        rec(x0, y0, c, y1, depth + 1); rec(c + 1, y0, x1, y1, depth + 1);
      } else {
        const g0 = rng.int(x0 + 1, x1 - dc - 1);
        for (let x = x0; x < x1; x++) grid[c * W + x] = WALL;
        for (let x = g0; x < g0 + dc; x++) grid[c * W + x] = FREE;
        doorways.push(["h", c, g0, g0 + dc - 1]);
        rec(x0, y0, x1, c, depth + 1); rec(x0, c + 1, x1, y1, depth + 1);
      }
      return;
    }
    leaves.push([x0, y0, x1, y1]);
  }
  rec(1, 1, W - 1, H - 1, 0);
  return leaves;
}

function roomTypes(kind, rooms, doorRoom) {
  const area = rooms.map(r => (r[2] - r[0]) * (r[3] - r[1]));
  let types = new Array(rooms.length).fill(null);
  if (kind === "house" || kind === "farm") {
    types[doorRoom] = "living";
    const order = ["bedroom", "kitchen", "bedroom", "bath", "storage", "storage"];
    const rest = rooms.map((_, i) => i).filter(i => i !== doorRoom).sort((a, b) => area[b] - area[a]);
    rest.forEach((i, k) => { types[i] = order[Math.min(k, order.length - 1)]; });
  } else {
    const main = { shop: "shop", pharmacy: "pharmacy", warehouse: "warehouse", gas: "shop", camping: "camp" }[kind];
    const side = kind === "warehouse" ? "office" : "storage";
    types = rooms.map((_, i) => i === doorRoom ? main : side);
  }
  return types;
}

function rollLoot(rng, table) {
  let loot = {};
  for (let t = 0; t < 3; t++) {
    loot = {};
    for (const [res, lo, hi, p] of table) if (rng.random() < p) { const n = rng.int(lo, hi); if (n) loot[res] = (loot[res] || 0) + n; }
    if (Object.keys(loot).length) break;
  }
  return loot;
}

function buildInterior(rng, b) {
  const dc = CONFIG.INTERIOR.door_cells, W = b.w * 2, H = b.h * 2, grid = new Uint8Array(W * H);
  for (let x = 0; x < W; x++) { grid[x] = WALL; grid[(H - 1) * W + x] = WALL; }
  for (let y = 0; y < H; y++) { grid[y * W] = WALL; grid[y * W + W - 1] = WALL; }
  const cx = W >> 1, cy = H >> 1; let doorways, inside;
  if (b.door === "N") { for (let x = cx - 1; x < cx - 1 + dc; x++) grid[x] = FREE; doorways = [["h", 0, cx - 1, cx - 2 + dc]]; inside = [1, cx]; }
  else if (b.door === "S") { for (let x = cx - 1; x < cx - 1 + dc; x++) grid[(H - 1) * W + x] = FREE; doorways = [["h", H - 1, cx - 1, cx - 2 + dc]]; inside = [H - 2, cx]; }
  else if (b.door === "W") { for (let y = cy - 1; y < cy - 1 + dc; y++) grid[y * W] = FREE; doorways = [["v", 0, cy - 1, cy - 2 + dc]]; inside = [cy, 1]; }
  else { for (let y = cy - 1; y < cy - 1 + dc; y++) grid[y * W + W - 1] = FREE; doorways = [["v", W - 1, cy - 1, cy - 2 + dc]]; inside = [cy, W - 2]; }
  const rooms = splitRooms(rng, grid, W, H, b.kind, doorways);
  const doorRoom = rooms.findIndex(r => r[0] <= inside[1] && inside[1] < r[2] && r[1] <= inside[0] && inside[0] < r[3]);
  const types = roomTypes(b.kind, rooms, doorRoom);

  const reserved = new Uint8Array(W * H);
  const mark = (y0, y1, x0, x1) => { for (let y = Math.max(y0, 0); y < Math.min(y1, H); y++) for (let x = Math.max(x0, 0); x < Math.min(x1, W); x++) reserved[y * W + x] = 1; };
  for (const [orient, fixed, lo, hi] of doorways) { if (orient === "h") mark(fixed - 3, fixed + 4, lo - 3, hi + 4); else mark(lo - 3, hi + 4, fixed - 3, fixed + 4); }
  const placed = [];
  const areaFree = (x, y, w, h) => { for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) { if (grid[yy * W + xx] !== FREE || reserved[yy * W + xx]) return false; } return true; };
  const fill = (x, y, w, h, v) => { for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) grid[yy * W + xx] = v; };
  function tryPut(room, name) {
    const [rw, rh] = CATALOG[name], [x0, y0, x1, y1] = room;
    for (let t = 0; t < 14; t++) {
      const sd = rng.int(0, 3), w = sd < 2 ? rw : rh, h = sd < 2 ? rh : rw;
      if (x1 - x0 < w || y1 - y0 < h) continue;
      let x, y;
      if (sd === 0) { x = rng.int(x0, x1 - w); y = y0; } else if (sd === 1) { x = rng.int(x0, x1 - w); y = y1 - h; }
      else if (sd === 2) { x = x0; y = rng.int(y0, y1 - h); } else { x = x1 - w; y = rng.int(y0, y1 - h); }
      if (areaFree(x, y, w, h)) { fill(x, y, w, h, FURN); placed.push([name, x, y, w, h]); return true; }
    }
    return false;
  }
  function lattice(room, name, px, py, margin = 4) {
    const [rw, rh] = CATALOG[name], [x0, y0, x1, y1] = room;
    for (let y = y0 + margin; y < y1 - margin - rh + 1; y += py) for (let x = x0 + margin; x < x1 - margin - rw + 1; x += px)
      if (areaFree(x, y, rw, rh)) { fill(x, y, rw, rh, FURN); placed.push([name, x, y, rw, rh]); }
  }
  const put = (room, name, lo, hi) => { const n = rng.int(lo, hi === undefined ? lo : hi); for (let i = 0; i < n; i++) tryPut(room, name); };
  rooms.forEach((room, ri) => {
    const typ = types[ri];
    if (typ === "living") { put(room, "couch", 1); put(room, "table", 1); put(room, "tv", 1); put(room, "cupboard", 0, 1); }
    else if (typ === "kitchen") { put(room, "fridge", 1); put(room, "counter", 1); put(room, "cupboard", 1, 2); put(room, "table", 0, 1); }
    else if (typ === "bedroom") { put(room, "bed", 1, 2); put(room, "wardrobe", 1); put(room, "dresser", 0, 1); }
    else if (typ === "bath") { put(room, "tub", 1); put(room, "toilet", 1); }
    else if (typ === "storage") { put(room, "crate", 2, 5); put(room, "shelf", 0, 2); }
    else if (typ === "shop" || typ === "pharmacy") { put(room, "shelf", 3, 6); put(room, "counter", 1); if (room[2] - room[0] >= 14 && room[3] - room[1] >= 12) lattice(room, "shelf", 9, 6); }
    else if (typ === "warehouse") { put(room, "shelf", 3, 5); lattice(room, "crate", 6, 6); }
    else if (typ === "office") { put(room, "table", 1); put(room, "cupboard", 1); put(room, "crate", 0, 1); }
    else if (typ === "camp") { put(room, "bed", 2); put(room, "crate", 1, 2); put(room, "bag", 1, 2); }
  });

  function reachable() {
    const seen = new Uint8Array(W * H), q = [inside[0] * W + inside[1]]; seen[q[0]] = 1;
    for (let h = 0; h < q.length; h++) {
      const i = q[h], y = (i / W) | 0, x = i - y * W;
      for (const [dy, dx] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const yy = y + dy, xx = x + dx;
        if (yy >= 0 && yy < H && xx >= 0 && xx < W && !seen[yy * W + xx] && grid[yy * W + xx] === FREE) { seen[yy * W + xx] = 1; q.push(yy * W + xx); }
      }
    }
    return seen;
  }
  function ok(seen) {
    for (const [orient, fixed, lo, hi] of doorways) for (let c = lo; c <= hi; c++) { const i = orient === "h" ? fixed * W + c : c * W + fixed; if (grid[i] === FREE && !seen[i]) return false; }
    for (const [name, x, y, w, h] of placed) if (CATALOG[name][3]) {
      let any = false;
      for (let yy = Math.max(y - 1, 0); yy < Math.min(y + h + 1, H) && !any; yy++) for (let xx = Math.max(x - 1, 0); xx < Math.min(x + w + 1, W); xx++) if (seen[yy * W + xx]) { any = true; break; }
      if (!any) return false;
    }
    return true;
  }
  const lc = CONFIG.LOOT_COUNT, area = b.w * b.h;
  const mean = lc.kind_mean[b.kind] || lc.tiers.find(t => area < t[0])[1];
  const nLoot = rng.random() < lc.empty_p ? 0 : 1 + rng.poisson(Math.max(mean / (1 - lc.empty_p) - 1, 0));
  const extra = (b.kind === "house" || b.kind === "farm") ? ["cupboard", "crate", "dresser", "bag"] : b.kind === "camping" ? ["bag", "crate"] : ["crate", "shelf", "cupboard", "bag"];
  for (let t = 0; t < 40; t++) {
    if (placed.filter(p => CATALOG[p[0]][3]).length >= nLoot) break;
    tryPut(rooms[rng.int(0, rooms.length - 1)], extra[rng.int(0, extra.length - 1)]);
  }
  while (placed.length && !ok(reachable())) { const [, x, y, w, h] = placed.pop(); fill(x, y, w, h, FREE); }

  const wallMask = new Uint8Array(W * H); for (let i = 0; i < wallMask.length; i++) wallMask[i] = grid[i] === WALL ? 1 : 0;
  const it = { walls: [], rooms: [], furn: [] };
  for (const [x0, y0, x1, y1] of rectsFromMask(wallMask, W, H)) it.walls.push([b.x + x0 * ICELL, b.y + y0 * ICELL, b.x + x1 * ICELL, b.y + y1 * ICELL]);
  rooms.forEach(([x0, y0, x1, y1], i) => it.rooms.push([b.x + x0 * ICELL, b.y + y0 * ICELL, b.x + x1 * ICELL, b.y + y1 * ICELL, types[i]]));
  const cont = []; placed.forEach((p, i) => { if (CATALOG[p[0]][3]) cont.push(i); });
  const chosen = new Set(rng.shuffle(cont).slice(0, nLoot));
  placed.forEach(([name, x, y, w, h], idx) => {
    const key = CATALOG[name][3]; let loot = null;
    if (key && chosen.has(idx)) loot = rollLoot(rng, CONFIG.LOOT[key + "_" + b.kind] || CONFIG.LOOT[key]);
    it.furn.push({ kind: name, x0: b.x + x * ICELL, y0: b.y + y * ICELL, x1: b.x + (x + w) * ICELL, y1: b.y + (y + h) * ICELL, loot, searched: false, color: null, solid: true });
  });
  return it;
}
function buildAllInteriors(world) { return world.buildings.map((b, i) => buildInterior(new RNG(world.seed, "int" + i), b)); }

// ---------- Лут просто неба ----------
const CAR_COLORS = [[150, 40, 40], [60, 80, 120], [150, 150, 150], [200, 190, 120], [70, 100, 70], [40, 40, 45], [170, 110, 50]];
const BAG_COLORS = [[105, 85, 60], [70, 90, 70], [110, 60, 50], [60, 70, 100], [130, 110, 60]];
const OSIZES = { car: [4.4, 2.0], van: [5.2, 2.2], bag: [0.9, 0.6], dumpster: [2.0, 1.2], crate_out: [1.2, 1.2] };

function buildOutdoor(world) {
  const cfg = CONFIG.OUTDOOR, rng = new RNG(world.seed, "outdoor"), size = world.size * CM, water = waterMask(world.biome), roads = world.roads, cells = world.size;
  const items = [], B = world.buildings.map(b => [b.x, b.y, b.x + b.w, b.y + b.h]);
  const doors = world.buildings.map(b => { const mx = b.x + b.w / 2, my = b.y + b.h / 2; return { N: [mx, b.y], S: [mx, b.y + b.h], W: [b.x, my], E: [b.x + b.w, my] }[b.door]; });
  // дерева й каміння, відсортовані за x, для перевірки перетинів
  const sortT = (arr) => { const n = arr.length / 3, idx = Array.from({ length: n }, (_, i) => i).sort((a, b) => arr[a * 3] - arr[b * 3]); const o = new Float32Array(arr.length); idx.forEach((s, d) => { o[d * 3] = arr[s * 3]; o[d * 3 + 1] = arr[s * 3 + 1]; o[d * 3 + 2] = arr[s * 3 + 2]; }); return o; };
  const T = sortT(world.trees), R = sortT(world.rocks), placed = [];
  const lower = (a, v) => { let lo = 0, hi = a.length / 3; while (lo < hi) { const m = (lo + hi) >> 1; if (a[m * 3] < v) lo = m + 1; else hi = m; } return lo; };
  function free(x0, y0, x1, y1) {
    if (x0 < 1 || y0 < 1 || x1 > size - 1 || y1 > size - 1) return false;
    for (const [px, py] of [[x0, y0], [x1, y0], [x0, y1], [x1, y1], [(x0 + x1) / 2, (y0 + y1) / 2]]) if (water[Math.floor(py / CM) * cells + Math.floor(px / CM)]) return false;
    for (const b of B) if (b[0] - 1.2 < x1 && x0 < b[2] + 1.2 && b[1] - 1.2 < y1 && y0 < b[3] + 1.2) return false;
    const d = cfg.door_clear_m;
    for (const [dx, dy] of doors) if (dx > x0 - d && dx < x1 + d && dy > y0 - d && dy < y1 + d) return false;
    for (const p of placed) if (p[0] - 0.5 < x1 && x0 < p[2] + 0.5 && p[1] - 0.5 < y1 && y0 < p[3] + 0.5) return false;
    for (const [arr, pad, rock] of [[T, 0.6, false], [R, 0, true]]) {
      for (let i = lower(arr, x0 - 4); i < arr.length / 3 && arr[i * 3] <= x1 + 4; i++) {
        const r = rock ? arr[i * 3 + 2] * 0.9 : pad, dx = Math.min(Math.max(arr[i * 3], x0), x1) - arr[i * 3], dy = Math.min(Math.max(arr[i * 3 + 1], y0), y1) - arr[i * 3 + 1];
        if (dx * dx + dy * dy < r * r) return false;
      }
    }
    return true;
  }
  function add(kind, cx, cy, horizontal, table) {
    let [w, h] = OSIZES[kind]; if (!horizontal) [w, h] = [h, w];
    const x0 = cx - w / 2, y0 = cy - h / 2, x1 = cx + w / 2, y1 = cy + h / 2;
    if (!free(x0, y0, x1, y1)) return false;
    const col = (kind === "car" || kind === "van") ? rng.pick(CAR_COLORS) : kind === "bag" ? rng.pick(BAG_COLORS) : null;
    items.push({ kind, x0, y0, x1, y1, loot: rollLoot(rng, CONFIG.LOOT[table]), searched: false, color: col, solid: kind !== "bag" });
    placed.push([x0, y0, x1, y1]);
    return true;
  }
  const carAt = (cx, cy, hz) => add(rng.random() < 0.2 ? "van" : "car", cx, cy, hz, "car");
  const rp = [], rw = [];
  for (let i = 0; i < roads.length; i++) if (roads[i]) { rp.push(i); rw.push(cfg.car_road_weight[roads[i]] || 0); }
  if (rp.length) {
    const cdf = makeCdf(rw); let nCars = 0;
    for (let t = 0; t < cfg.cars * 3 && nCars < cfg.cars; t++) {
      const i = rp[Math.min(searchRight(cdf, rng.random() * cdf[cdf.length - 1]), rp.length - 1)], y = (i / cells) | 0, x = i % cells;
      const g = (yy, xx) => roads[Math.min(Math.max(yy, 0), cells - 1) * cells + Math.min(Math.max(xx, 0), cells - 1)] > 0 ? 1 : 0;
      const horiz = g(y, x - 1) + g(y, x + 1) >= g(y - 1, x) + g(y + 1, x);
      if (carAt((x + rng.random()) * CM, (y + rng.random()) * CM, horiz)) nCars++;
    }
  }
  function* ring(b, lo, hi) {
    for (let t = 0; t < 12; t++) {
      const ang = rng.random() * 2 * Math.PI, cx = b.x + b.w / 2, cy = b.y + b.h / 2, dx = Math.cos(ang), dy = Math.sin(ang);
      const tt = Math.min((b.w / 2) / Math.max(Math.abs(dx), 1e-6), (b.h / 2) / Math.max(Math.abs(dy), 1e-6)) + rng.uniform(lo, hi);
      yield [cx + dx * tt, cy + dy * tt];
    }
  }
  function around(b, n, kind, table, lo, hi) { let done = 0; for (const [px, py] of ring(b, lo, hi)) { if (done >= n) break; if (add(kind, px, py, rng.random() < 0.5, table)) done++; } }
  for (const b of world.buildings) {
    if (b.kind === "gas") around(b, rng.int(cfg.cars_per_gas[0], cfg.cars_per_gas[1]), "car", "car", 3, 9);
    if (b.kind === "gas" || b.kind === "warehouse" || b.kind === "farm") around(b, rng.int(cfg.crates_per_site[0], cfg.crates_per_site[1]), "crate_out", "crate_out", 1.5, 4);
    if (b.kind === "camping") around(b, rng.int(cfg.bags_per_camp[0], cfg.bags_per_camp[1]), "bag", "bag", 1, 3.5);
  }
  const homes = world.buildings.filter(b => b.kind === "house" || b.kind === "shop" || b.kind === "pharmacy");
  let nd = 0;
  for (const k of rng.perm(homes.length)) {
    if (nd >= cfg.dumpsters) break;
    for (const [px, py] of ring(homes[k], 1.2, 3.5)) if (add("dumpster", px, py, rng.random() < 0.5, "dumpster")) { nd++; break; }
  }
  const ok = []; for (const i of rp) if (roads[i] !== 3) ok.push(i);
  const bagCap = cfg.bags_random + Math.floor(3 * world.buildings.length / 10);
  for (let t = 0; t < cfg.bags_random * 4 && ok.length; t++) {
    if (items.filter(f => f.kind === "bag").length >= bagCap) break;
    const i = rng.pick(ok), y = (i / cells) | 0, x = i % cells;
    add("bag", (x + rng.random()) * CM + rng.uniform(-8, 8), (y + rng.random()) * CM + rng.uniform(-8, 8), rng.random() < 0.5, "bag");
  }
  items.sort((a, b) => a.x0 - b.x0);
  return items;
}

// ---------- Картинка мапи (порт render.py) ----------
function renderMap(world, scale = 2) {
  const n = world.size * scale, img = new Uint8ClampedArray(n * n * 4), ppm = scale / CM;
  const pal = CONFIG.BIOMES.map(b => b.color), RC = { 1: [205, 205, 200], 2: [166, 132, 86], 3: [232, 232, 226], 4: [128, 94, 56] };
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const c = pal[world.biome[((y / scale) | 0) * world.size + ((x / scale) | 0)]], o = (y * n + x) * 4; img[o] = c[0]; img[o + 1] = c[1]; img[o + 2] = c[2]; img[o + 3] = 255; }
  const set = (x, y, c) => { if (x < 0 || y < 0 || x >= n || y >= n) return; const o = (y * n + x) * 4; img[o] = c[0]; img[o + 1] = c[1]; img[o + 2] = c[2]; };
  const mul = (x, y, k) => { const o = (y * n + x) * 4; img[o] *= k; img[o + 1] *= k; img[o + 2] *= k; };
  const T = world.trees, [r0, r1] = CONFIG.NATURE.tree_radius;
  for (let i = 0; i < T.length; i += 3) { const x = Math.min(Math.floor(T[i] * ppm), n - 1), y = Math.min(Math.floor(T[i + 1] * ppm), n - 1); mul(x, y, 0.5 + 0.22 * (T[i + 2] - r0) / (r1 - r0)); }
  const Rk = world.rocks; for (let i = 0; i < Rk.length; i += 3) set(Math.min(Math.floor(Rk[i] * ppm), n - 1), Math.min(Math.floor(Rk[i + 1] * ppm), n - 1), [128, 128, 134]);
  for (const b of world.bases) {
    const col = b.kind === "town" ? [150, 60, 200] : [210, 60, 50], cx = (b.x + 0.5) * scale, cy = (b.y + 0.5) * scale, ext = b.reach * scale + 2;
    for (let y = Math.max(0, Math.floor(cy - ext)); y < Math.min(n, cy + ext); y++) for (let x = Math.max(0, Math.floor(cx - ext)); x < Math.min(n, cx + ext); x++) {
      const dx = x - cx, dy = y - cy, d = Math.hypot(dx, dy), r = b.edge(dx, dy) * scale;
      if (d <= r) { const o = (y * n + x) * 4; if (d > r - 1.5) { set(x, y, col); } else { for (let c = 0; c < 3; c++) img[o + c] = img[o + c] * 0.75 + col[c] * 0.25; } }
    }
  }
  const rd = world.roads, S = world.size;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const v = rd[((y / scale) | 0) * S + ((x / scale) | 0)]; if (v === 2 || v === 4 || v === 3) set(x, y, RC[v]); }
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { // головні дороги потовщені на 1 піксель
    if (rd[((y / scale) | 0) * S + ((x / scale) | 0)] === 1) { for (const [dx, dy] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) set(x + dx, y + dy, RC[1]); }
  }
  for (const b of world.buildings) {
    const x0 = Math.floor(b.x * ppm), y0 = Math.floor(b.y * ppm), x1 = Math.max(x0 + 2, Math.round((b.x + b.w) * ppm)), y1 = Math.max(y0 + 2, Math.round((b.y + b.h) * ppm)), c = CONFIG.BUILDINGS[b.kind].color;
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) set(x, y, c);
  }
  for (const b of world.bases) { const cx = (b.x + 0.5) * scale, cy = (b.y + 0.5) * scale; for (let y = Math.floor(cy - 6); y <= cy + 6; y++) for (let x = Math.floor(cx - 6); x <= cx + 6; x++) if (Math.hypot(x - cx, y - cy) <= 2.5 * scale) set(x, y, [255, 255, 255]); }
  return img;
}
