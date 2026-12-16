// ---------- Геометрія, зомбі, стан гри (порт gamelogic.py і zombies.py) ----------
const PLAYER_R = 0.4, TRUNK_R = 0.3, ROCK_K = 0.85, RS = 2, REACH = 1.1, NOISE_SEARCH = 4.0;
const WANDER = 0, INVESTIGATE = 1, CHASE = 2, WALL_HEARING = 0.6, SEPARATION = 0.9, ZOMBIE_LOOKS = 16;

function sortTriplets(arr) {
  const n = arr.length / 3, idx = new Uint32Array(n); for (let i = 0; i < n; i++) idx[i] = i;
  idx.sort((a, b) => arr[a * 3] - arr[b * 3]);
  const o = new Float32Array(arr.length);
  for (let d = 0; d < n; d++) { const s = idx[d] * 3; o[d * 3] = arr[s]; o[d * 3 + 1] = arr[s + 1]; o[d * 3 + 2] = arr[s + 2]; }
  return o;
}
function lowerBound3(a, v) { let lo = 0, hi = a.length / 3; while (lo < hi) { const m = (lo + hi) >> 1; if (a[m * 3] < v) lo = m + 1; else hi = m; } return lo; }
function lowerBound(a, v) { let lo = 0, hi = a.length; while (lo < hi) { const m = (lo + hi) >> 1; if (a[m] < v) lo = m + 1; else hi = m; } return lo; }

