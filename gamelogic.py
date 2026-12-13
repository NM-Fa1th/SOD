"""Логіка гри без Kivy: стан гравця, рух, зіткнення, вибірка видимих об'єктів.

Координати: метри, x вправо, y ВНИЗ (як рядки масивів світу).
"""
import numpy as np

import config
import interiors
import outdoor
import sprites
from worldgen import water_mask
from zombies import Zombies

PLAYER_R = 0.4        # радіус гравця, м
TRUNK_R = 0.3         # радіус стовбура дерева (зіткнення), м
ROCK_K = 0.85         # частка радіуса каменя, що блокує рух
RS = 2                # растри мають роздільність 1/RS м (0.5 м) — як сітка інтер'єрів
REACH = 1.1           # з якої відстані можна обшукувати контейнер, м
NOISE_SEARCH = 4.0    # радіус шуму під час обшуку, м


class GameState:
    def __init__(self, world):
        self.world = world
        self.cm = config.CELL_M
        self.size_m = world.size * self.cm
        self.water = water_mask(world.biome)
        self.roads = world.roads

        self.rects = np.array([[b.x, b.y, b.x + b.w, b.y + b.h] for b in world.buildings],
                              dtype=float).reshape(-1, 4)       # контури будівель (видимість, "я всередині")
        # Інтер'єри: стіни й меблі = тверді прямокутники для кожної будівлі
        self.interiors = interiors.build_all(world)
        self.solid = [np.array(it.walls + [(f.x0, f.y0, f.x1, f.y1) for f in it.furn],
                               dtype=float).reshape(-1, 4) for it in self.interiors]
        self.cur_building = -1
        self.inv = {k: 0 for k in config.RESOURCE_LABELS}
        self.search = None           # (будівля, номер меблів) під час обшуку
        self.search_t = self.search_dur = 0.0
        self.found_text = ""
        self.found_t = 0.0
        # Вигляд і анімація гравця (випадкові кольори від seed світу)
        prng = np.random.default_rng(world.seed + 7)
        self.look = sprites.random_look(prng)
        # Фізика персонажа: випадкові швидкість бігу (км/год) і тривалість бігу на повній витривалості
        P0 = config.PLAYER
        self.jog_kmh = float(prng.uniform(*P0["jog_kmh"]))
        self.jog_speed = self.jog_kmh / 3.6
        self.sprint_boost = float(prng.uniform(*P0["sprint_boost"]))
        self.sprint_kmh = self.jog_kmh * self.sprint_boost
        self.sprint_speed = self.jog_speed * self.sprint_boost
        self.sprint_seconds = float(prng.uniform(*P0["sprint_seconds"]))
        self.stamina_drain = P0["stamina"] / self.sprint_seconds
        self.walk_phase = 0.0
        self.moved = False
        self.anim_t = 0.0
        self.atk_anim = 0.0
        # Дерева й каміння відсортовані за x: швидка вибірка вікна через searchsorted
        t = world.trees if world.trees is not None else np.zeros((0, 3), np.float32)
        r = world.rocks if world.rocks is not None else np.zeros((0, 3), np.float32)
        self.trees = t[np.argsort(t[:, 0], kind="stable")]
        self.rocks = r[np.argsort(r[:, 0], kind="stable")]
        self.tree_x = self.trees[:, 0].copy()
        self.rock_x = self.rocks[:, 0].copy()
        # Лут просто неба: машини, сумки, смітники, ящики (відсортовані за x0)
        self.outdoor = outdoor.build_outdoor(world, self.trees, self.rocks)
        self.out_x0 = np.array([f.x0 for f in self.outdoor])
        self.out_rect = np.array([[f.x0, f.y0, f.x1, f.y1] for f in self.outdoor], float).reshape(-1, 4)
        solid = [f for f in self.outdoor if f.solid]
        self.os_rect = np.array([[f.x0, f.y0, f.x1, f.y1] for f in solid], float).reshape(-1, 4)
        self.os_x0 = self.os_rect[:, 0].copy()
        self._build_rasters()

        self.px, self.py = self._spawn()
        self.spawn_pos = (self.px, self.py)

        # Стан гравця
        P = config.PLAYER
        self.hp, self.stamina = float(P["hp"]), float(P["stamina"])
        self.heading = 0.0
        self.sprinting = False
        self.exhausted = False
        self.regen_t = 0.0           # пауза перед відновленням витривалості
        self.atk_cd = 0.0
        self.attack_flash = 0.0
        self.noise_t = 0.0
        self.hp_regen_t = 0.0
        self.hurt_t = 0.0
        self.msg_t = 0.0
        self.kills = self.deaths = 0
        self.zombies = Zombies(self, world.seed)

    # --- Растри 0.5 м для швидких перевірок (зомбі, видимість) -------------
    def _build_rasters(self):
        n = int(self.size_m * RS)
        wall = np.zeros((n, n), bool)                        # лише стіни: блокують погляд і удари
        for it in self.interiors:
            for x0, y0, x1, y1 in it.walls:
                wall[int(round(y0 * RS)):int(round(y1 * RS)), int(round(x0 * RS)):int(round(x1 * RS))] = True
        obst = wall | self.water.repeat(self.cm * RS, 0).repeat(self.cm * RS, 1)
        for it in self.interiors:                            # меблі блокують рух, але не погляд
            for f in it.furn:
                obst[int(round(f.y0 * RS)):int(round(f.y1 * RS)),
                     int(round(f.x0 * RS)):int(round(f.x1 * RS))] = True
        for x0, y0, x1, y1 in self.os_rect:                  # машини, смітники, ящики
            obst[int(y0 * RS):int(np.ceil(y1 * RS)), int(x0 * RS):int(np.ceil(x1 * RS))] = True
        if len(self.trees):
            obst[np.clip((self.trees[:, 1] * RS).astype(int), 0, n - 1),
                 np.clip((self.trees[:, 0] * RS).astype(int), 0, n - 1)] = True
        for x, y, r in self.rocks:
            rr = r * ROCK_K
            x0, x1 = max(int((x - rr) * RS), 0), min(int((x + rr) * RS) + 1, n)
            y0, y1 = max(int((y - rr) * RS), 0), min(int((y + rr) * RS) + 1, n)
            gy, gx = np.mgrid[y0:y1, x0:x1]
            hit = ((gx + 0.5) / RS - x) ** 2 + ((gy + 0.5) / RS - y) ** 2 <= rr * rr
            obst[y0:y1, x0:x1] |= hit
            obst[min(max(int(y * RS), 0), n - 1), min(max(int(x * RS), 0), n - 1)] = True
        self.wall, self.obst, self.n1 = wall, obst, n

    def cell_blocked(self, x, y):
        """Векторно: чи клітинка 0.5x0.5 м із цією точкою непрохідна (зовні мапи = так)."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        ix, iy = np.floor(x * RS).astype(int), np.floor(y * RS).astype(int)
        out = (ix < 0) | (iy < 0) | (ix >= self.n1) | (iy >= self.n1)
        v = self.obst[np.clip(iy, 0, self.n1 - 1), np.clip(ix, 0, self.n1 - 1)]
        return out | v

    def line_clear(self, x, y, px, py, max_len):
        """Векторно: чи видно (px, py) із точок (x, y), тобто немає стін на прямій."""
        k = int(max_len * RS * 2) + 1
        t = np.linspace(0.0, 1.0, k)[None, :]
        sx = x[:, None] + (px - x[:, None]) * t
        sy = y[:, None] + (py - y[:, None]) * t
        ix = np.clip((sx * RS).astype(int), 0, self.n1 - 1)
        iy = np.clip((sy * RS).astype(int), 0, self.n1 - 1)
        return ~self.wall[iy, ix].any(axis=1)

    # --- Старт ------------------------------------------------------------
    def _spawn(self):
        bases = self.world.bases
        towns = [b for b in bases if b.kind == "town"]
        b = (towns or bases)[0]
        cx, cy = (b.x + 0.5) * self.cm, (b.y + 0.5) * self.cm
        if not self.blocked(cx, cy):
            return cx, cy
        for rad in np.arange(1.0, 40.0, 1.0):               # спіраль навколо центру
            for ang in np.linspace(0, 2 * np.pi, 16, endpoint=False):
                x, y = cx + rad * np.cos(ang), cy + rad * np.sin(ang)
                if not self.blocked(x, y):
                    return x, y
        return cx, cy

    # --- Зіткнення --------------------------------------------------------
    def is_water(self, x, y):
        n = self.world.size
        ix = min(max(int(x // self.cm), 0), n - 1)
        iy = min(max(int(y // self.cm), 0), n - 1)
        return bool(self.water[iy, ix])

    @staticmethod
    def _window(xs, arr, x, y, reach):
        """Об'єкти з відсортованого за x масиву в квадраті reach навколо (x, y)."""
        lo = np.searchsorted(xs, x - reach, "left")
        hi = np.searchsorted(xs, x + reach, "right")
        a = arr[lo:hi]
        return a[np.abs(a[:, 1] - y) <= reach]

    def _near_buildings(self, x, y, pad=0.0):
        r = self.rects
        if not len(r):
            return ()
        return np.nonzero((r[:, 0] - pad < x) & (x < r[:, 2] + pad) & (r[:, 1] - pad < y) & (y < r[:, 3] + pad))[0]

    def blocked(self, x, y):
        R = PLAYER_R
        if x - R < 0 or y - R < 0 or x + R >= self.size_m or y + R >= self.size_m:
            return True
        for ox, oy in ((0, 0), (R, 0), (-R, 0), (0, R), (0, -R)):
            if self.is_water(x + ox, y + oy):
                return True
        for i in self._near_buildings(x, y, R):
            q = self.solid[i]
            if len(q):
                dx = np.clip(x, q[:, 0], q[:, 2]) - x
                dy = np.clip(y, q[:, 1], q[:, 3]) - y
                if ((dx * dx + dy * dy) < R * R).any():
                    return True
        if len(self.os_rect):
            lo = np.searchsorted(self.os_x0, x - R - 6.0, "left")
            hi = np.searchsorted(self.os_x0, x + R, "right")
            q = self.os_rect[lo:hi]
            if len(q):
                dx = np.clip(x, q[:, 0], q[:, 2]) - x
                dy = np.clip(y, q[:, 1], q[:, 3]) - y
                if ((dx * dx + dy * dy) < R * R).any():
                    return True
        t = self._window(self.tree_x, self.trees, x, y, 2.0)
        if len(t) and (((t[:, 0] - x) ** 2 + (t[:, 1] - y) ** 2) < (TRUNK_R + R) ** 2).any():
            return True
        k = self._window(self.rock_x, self.rocks, x, y, 4.0)
        if len(k):
            lim = (k[:, 2] * ROCK_K + R) ** 2
            if (((k[:, 0] - x) ** 2 + (k[:, 1] - y) ** 2) < lim).any():
                return True
        return False

    def step(self, vx, vy, dt, mult=1.0):
        """vx, vy: напрямок у світових осях (довжина 0..1); рух по осях окремо = ковзання вздовж стін."""
        dt = min(dt, 0.05)
        dx, dy = vx * self.jog_speed * mult * dt, vy * self.jog_speed * mult * dt
        if dx and not self.blocked(self.px + dx, self.py):
            self.px += dx
        if dy and not self.blocked(self.px, self.py + dy):
            self.py += dy

    # --- Один ігровий кадр: гравець + бій + зомбі --------------------------
    def update(self, vx, vy, dt, sprint=False, attack=False, interact=False):
        """vx, vy: світові осі, довжина 0..1. sprint: утримується; attack, interact: натиснуто в цьому кадрі."""
        dt = min(dt, 0.05)
        P = config.PLAYER
        mag = min(1.0, (vx * vx + vy * vy) ** 0.5)
        moving = mag > 0.01

        self._update_building()
        if self.search and (moving or attack):               # рух або удар перериває обшук
            self._cancel_search()
        if interact and not self.search:
            self._start_search()
        if self.search:
            sprint = False
            vx = vy = 0.0
            moving = False
            mag = 0.0

        if self.exhausted and self.stamina >= P["exhaust_recover"]:
            self.exhausted = False
        sprinting = bool(sprint and moving and self.stamina > 0 and not self.exhausted)
        if sprinting:
            self.stamina -= self.stamina_drain * dt
            self.regen_t = 0.6
            if self.stamina <= 0:
                self.stamina, self.exhausted = 0.0, True
        else:
            self.regen_t -= dt
            if self.regen_t <= 0:
                self.stamina = min(P["stamina"], self.stamina + P["stamina_regen"] * dt)
        self.sprinting = sprinting
        ox, oy = self.px, self.py
        self.step(vx, vy, dt, self.sprint_boost if sprinting else 1.0)
        d = float(np.hypot(self.px - ox, self.py - oy))
        self.walk_phase += d / sprites.STRIDE_M
        self.moved = d > 0.002
        self.anim_t += dt
        self.atk_anim = max(self.atk_anim - dt, 0.0)
        if moving:
            self.heading = float(np.arctan2(vy, vx))

        # Удар
        self.atk_cd -= dt
        self.attack_flash -= dt
        self.noise_t -= dt
        if attack and self.atk_cd <= 0 and self.stamina > 0:
            self.atk_cd = P["melee_cd"]
            self.stamina = max(0.0, self.stamina - P["melee_cost"])
            self.regen_t = max(self.regen_t, 0.6)
            self.attack_flash, self.noise_t = 0.15, 0.6
            self.atk_anim = sprites.ATTACK_S
            self.kills += self.zombies.hit(self.px, self.py, self.heading, P["melee_range"],
                                           P["melee_arc_deg"], P["melee_dmg"], P["knockback"])

        # Шум залежить від дії
        nz = P["noise"]
        if self.noise_t > 0:
            noise = nz["attack"]
        elif self.search:
            noise = NOISE_SEARCH
        elif sprinting:
            noise = nz["sprint"]
        elif moving:
            noise = nz["jog"] if mag > 0.7 else nz["walk"]
        else:
            noise = nz["idle"]

        dmg = self.zombies.update(dt, self.px, self.py, noise)
        if dmg > 0:
            if self.search:
                self._cancel_search()
            self.hp -= dmg
            self.hurt_t, self.hp_regen_t = 0.25, P["hp_regen_delay"]
        self.hurt_t -= dt
        self.hp_regen_t -= dt
        if self.hp_regen_t <= 0 and self.hp < P["hp"]:
            self.hp = min(P["hp"], self.hp + P["hp_regen"] * dt)
        self.msg_t -= dt
        self.found_t -= dt
        if self.search:
            self._tick_search(dt)
        if self.hp <= 0:
            self._die()

    def _die(self):
        """Поки без перма-смерті: відродження на старті, зомбі втрачають слід."""
        P = config.PLAYER
        self.deaths += 1
        self.hp, self.stamina, self.exhausted = float(P["hp"]), float(P["stamina"]), False
        self.px, self.py = self.spawn_pos
        self.msg_t = 3.0
        self._cancel_search()
        self.zombies.calm_all()

    # --- Будівлі, контейнери, обшук ----------------------------------------
    def _update_building(self):
        """Індекс будівлі, у контурі якої стоїть гравець (або -1)."""
        r = self.rects
        i = self.cur_building
        if i >= 0 and r[i, 0] <= self.px <= r[i, 2] and r[i, 1] <= self.py <= r[i, 3]:
            return
        near = self._near_buildings(self.px, self.py)
        self.cur_building = int(near[0]) if len(near) else -1

    def _get(self, tgt):
        """Контейнер за ідентифікатором: ("in", будівля, номер) або ("out", номер)."""
        return self.interiors[tgt[1]].furn[tgt[2]] if tgt[0] == "in" else self.outdoor[tgt[1]]

    def _reach(self, f):
        """Відстань від гравця до прямокутника f, якщо є пряма видимість без стін; інакше None."""
        nx, ny = min(max(self.px, f.x0), f.x1), min(max(self.py, f.y0), f.y1)
        d = float(np.hypot(nx - self.px, ny - self.py))
        if d < REACH and self.line_clear(np.array([self.px]), np.array([self.py]), nx, ny, REACH)[0]:
            return d
        return None

    def near_container(self):
        """Ідентифікатор найближчого необшуканого контейнера в межах REACH (в будівлі чи надворі) або None."""
        best, bd = None, REACH
        i = self.cur_building
        if i >= 0:
            for j, f in enumerate(self.interiors[i].furn):
                if f.loot is not None and not f.searched:
                    d = self._reach(f)
                    if d is not None and d < bd:
                        best, bd = ("in", i, j), d
        if len(self.outdoor):
            lo = np.searchsorted(self.out_x0, self.px - REACH - 6.0, "left")
            hi = np.searchsorted(self.out_x0, self.px + REACH, "right")
            for j in range(lo, hi):
                f = self.outdoor[j]
                if f.loot is not None and not f.searched:
                    d = self._reach(f)
                    if d is not None and d < bd:
                        best, bd = ("out", j), d
        return best

    def _start_search(self):
        tgt = self.near_container()
        if tgt is None:
            return
        f = self._get(tgt)
        self.search = tgt
        self.search_t = 0.0
        self.search_dur = config.SEARCH_TIME.get(f.kind, 2.0)
        # дивимося на контейнер
        self.heading = float(np.arctan2((f.y0 + f.y1) / 2 - self.py, (f.x0 + f.x1) / 2 - self.px))

    def _cancel_search(self):
        self.search = None
        self.search_t = 0.0

    def _tick_search(self, dt):
        self.search_t += dt
        if self.search_t < self.search_dur:
            return
        f = self._get(self.search)
        f.searched = True
        for k, v in f.loot.items():
            self.inv[k] += v
        if f.loot:
            self.found_text = "Знайдено: " + ", ".join(
                f"{config.RESOURCE_LABELS[k]} +{v}" for k, v in f.loot.items())
        else:
            self.found_text = "Порожньо"
        self.found_t = 3.0
        self._cancel_search()

    def inventory_text(self):
        return " | ".join(f"{config.RESOURCE_LABELS[k]} {v}" for k, v in self.inv.items())

    # --- Вибірка видимого -------------------------------------------------
    def visible(self, hw, hh):
        """Усе, що потрапляє у прямокутник ±hw, ±hh метрів навколо гравця."""
        x, y, cm = self.px, self.py, self.cm
        n = self.world.size

        ix0, ix1 = max(int((x - hw) // cm), 0), min(int((x + hw) // cm) + 1, n)
        iy0, iy1 = max(int((y - hh) // cm), 0), min(int((y + hh) // cm) + 1, n)
        sub = self.roads[iy0:iy1, ix0:ix1]
        ry, rx = np.nonzero(sub)
        road = (ry + iy0, rx + ix0, sub[ry, rx])

        r = self.rects
        if len(r):
            m = (r[:, 2] > x - hw) & (r[:, 0] < x + hw) & (r[:, 3] > y - hh) & (r[:, 1] < y + hh)
            bidx = np.nonzero(m)[0]
        else:
            bidx = np.zeros(0, int)

        def win(xs, arr, pad):
            lo = np.searchsorted(xs, x - hw - pad, "left")
            hi = np.searchsorted(xs, x + hw + pad, "right")
            a = arr[lo:hi]
            return a[np.abs(a[:, 1] - y) <= hh + pad]

        lo = np.searchsorted(self.out_x0, x - hw - 6.0, "left")
        hi = np.searchsorted(self.out_x0, x + hw, "right")
        oidx = [j for j in range(lo, hi) if self.outdoor[j].y1 > y - hh and self.outdoor[j].y0 < y + hh]
        return {"roads": road, "buildings": bidx, "outdoor": oidx,
                "zombies": self.zombies.view(x, y, hw, hh),
                "trees": win(self.tree_x, self.trees, 3.5),
                "rocks": win(self.rock_x, self.rocks, 2.5)}
