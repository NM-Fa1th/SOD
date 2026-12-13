"""Зомбі: масиви станів + векторизований ШІ (без Kivy).

Стани: WANDER (блукає), INVESTIGATE (йде на шум/останнє місце), CHASE (женеться).
Сприйняття 4 рази на секунду: зір (конус + пряма видимість без стін) і слух (радіус шуму).
"""
import numpy as np

import config
import sprites

ZOMBIE_LOOKS = 16         # скільки різних зовнішностей зомбі (спрайти в game.py)
WANDER, INVESTIGATE, CHASE = 0, 1, 2
WALL_HEARING = 0.6        # у скільки разів стіна зменшує радіус чутності
SEPARATION = 0.9          # мінімальна відстань між зомбі, м


class Zombies:
    def __init__(self, state, seed):
        self.st = state
        self.rng = np.random.default_rng(seed + 99)
        x, y, horde = self._spawn()
        n = len(x)
        self.x, self.y = x, y
        self.home_x, self.home_y = x.copy(), y.copy()
        self.horde = horde
        self.hp = np.full(n, float(config.ZOMBIES["hp"]))
        self.alive = np.ones(n, bool)
        self.heading = self.rng.random(n) * 2 * np.pi
        self.state = np.zeros(n, np.int8)
        self.tx, self.ty = x.copy(), y.copy()
        self.timer = np.zeros(n)
        self.lost = np.zeros(n)
        self.stuck = np.zeros(n)
        self.steer = np.zeros(n)
        self.steer_t = np.zeros(n)
        self.flash = np.zeros(n)
        self.look = self.rng.integers(0, ZOMBIE_LOOKS, n)
        self.phase = self.rng.random(n)        # фаза анімації ходьби
        self.moving = np.zeros(n, bool)
        self.atk = np.zeros(n)                 # залишок анімації удару, с
        self.spd_mul = self.rng.uniform(*config.ZOMBIES["speed_var"], n)   # індивідуальна швидкість
        self.burst_t = np.zeros(n)             # залишок ривка, с
        self.burst_k = np.ones(n)              # множник швидкості під час ривка
        self.atk_cd = self.rng.random(n)
        self._pt = 0.0

    # --- Поява ------------------------------------------------------------
    def _spawn(self):
        from worldgen import base_distance, distance_transform
        st, cfg, rng = self.st, config.ZOMBIES, self.rng
        w, cm = st.world, config.CELL_M
        safe2 = cfg["spawn_safe_m"] ** 2

        def ok(x, y):
            return (~st.cell_blocked(x, y)) & ((x - st.px) ** 2 + (y - st.py) ** 2 > safe2)

        # Блукальці: вага = біом x близькість до доріг x близькість до баз
        names = [b["name"] for b in config.BIOMES]
        bw = np.array([cfg["wander_biome"].get(nm, 0.0) for nm in names])
        dr = distance_transform(w.roads > 0)
        db = base_distance(w.bases, w.size)
        wt = bw[w.biome] * np.interp(dr, *zip(*cfg["wander_road_curve"]))
        wt *= np.interp(db, [0, 30, 100, 300], [0.8, 1.0, 0.5, 0.3])
        cdf = np.cumsum(wt.ravel())
        m = cfg["wanderers"] * 4
        idx = np.minimum(np.searchsorted(cdf, rng.random(m) * cdf[-1], "right"), len(cdf) - 1)
        cy, cx = np.divmod(idx, w.size)
        wx, wy = (cx + rng.random(m)) * cm, (cy + rng.random(m)) * cm
        keep = ok(wx, wy)
        wx, wy = wx[keep][:cfg["wanderers"]], wy[keep][:cfg["wanderers"]]
        xs, ys, hd = [wx], [wy], [np.zeros(len(wx), bool)]

        # Групи в зонах баз
        for b in w.bases:
            cnt = cfg["horde"][b.kind]
            r = b.reach * cm
            m = cnt * 10
            ang, rad = rng.random(m) * 2 * np.pi, r * np.sqrt(rng.random(m))
            hx, hy = (b.x + 0.5) * cm + rad * np.cos(ang), (b.y + 0.5) * cm + rad * np.sin(ang)
            inz = b.inside((hx / cm - b.x - 0.5) / 0.85, (hy / cm - b.y - 0.5) / 0.85)   # лише в межах форми зони
            keep = ok(hx, hy) & inz
            hx, hy = hx[keep][:cnt], hy[keep][:cnt]
            xs.append(hx), ys.append(hy), hd.append(np.ones(len(hx), bool))
        return np.concatenate(xs), np.concatenate(ys), np.concatenate(hd)

    # --- Бій --------------------------------------------------------------
    def hit(self, px, py, heading, rng_m, arc_deg, dmg, knock):
        """Удар гравця по зомбі в секторі. Повертає кількість убитих."""
        dx, dy = self.x - px, self.y - py
        dist = np.hypot(dx, dy)
        cand = self.alive & (dist <= rng_m)
        dang = np.abs((np.arctan2(dy, dx) - heading + np.pi) % (2 * np.pi) - np.pi)
        t = np.nonzero(cand & ((dist < 0.7) | (dang <= np.radians(arc_deg) / 2)))[0]
        if t.size:                                        # крізь стіни бити не можна
            t = t[self.st.line_clear(self.x[t], self.y[t], px, py, rng_m)]
        if t.size == 0:
            return 0
        self.hp[t] -= dmg
        self.flash[t] = 0.2
        self.state[t], self.lost[t] = CHASE, 0
        self.tx[t], self.ty[t] = px, py
        away = np.arctan2(dy[t], dx[t])
        for k, i in enumerate(t):                         # відкидання, якщо не заважає стіна
            nx, ny = self.x[i] + np.cos(away[k]) * knock, self.y[i] + np.sin(away[k]) * knock
            if not self.st.cell_blocked(nx, ny):
                self.x[i], self.y[i] = nx, ny
        dead = t[self.hp[t] <= 0]
        self.alive[dead] = False
        return int(dead.size)

    def calm_all(self):
        self.state[:] = WANDER
        self.lost[:] = 0

    # --- Сприйняття -------------------------------------------------------
    def _perceive(self, act, dx, dy, dist, px, py, noise, dtp):
        cfg = config.ZOMBIES
        x, y = self.x[act], self.y[act]
        dang = np.abs((np.arctan2(dy, dx) - self.heading[act] + np.pi) % (2 * np.pi) - np.pi)
        cand = (dist <= cfg["sight_m"]) & ((dist <= cfg["close_sense_m"]) | (dang <= np.radians(cfg["fov_deg"]) / 2))
        sees = np.zeros(len(act), bool)
        los = np.zeros(len(act), bool)
        idx = np.nonzero(cand | (dist <= noise))[0]
        if idx.size:
            los[idx] = self.st.line_clear(x[idx], y[idx], px, py, max(cfg["sight_m"], noise))
        sees = cand & los
        hears = dist <= np.where(los, noise, noise * WALL_HEARING)    # стіни глушать шум
        was_chase = self.state[act] == CHASE

        a = act[sees]                                     # побачив -> погоня
        self.state[a], self.tx[a], self.ty[a], self.lost[a] = CHASE, px, py, 0
        new_chase = act[sees & ~was_chase]

        lose_cand = was_chase & ~sees                     # втратив із очей
        keep = lose_cand & hears                          # але чує -> тримає погоню
        a = act[keep]
        self.tx[a], self.ty[a], self.lost[a] = px, py, 0
        a = act[lose_cand & ~hears]
        self.lost[a] += dtp
        gone = a[self.lost[a] > cfg["lose_s"]]
        self.state[gone], self.timer[gone] = INVESTIGATE, 0   # іде на останнє відоме місце

        a = act[hears & ~sees & ~was_chase]               # почув шум -> перевірити
        self.state[a], self.tx[a], self.ty[a], self.timer[a] = INVESTIGATE, px, py, 0

        if new_chase.size:                                # крик: сусіди підтягуються
            others = act[self.state[act] == WANDER]
            if others.size:
                d = np.hypot(self.x[others][:, None] - self.x[new_chase][None, :],
                             self.y[others][:, None] - self.y[new_chase][None, :])
                o = others[(d <= cfg["alert_m"]).any(axis=1)]
                self.state[o], self.tx[o], self.ty[o], self.timer[o] = INVESTIGATE, px, py, 0

    # --- Оновлення --------------------------------------------------------
    def update(self, dt, px, py, noise):
        """Повертає сумарну шкоду гравцю за цей кадр."""
        cfg = config.ZOMBIES
        d2 = (self.x - px) ** 2 + (self.y - py) ** 2
        act = np.nonzero(self.alive & (d2 < cfg["active_m"] ** 2))[0]
        if act.size == 0:
            return 0.0
        x, y = self.x[act].copy(), self.y[act].copy()
        dx, dy = px - x, py - y
        dist = np.hypot(dx, dy)

        self._pt += dt
        if self._pt >= 0.25:
            self._perceive(act, dx, dy, dist, px, py, noise, self._pt)
            self._pt = 0.0

        stt = self.state[act]
        tgt = stt != WANDER
        sp = cfg["speed"]
        spd = np.where(stt == CHASE, sp["chase"],
                       np.where(stt == INVESTIGATE, sp["investigate"],
                                np.where(self.horde[act], sp["horde_idle"], sp["wander"])))

        # Індивідуальна швидкість і випадкові ривки (+10-30% на 5-7 с)
        bc = cfg["burst"]
        self.burst_t[act] = np.maximum(self.burst_t[act] - dt, 0.0)
        rate = np.where(tgt, bc["rate_alert"], bc["rate_idle"]) * dt
        start = (self.burst_t[act] <= 0) & (self.rng.random(act.size) < rate)
        a = act[start]
        self.burst_t[a] = self.rng.uniform(*bc["seconds"], a.size)
        self.burst_k[a] = self.rng.uniform(*bc["boost"], a.size)
        spd = spd * self.spd_mul[act] * np.where(self.burst_t[act] > 0, self.burst_k[act], 1.0)

        # Напрямок: до цілі або блукання; групові повертаються до свого місця
        to_t = np.arctan2(self.ty[act] - y, self.tx[act] - x)
        wh = self.heading[act] + self.rng.normal(0, 1.2, act.size) * dt * 3
        hd = np.hypot(self.home_x[act] - x, self.home_y[act] - y)
        back = self.horde[act] & (hd > cfg["horde_leash_m"]) & ~tgt
        wh = np.where(back, np.arctan2(self.home_y[act] - y, self.home_x[act] - x), wh)
        head = np.where(tgt, to_t, wh)
        self.heading[act] = head

        # Дійшов до цілі / надто довго шукає -> знову блукає
        self.timer[act[stt == INVESTIGATE]] += dt
        d_tgt = np.hypot(self.tx[act] - x, self.ty[act] - y)
        arrived = (stt == INVESTIGATE) & ((d_tgt < 1.2) | (self.timer[act] > 12))
        self.state[act[arrived]] = WANDER
        spd = np.where(arrived | ((stt == CHASE) & (dist <= cfg["attack_range_m"] * 0.9)), 0.0, spd)

        # Рух (по осях окремо: ковзання вздовж стін), обхід перешкод при застряганні
        ang = head + self.steer[act]
        x0, y0 = x.copy(), y.copy()
        nx = x + np.cos(ang) * spd * dt
        x = np.where(self.st.cell_blocked(nx, y), x, nx)
        ny = y + np.sin(ang) * spd * dt
        y = np.where(self.st.cell_blocked(x, ny), y, ny)
        moved = np.hypot(x - x0, y - y0)
        self.phase[act] += moved / sprites.STRIDE_M
        self.moving[act] = moved > 0.002
        self.atk[act] = np.maximum(self.atk[act] - dt, 0.0)

        want = spd * dt
        blocked_now = (spd > 0) & (moved < 0.3 * want)
        self.heading[act] = np.where(blocked_now & ~tgt, self.heading[act] + np.pi / 2 * (self.rng.random(act.size) + 0.5), self.heading[act])
        st_ = np.where(tgt & blocked_now, self.stuck[act] + dt, 0.0)
        trig = (st_ > 0.4) & (self.steer_t[act] <= 0)
        sign = np.where(self.rng.random(act.size) < 0.5, -1.0, 1.0)
        self.steer[act] = np.where(trig, sign * 1.2, self.steer[act])
        self.steer_t[act] = np.where(trig, 0.8, self.steer_t[act] - dt)
        self.steer[act] = np.where(self.steer_t[act] <= 0, 0.0, self.steer[act])
        self.stuck[act] = np.where(trig, 0.0, st_)

        # Відштовхування між зомбі (щоб не зливались у одну точку)
        if act.size > 1:
            ddx, ddy = x[:, None] - x[None, :], y[:, None] - y[None, :]
            dd = np.hypot(ddx, ddy) + np.eye(act.size) * 1e9
            close = dd < SEPARATION
            if close.any():
                f = np.where(close, (SEPARATION - dd) / dd, 0.0) * min(1.0, dt * 10) * 0.5
                nx, ny = x + (ddx * f).sum(1), y + (ddy * f).sum(1)
                free = ~self.st.cell_blocked(nx, ny)
                x, y = np.where(free, nx, x), np.where(free, ny, y)

        self.x[act], self.y[act] = x, y
        self.flash[act] = np.maximum(self.flash[act] - dt, 0)

        # Атака: зомбі в погоні поруч із гравцем б'є раз на атака_cd
        self.atk_cd[act] -= dt
        d_pl = np.hypot(px - x, py - y)
        can = (self.state[act] == CHASE) & (d_pl <= cfg["attack_range_m"]) & (self.atk_cd[act] <= 0)
        ci = np.nonzero(can)[0]
        if ci.size:                                       # через стіну не кусають
            can[ci] = self.st.line_clear(x[ci], y[ci], px, py, cfg["attack_range_m"])
        self.atk_cd[act[can]] = cfg["attack_cd_s"]
        self.atk[act[can]] = sprites.ATTACK_S
        return float(can.sum()) * cfg["attack_dmg"]

    # --- Для малювання ----------------------------------------------------
    def view(self, px, py, hw, hh, pad=1.5):
        m = (self.alive & (np.abs(self.x - px) <= hw + pad) & (np.abs(self.y - py) <= hh + pad))
        i = np.nonzero(m)[0]
        return (self.x[i], self.y[i], self.heading[i], self.state[i], self.flash[i],
                self.look[i], self.phase[i], self.moving[i], self.atk[i])