// ---------- Геометрія світу: зіткнення, растри 0.5 м, видимість ----------
class Geo {
  constructor(world, interiors, outdoor, pre) {
    this.world = world; this.interiors = interiors; this.outdoor = outdoor;
    this.cm = CM; this.sizeM = world.size * CM; this.water = waterMask(world.biome);
    const B = world.buildings; this.nb = B.length;
    this.rects = new Float64Array(B.length * 4);
    B.forEach((b, i) => { this.rects.set([b.x, b.y, b.x + b.w, b.y + b.h], i * 4); });
    this.solid = interiors.map(it => { const a = []; for (const w of it.walls) a.push(...w); for (const f of it.furn) a.push(f.x0, f.y0, f.x1, f.y1); return Float64Array.from(a); });
    this.trees = world.trees; this.rocks = world.rocks;
    this.outX0 = Float64Array.from(outdoor.map(f => f.x0));
    const sol = outdoor.filter(f => f.solid), a = []; for (const f of sol) a.push(f.x0, f.y0, f.x1, f.y1);
    this.osRect = Float64Array.from(a); this.osX0 = Float64Array.from(sol.map(f => f.x0));
    this.treeX = new Float64Array(this.trees.length / 3); for (let i = 0; i < this.treeX.length; i++) this.treeX[i] = this.trees[i * 3];
    this.rockX = new Float64Array(this.rocks.length / 3); for (let i = 0; i < this.rockX.length; i++) this.rockX[i] = this.rocks[i * 3];
    if (pre) { this.wall = pre.wall; this.obst = pre.obst; this.n1 = pre.n1; } else this.buildRasters();
  }
  buildRasters() {
    const n = this.sizeM * RS, wall = new Uint8Array(n * n), obst = new Uint8Array(n * n), S = this.world.size, k = CM * RS;
    const fillR = (arr, x0, y0, x1, y1) => { x0 = Math.max(x0, 0); y0 = Math.max(y0, 0); x1 = Math.min(x1, n); y1 = Math.min(y1, n); for (let y = y0; y < y1; y++) arr.fill(1, y * n + x0, y * n + x1); };
    for (let y = 0; y < n; y++) { const r = ((y / k) | 0) * S, o = y * n; for (let x = 0; x < n; x++) if (this.water[r + ((x / k) | 0)]) obst[o + x] = 1; }
    for (const it of this.interiors) for (const [x0, y0, x1, y1] of it.walls) { const a = [Math.round(x0 * RS), Math.round(y0 * RS), Math.round(x1 * RS), Math.round(y1 * RS)]; fillR(wall, a[0], a[1], a[2], a[3]); fillR(obst, a[0], a[1], a[2], a[3]); }
    for (const it of this.interiors) for (const f of it.furn) fillR(obst, Math.round(f.x0 * RS), Math.round(f.y0 * RS), Math.round(f.x1 * RS), Math.round(f.y1 * RS));
    for (let i = 0; i < this.osRect.length; i += 4) fillR(obst, Math.floor(this.osRect[i] * RS), Math.floor(this.osRect[i + 1] * RS), Math.ceil(this.osRect[i + 2] * RS), Math.ceil(this.osRect[i + 3] * RS));
    const T = this.trees; for (let i = 0; i < T.length; i += 3) { const x = Math.min(Math.max(Math.floor(T[i] * RS), 0), n - 1), y = Math.min(Math.max(Math.floor(T[i + 1] * RS), 0), n - 1); obst[y * n + x] = 1; }
    const R = this.rocks;
    for (let i = 0; i < R.length; i += 3) {
      const x = R[i], y = R[i + 1], rr = R[i + 2] * ROCK_K, x0 = Math.max(Math.floor((x - rr) * RS), 0), x1 = Math.min(Math.floor((x + rr) * RS) + 1, n), y0 = Math.max(Math.floor((y - rr) * RS), 0), y1 = Math.min(Math.floor((y + rr) * RS) + 1, n);
      for (let yy = y0; yy < y1; yy++) for (let xx = x0; xx < x1; xx++) if (((xx + 0.5) / RS - x) ** 2 + ((yy + 0.5) / RS - y) ** 2 <= rr * rr) obst[yy * n + xx] = 1;
      obst[Math.min(Math.max(Math.floor(y * RS), 0), n - 1) * n + Math.min(Math.max(Math.floor(x * RS), 0), n - 1)] = 1;
    }
    this.wall = wall; this.obst = obst; this.n1 = n;
  }
  cellBlocked(x, y) { const ix = Math.floor(x * RS), iy = Math.floor(y * RS); return ix < 0 || iy < 0 || ix >= this.n1 || iy >= this.n1 || this.obst[iy * this.n1 + ix] === 1; }
  lineClear(x, y, px, py, maxLen) {
    const k = Math.floor(maxLen * RS * 2) + 1, n = this.n1, wall = this.wall;
    for (let i = 0; i < k; i++) {
      const t = k > 1 ? i / (k - 1) : 0, ix = Math.min(Math.max(Math.floor((x + (px - x) * t) * RS), 0), n - 1), iy = Math.min(Math.max(Math.floor((y + (py - y) * t) * RS), 0), n - 1);
      if (wall[iy * n + ix]) return false;
    }
    return true;
  }
  isWater(x, y) { const n = this.world.size; return this.water[Math.min(Math.max(Math.floor(y / CM), 0), n - 1) * n + Math.min(Math.max(Math.floor(x / CM), 0), n - 1)] === 1; }
  hitRects(q, x, y, R) {
    const r2 = R * R;
    for (let i = 0; i < q.length; i += 4) { const dx = Math.min(Math.max(x, q[i]), q[i + 2]) - x, dy = Math.min(Math.max(y, q[i + 1]), q[i + 3]) - y; if (dx * dx + dy * dy < r2) return true; }
    return false;
  }
  blocked(x, y) {
    const R = PLAYER_R;
    if (x - R < 0 || y - R < 0 || x + R >= this.sizeM || y + R >= this.sizeM) return true;
    if (this.isWater(x, y) || this.isWater(x + R, y) || this.isWater(x - R, y) || this.isWater(x, y + R) || this.isWater(x, y - R)) return true;
    const r = this.rects;
    for (let i = 0; i < this.nb; i++) { const o = i * 4; if (r[o] - R < x && x < r[o + 2] + R && r[o + 1] - R < y && y < r[o + 3] + R && this.hitRects(this.solid[i], x, y, R)) return true; }
    if (this.osX0.length) {
      const lo = lowerBound(this.osX0, x - R - 6), q = [];
      for (let i = lo; i < this.osX0.length && this.osX0[i] <= x + R; i++) q.push(this.osRect[i * 4], this.osRect[i * 4 + 1], this.osRect[i * 4 + 2], this.osRect[i * 4 + 3]);
      if (q.length && this.hitRects(q, x, y, R)) return true;
    }
    const T = this.trees, tl = (TRUNK_R + R) ** 2;
    for (let i = lowerBound3(T, x - 2); i < T.length / 3 && T[i * 3] <= x + 2; i++) { const dx = T[i * 3] - x, dy = T[i * 3 + 1] - y; if (dx * dx + dy * dy < tl) return true; }
    const K = this.rocks;
    for (let i = lowerBound3(K, x - 4 - 2.4); i < K.length / 3 && K[i * 3] <= x + 4 + 2.4; i++) { const dx = K[i * 3] - x, dy = K[i * 3 + 1] - y, l = K[i * 3 + 2] * ROCK_K + R; if (dx * dx + dy * dy < l * l) return true; }
    return false;
  }
}

// ---------- Зомбі ----------
class Zombies {
  constructor(geo, spawn, seed) {
    this.geo = geo; this.rng = new RNG(seed, "zombies"); const n = spawn.x.length; this.n = n;
    const F = () => new Float64Array(n);
    this.x = Float64Array.from(spawn.x); this.y = Float64Array.from(spawn.y); this.homeX = this.x.slice(); this.homeY = this.y.slice();
    this.horde = Uint8Array.from(spawn.horde); this.hp = new Float64Array(n).fill(CONFIG.ZOMBIES.hp); this.alive = new Uint8Array(n).fill(1);
    this.heading = F(); this.state = new Uint8Array(n); this.tx = this.x.slice(); this.ty = this.y.slice();
    this.timer = F(); this.lost = F(); this.stuck = F(); this.steer = F(); this.steerT = F(); this.flash = F();
    this.look = new Uint8Array(n); this.phase = F(); this.moving = new Uint8Array(n); this.atk = F(); this.spdMul = F(); this.burstT = F(); this.burstK = new Float64Array(n).fill(1); this.atkCd = F();
    const sv = CONFIG.ZOMBIES.speed_var;
    for (let i = 0; i < n; i++) { this.heading[i] = this.rng.random() * 2 * Math.PI; this.look[i] = this.rng.int(0, ZOMBIE_LOOKS - 1); this.phase[i] = this.rng.random(); this.spdMul[i] = this.rng.uniform(sv[0], sv[1]); this.atkCd[i] = this.rng.random(); }
    this.pt = 0;
  }
  hit(px, py, heading, range, arcDeg, dmg, knock) {
    const g = this.geo; let kills = 0;
    for (let i = 0; i < this.n; i++) {
      if (!this.alive[i]) continue;
      const dx = this.x[i] - px, dy = this.y[i] - py, dist = Math.hypot(dx, dy);
      if (dist > range) continue;
      const dang = Math.abs(((Math.atan2(dy, dx) - heading + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI);
      if (!(dist < 0.7 || dang <= arcDeg * Math.PI / 360)) continue;
      if (!g.lineClear(this.x[i], this.y[i], px, py, range)) continue;
      this.hp[i] -= dmg; this.flash[i] = 0.2; this.state[i] = CHASE; this.lost[i] = 0; this.tx[i] = px; this.ty[i] = py;
      const away = Math.atan2(dy, dx), nx = this.x[i] + Math.cos(away) * knock, ny = this.y[i] + Math.sin(away) * knock;
      if (!g.cellBlocked(nx, ny)) { this.x[i] = nx; this.y[i] = ny; }
      if (this.hp[i] <= 0) { this.alive[i] = 0; kills++; }
    }
    return kills;
  }
  calmAll() { this.state.fill(WANDER); this.lost.fill(0); }
  perceive(act, px, py, noise, dtp) {
    const c = CONFIG.ZOMBIES, g = this.geo, fovHalf = c.fov_deg * Math.PI / 360, newChase = [];
    for (const i of act) {
      const x = this.x[i], y = this.y[i], dx = px - x, dy = py - y, dist = Math.hypot(dx, dy);
      const dang = Math.abs(((Math.atan2(dy, dx) - this.heading[i] + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI);
      const cand = dist <= c.sight_m && (dist <= c.close_sense_m || dang <= fovHalf);
      const los = (cand || dist <= noise) ? g.lineClear(x, y, px, py, Math.max(c.sight_m, noise)) : false;
      const sees = cand && los, hears = dist <= (los ? noise : noise * WALL_HEARING), was = this.state[i] === CHASE;
      if (sees) { this.state[i] = CHASE; this.tx[i] = px; this.ty[i] = py; this.lost[i] = 0; if (!was) newChase.push(i); }
      else if (was) {
        if (hears) { this.tx[i] = px; this.ty[i] = py; this.lost[i] = 0; }
        else { this.lost[i] += dtp; if (this.lost[i] > c.lose_s) { this.state[i] = INVESTIGATE; this.timer[i] = 0; } }
      } else if (hears) { this.state[i] = INVESTIGATE; this.tx[i] = px; this.ty[i] = py; this.timer[i] = 0; }
    }
    if (newChase.length) for (const i of act) {
      if (this.state[i] !== WANDER) continue;
      for (const j of newChase) if (Math.hypot(this.x[i] - this.x[j], this.y[i] - this.y[j]) <= c.alert_m) { this.state[i] = INVESTIGATE; this.tx[i] = px; this.ty[i] = py; this.timer[i] = 0; break; }
    }
  }
  update(dt, px, py, noise) {
    const c = CONFIG.ZOMBIES, g = this.geo, act = [], a2 = c.active_m * c.active_m;
    for (let i = 0; i < this.n; i++) if (this.alive[i]) { const dx = this.x[i] - px, dy = this.y[i] - py; if (dx * dx + dy * dy < a2) act.push(i); }
    if (!act.length) return 0;
    this.pt += dt;
    if (this.pt >= 0.25) { this.perceive(act, px, py, noise, this.pt); this.pt = 0; }
    const sp = c.speed, bc = c.burst, rng = this.rng; let dmg = 0;
    for (const i of act) {
      let x = this.x[i], y = this.y[i];
      const dist = Math.hypot(px - x, py - y), stt = this.state[i], tgt = stt !== WANDER;
      let spd = stt === CHASE ? sp.chase : stt === INVESTIGATE ? sp.investigate : this.horde[i] ? sp.horde_idle : sp.wander;
      this.burstT[i] = Math.max(this.burstT[i] - dt, 0);
      if (this.burstT[i] <= 0 && rng.random() < (tgt ? bc.rate_alert : bc.rate_idle) * dt) { this.burstT[i] = rng.uniform(bc.seconds[0], bc.seconds[1]); this.burstK[i] = rng.uniform(bc.boost[0], bc.boost[1]); }
      spd *= this.spdMul[i] * (this.burstT[i] > 0 ? this.burstK[i] : 1);
      const toT = Math.atan2(this.ty[i] - y, this.tx[i] - x);
      let wh = this.heading[i] + rng.normal() * 1.2 * dt * 3;
      const hd = Math.hypot(this.homeX[i] - x, this.homeY[i] - y);
      if (this.horde[i] && hd > c.horde_leash_m && !tgt) wh = Math.atan2(this.homeY[i] - y, this.homeX[i] - x);
      const head = tgt ? toT : wh; this.heading[i] = head;
      if (stt === INVESTIGATE) this.timer[i] += dt;
      const dT = Math.hypot(this.tx[i] - x, this.ty[i] - y), arrived = stt === INVESTIGATE && (dT < 1.2 || this.timer[i] > 12);
      if (arrived) this.state[i] = WANDER;
      if (arrived || (stt === CHASE && dist <= c.attack_range_m * 0.9)) spd = 0;
      const ang = head + this.steer[i], x0 = x, y0 = y, nx = x + Math.cos(ang) * spd * dt;
      if (!g.cellBlocked(nx, y)) x = nx;
      const ny = y + Math.sin(ang) * spd * dt; if (!g.cellBlocked(x, ny)) y = ny;
      const moved = Math.hypot(x - x0, y - y0);
      this.phase[i] += moved / STRIDE_M; this.moving[i] = moved > 0.002 ? 1 : 0; this.atk[i] = Math.max(this.atk[i] - dt, 0);
      const blockedNow = spd > 0 && moved < 0.3 * spd * dt;
      if (blockedNow && !tgt) this.heading[i] += Math.PI / 2 * (rng.random() + 0.5);
      const st_ = (tgt && blockedNow) ? this.stuck[i] + dt : 0, trig = st_ > 0.4 && this.steerT[i] <= 0;
      if (trig) this.steer[i] = (rng.random() < 0.5 ? -1 : 1) * 1.2;
      this.steerT[i] = trig ? 0.8 : this.steerT[i] - dt; if (this.steerT[i] <= 0) this.steer[i] = 0;
      this.stuck[i] = trig ? 0 : st_;
      this.x[i] = x; this.y[i] = y;
    }
    // відштовхування між зомбі
    const f0 = Math.min(1, dt * 10) * 0.5;
    for (let a = 0; a < act.length; a++) {
      const i = act[a]; let sx = 0, sy = 0;
      for (let b = 0; b < act.length; b++) {
        if (a === b) continue; const j = act[b], ddx = this.x[i] - this.x[j];
        if (ddx > SEPARATION || ddx < -SEPARATION) continue;
        const ddy = this.y[i] - this.y[j], dd = Math.hypot(ddx, ddy);
        if (dd < SEPARATION && dd > 1e-9) { const f = (SEPARATION - dd) / dd * f0; sx += ddx * f; sy += ddy * f; }
      }
      if ((sx || sy) && !g.cellBlocked(this.x[i] + sx, this.y[i] + sy)) { this.x[i] += sx; this.y[i] += sy; }
    }
    for (const i of act) {
      this.flash[i] = Math.max(this.flash[i] - dt, 0); this.atkCd[i] -= dt;
      const x = this.x[i], y = this.y[i];
      if (this.state[i] === CHASE && Math.hypot(px - x, py - y) <= c.attack_range_m && this.atkCd[i] <= 0 && g.lineClear(x, y, px, py, c.attack_range_m)) {
        this.atkCd[i] = c.attack_cd_s; this.atk[i] = ATTACK_S; dmg += c.attack_dmg;
      }
    }
    return dmg;
  }
  view(px, py, hw, hh, pad = 1.5) {
    const out = [];
    for (let i = 0; i < this.n; i++) if (this.alive[i] && Math.abs(this.x[i] - px) <= hw + pad && Math.abs(this.y[i] - py) <= hh + pad) out.push(i);
    return out;
  }
}

// Початкова поява зомбі й гравця (виконується у воркері разом із генерацією)
function interp(x, xs, ys) { if (x <= xs[0]) return ys[0]; for (let i = 1; i < xs.length; i++) if (x <= xs[i]) return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1]); return ys[ys.length - 1]; }
function findPlayerSpawn(geo, world) {
  const towns = world.bases.filter(b => b.kind === "town"), b = (towns.length ? towns : world.bases)[0], cx = (b.x + 0.5) * CM, cy = (b.y + 0.5) * CM;
  if (!geo.blocked(cx, cy)) return [cx, cy];
  for (let rad = 1; rad < 40; rad++) for (let k = 0; k < 16; k++) { const a = k * Math.PI / 8, x = cx + rad * Math.cos(a), y = cy + rad * Math.sin(a); if (!geo.blocked(x, y)) return [x, y]; }
  return [cx, cy];
}
function spawnZombies(geo, world, spawn) {
  const c = CONFIG.ZOMBIES, rng = new RNG(world.seed, "zspawn"), size = world.size, safe2 = c.spawn_safe_m ** 2;
  const ok = (x, y) => !geo.cellBlocked(x, y) && (x - spawn[0]) ** 2 + (y - spawn[1]) ** 2 > safe2;
  const N = size * size, rm = new Uint8Array(N); for (let i = 0; i < N; i++) if (world.roads[i] > 0) rm[i] = 1;
  const dr = distanceTransform(rm, size, size), db = baseDistance(world.bases, size), bw = BIOME_NAMES.map(n => c.wander_biome[n] || 0), wt = new Float64Array(N);
  const rc = c.wander_road_curve, rxs = rc.map(p => p[0]), rys = rc.map(p => p[1]);
  for (let i = 0; i < N; i++) wt[i] = bw[world.biome[i]] * interp(dr[i], rxs, rys) * interp(db[i], [0, 30, 100, 300], [0.8, 1.0, 0.5, 0.3]);
  const cdf = makeCdf(wt), xs = [], ys = [], hd = [];
  for (let t = 0; t < c.wanderers * 4 && xs.length < c.wanderers; t++) {
    const idx = Math.min(searchRight(cdf, rng.random() * cdf[N - 1]), N - 1), x = ((idx % size) + rng.random()) * CM, y = (((idx / size) | 0) + rng.random()) * CM;
    if (ok(x, y)) { xs.push(x); ys.push(y); hd.push(0); }
  }
  for (const b of world.bases) {
    const cnt = c.horde[b.kind], r = b.reach * CM; let got = 0;
    for (let t = 0; t < cnt * 10 && got < cnt; t++) {
      const ang = rng.random() * 2 * Math.PI, rad = r * Math.sqrt(rng.random()), hx = (b.x + 0.5) * CM + rad * Math.cos(ang), hy = (b.y + 0.5) * CM + rad * Math.sin(ang);
      if (ok(hx, hy) && b.inside((hx / CM - b.x - 0.5) / 0.85, (hy / CM - b.y - 0.5) / 0.85)) { xs.push(hx); ys.push(hy); hd.push(1); got++; }
    }
  }
  return { x: xs, y: ys, horde: hd };
}

// ---------- Стан гри ----------
class GameState {
  constructor(data) {
    const world = data.world; world.bases = world.bases.map(Base.from);
    this.world = world; this.geo = new Geo(world, data.interiors, data.outdoor, { wall: data.wall, obst: data.obst, n1: data.n1 });
    this.interiors = data.interiors; this.outdoor = data.outdoor; this.sizeM = this.geo.sizeM;
    const P0 = CONFIG.PLAYER, prng = new RNG(world.seed, "player");
    this.look = randomLook(prng);
    this.jogKmh = prng.uniform(P0.jog_kmh[0], P0.jog_kmh[1]); this.jogSpeed = this.jogKmh / 3.6;
    this.sprintBoost = prng.uniform(P0.sprint_boost[0], P0.sprint_boost[1]); this.sprintKmh = this.jogKmh * this.sprintBoost;
    this.sprintSeconds = prng.uniform(P0.sprint_seconds[0], P0.sprint_seconds[1]); this.staminaDrain = P0.stamina / this.sprintSeconds;
    [this.px, this.py] = data.spawn; this.spawnPos = data.spawn.slice();
    this.curBuilding = -1; this.inv = {}; for (const k in CONFIG.RESOURCE_LABELS) this.inv[k] = 0;
    this.search = null; this.searchT = 0; this.searchDur = 0; this.foundText = ""; this.foundT = 0;
    this.walkPhase = 0; this.moved = false; this.animT = 0; this.atkAnim = 0;
    this.hp = P0.hp; this.stamina = P0.stamina; this.heading = 0; this.sprinting = false; this.exhausted = false; this.regenT = 0;
    this.atkCd = 0; this.attackFlash = 0; this.noiseT = 0; this.hpRegenT = 0; this.hurtT = 0; this.msgT = 0; this.kills = 0; this.deaths = 0;
    this.zombies = new Zombies(this.geo, data.zspawn, world.seed);
  }
  step(vx, vy, dt, mult) {
    dt = Math.min(dt, 0.05); const dx = vx * this.jogSpeed * mult * dt, dy = vy * this.jogSpeed * mult * dt;
    if (dx && !this.geo.blocked(this.px + dx, this.py)) this.px += dx;
    if (dy && !this.geo.blocked(this.px, this.py + dy)) this.py += dy;
  }
  update(vx, vy, dt, sprint = false, attack = false, interact = false) {
    dt = Math.min(dt, 0.05); const P = CONFIG.PLAYER;
    let mag = Math.min(1, Math.hypot(vx, vy)), moving = mag > 0.01;
    this.updateBuilding();
    if (this.search && (moving || attack)) this.cancelSearch();
    if (interact && !this.search) this.startSearch();
    if (this.search) { sprint = false; vx = vy = 0; moving = false; mag = 0; }
    if (this.exhausted && this.stamina >= P.exhaust_recover) this.exhausted = false;
    const sprinting = !!(sprint && moving && this.stamina > 0 && !this.exhausted);
    if (sprinting) { this.stamina -= this.staminaDrain * dt; this.regenT = 0.6; if (this.stamina <= 0) { this.stamina = 0; this.exhausted = true; } }
    else { this.regenT -= dt; if (this.regenT <= 0) this.stamina = Math.min(P.stamina, this.stamina + P.stamina_regen * dt); }
    this.sprinting = sprinting;
    const ox = this.px, oy = this.py;
    this.step(vx, vy, dt, sprinting ? this.sprintBoost : 1);
    const d = Math.hypot(this.px - ox, this.py - oy);
    this.walkPhase += d / STRIDE_M; this.moved = d > 0.002; this.animT += dt; this.atkAnim = Math.max(this.atkAnim - dt, 0);
    if (moving) this.heading = Math.atan2(vy, vx);
    this.atkCd -= dt; this.attackFlash -= dt; this.noiseT -= dt;
    if (attack && this.atkCd <= 0 && this.stamina > 0) {
      this.atkCd = P.melee_cd; this.stamina = Math.max(0, this.stamina - P.melee_cost); this.regenT = Math.max(this.regenT, 0.6);
      this.attackFlash = 0.15; this.noiseT = 0.6; this.atkAnim = ATTACK_S;
      this.kills += this.zombies.hit(this.px, this.py, this.heading, P.melee_range, P.melee_arc_deg, P.melee_dmg, P.knockback);
    }
    const nz = P.noise;
    const noise = this.noiseT > 0 ? nz.attack : this.search ? NOISE_SEARCH : sprinting ? nz.sprint : moving ? (mag > 0.7 ? nz.jog : nz.walk) : nz.idle;
    const dmg = this.zombies.update(dt, this.px, this.py, noise);
    if (dmg > 0) { if (this.search) this.cancelSearch(); this.hp -= dmg; this.hurtT = 0.25; this.hpRegenT = P.hp_regen_delay; }
    this.hurtT -= dt; this.hpRegenT -= dt;
    if (this.hpRegenT <= 0 && this.hp < P.hp) this.hp = Math.min(P.hp, this.hp + P.hp_regen * dt);
    this.msgT -= dt; this.foundT -= dt;
    if (this.search) this.tickSearch(dt);
    if (this.hp <= 0) this.die();
  }
  die() {
    const P = CONFIG.PLAYER; this.deaths++; this.hp = P.hp; this.stamina = P.stamina; this.exhausted = false;
    [this.px, this.py] = this.spawnPos; this.msgT = 3; this.cancelSearch(); this.zombies.calmAll();
  }
  updateBuilding() {
    const r = this.geo.rects, i = this.curBuilding;
    if (i >= 0 && r[i * 4] <= this.px && this.px <= r[i * 4 + 2] && r[i * 4 + 1] <= this.py && this.py <= r[i * 4 + 3]) return;
    this.curBuilding = -1;
    for (let k = 0; k < this.geo.nb; k++) if (r[k * 4] <= this.px && this.px <= r[k * 4 + 2] && r[k * 4 + 1] <= this.py && this.py <= r[k * 4 + 3]) { this.curBuilding = k; break; }
  }
  get(t) { return t[0] === "in" ? this.interiors[t[1]].furn[t[2]] : this.outdoor[t[1]]; }
  reach(f) {
    const nx = Math.min(Math.max(this.px, f.x0), f.x1), ny = Math.min(Math.max(this.py, f.y0), f.y1), d = Math.hypot(nx - this.px, ny - this.py);
    return (d < REACH && this.geo.lineClear(this.px, this.py, nx, ny, REACH)) ? d : null;
  }
  nearContainer() {
    let best = null, bd = REACH; const i = this.curBuilding;
    if (i >= 0) this.interiors[i].furn.forEach((f, j) => { if (f.loot && !f.searched) { const d = this.reach(f); if (d !== null && d < bd) { best = ["in", i, j]; bd = d; } } });
    const g = this.geo;
    for (let j = lowerBound(g.outX0, this.px - REACH - 6); j < this.outdoor.length && g.outX0[j] <= this.px + REACH; j++) {
      const f = this.outdoor[j]; if (f.loot && !f.searched) { const d = this.reach(f); if (d !== null && d < bd) { best = ["out", j]; bd = d; } }
    }
    return best;
  }
  startSearch() {
    const t = this.nearContainer(); if (!t) return; const f = this.get(t);
    this.search = t; this.searchT = 0; this.searchDur = CONFIG.SEARCH_TIME[f.kind] || 2.0;
    this.heading = Math.atan2((f.y0 + f.y1) / 2 - this.py, (f.x0 + f.x1) / 2 - this.px);
  }
  cancelSearch() { this.search = null; this.searchT = 0; }
  tickSearch(dt) {
    this.searchT += dt; if (this.searchT < this.searchDur) return;
    const f = this.get(this.search); f.searched = true;
    for (const k in f.loot) this.inv[k] += f.loot[k];
    const keys = Object.keys(f.loot);
    this.foundText = keys.length ? "Знайдено: " + keys.map(k => CONFIG.RESOURCE_LABELS[k] + " +" + f.loot[k]).join(", ") : "Порожньо";
    this.foundT = 3; this.cancelSearch();
  }
  inventoryText() { return Object.keys(this.inv).map(k => CONFIG.RESOURCE_LABELS[k] + " " + this.inv[k]).join(" | "); }
}
