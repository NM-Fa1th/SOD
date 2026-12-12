"""Логіка гри без Kivy: стан гравця, рух, зіткнення, вибірка видимих об'єктів.

Координати: метри, x вправо, y ВНИЗ (як рядки масивів світу).
"""
import numpy as np

import config
from worldgen import water_mask
from zombies import Zombies

PLAYER_R = 0.4        # радіус гравця, м
TRUNK_R = 0.3         # радіус стовбура дерева (зіткнення), м
ROCK_K = 0.85         # частка радіуса каменя, що блокує рух
SPEED = 4.0           # макс. швидкість, м/с (біг підтюпцем)


class GameState:
    def __init__(self, world):
        self.world = world
        self.cm = config.CELL_M
        self.size_m = world.size * self.cm
        self.water = water_mask(world.biome)
        self.roads = world.roads

        self.rects = np.array([[b.x, b.y, b.x + b.w, b.y + b.h] for b in world.buildings],
                              dtype=float).reshape(-1, 4)
        # Дерева й каміння відсортовані за x: швидка вибірка вікна через searchsorted
        t = world.trees if world.trees is not None else np.zeros((0, 3), np.float32)
        r = world.rocks if world.rocks is not None else np.zeros((0, 3), np.float32)
        self.trees = t[np.argsort(t[:, 0], kind="stable")]
        self.rocks = r[np.argsort(r[:, 0], kind="stable")]
        self.tree_x = self.trees[:, 0].copy()
        self.rock_x = self.rocks[:, 0].copy()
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

    # --- Растри 1 м для швидких перевірок (зомбі, видимість) ---------------
    def _build_rasters(self):
        n = int(self.size_m)
        wall = np.zeros((n, n), bool)
        for x0, y0, x1, y1 in self.rects.astype(int):
            wall[y0:y1, x0:x1] = True
        obst = wall | self.water.repeat(self.cm, 0).repeat(self.cm, 1)
        if len(self.trees):
            obst[np.clip(self.trees[:, 1].astype(int), 0, n - 1),
                 np.clip(self.trees[:, 0].astype(int), 0, n - 1)] = True
        for x, y, r in self.rocks:
            ix, iy = int(x), int(y)
            k = 1 if r * ROCK_K > 1.0 else 0
            obst[max(iy - k, 0):iy + k + 1, max(ix - k, 0):ix + k + 1] = True
        self.wall, self.obst, self.n1 = wall, obst, n

    def cell_blocked(self, x, y):
        """Векторно: чи клітинка 1x1 м із цією точкою непрохідна (зовні мапи = так)."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
        out = (ix < 0) | (iy < 0) | (ix >= self.n1) | (iy >= self.n1)
        v = self.obst[np.clip(iy, 0, self.n1 - 1), np.clip(ix, 0, self.n1 - 1)]
        return out | v

    def line_clear(self, x, y, px, py, max_len):
        """Векторно: чи видно (px, py) із точок (x, y), тобто немає стін на прямій."""
        k = int(max_len) + 1
        t = np.linspace(0.0, 1.0, k)[None, :]
        sx = x[:, None] + (px - x[:, None]) * t
        sy = y[:, None] + (py - y[:, None]) * t
        ix = np.clip(sx.astype(int), 0, self.n1 - 1)
        iy = np.clip(sy.astype(int), 0, self.n1 - 1)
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

    def blocked(self, x, y):
        R = PLAYER_R
        if x - R < 0 or y - R < 0 or x + R >= self.size_m or y + R >= self.size_m:
            return True
        for ox, oy in ((0, 0), (R, 0), (-R, 0), (0, R), (0, -R)):
            if self.is_water(x + ox, y + oy):
                return True
        if len(self.rects):
            r = self.rects
            near = ((r[:, 0] - R < x) & (x < r[:, 2] + R) & (r[:, 1] - R < y) & (y < r[:, 3] + R))
            if near.any():
                q = r[near]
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
        dx, dy = vx * SPEED * mult * dt, vy * SPEED * mult * dt
        if dx and not self.blocked(self.px + dx, self.py):
            self.px += dx
        if dy and not self.blocked(self.px, self.py + dy):
            self.py += dy

    # --- Один ігровий кадр: гравець + бій + зомбі --------------------------
    def update(self, vx, vy, dt, sprint=False, attack=False):
        """vx, vy: світові осі, довжина 0..1. sprint: утримується; attack: натиснуто в цьому кадрі."""
        dt = min(dt, 0.05)
        P = config.PLAYER
        mag = min(1.0, (vx * vx + vy * vy) ** 0.5)
        moving = mag > 0.01

        if self.exhausted and self.stamina >= P["exhaust_recover"]:
            self.exhausted = False
        sprinting = bool(sprint and moving and self.stamina > 0 and not self.exhausted)
        if sprinting:
            self.stamina -= P["stamina_drain"] * dt
            self.regen_t = 0.6
            if self.stamina <= 0:
                self.stamina, self.exhausted = 0.0, True
        else:
            self.regen_t -= dt
            if self.regen_t <= 0:
                self.stamina = min(P["stamina"], self.stamina + P["stamina_regen"] * dt)
        self.sprinting = sprinting
        self.step(vx, vy, dt, P["sprint_mult"] if sprinting else 1.0)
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
            self.kills += self.zombies.hit(self.px, self.py, self.heading, P["melee_range"],
                                           P["melee_arc_deg"], P["melee_dmg"], P["knockback"])

        # Шум залежить від дії
        nz = P["noise"]
        if self.noise_t > 0:
            noise = nz["attack"]
        elif sprinting:
            noise = nz["sprint"]
        elif moving:
            noise = nz["jog"] if mag > 0.7 else nz["walk"]
        else:
            noise = nz["idle"]

        dmg = self.zombies.update(dt, self.px, self.py, noise)
        if dmg > 0:
            self.hp -= dmg
            self.hurt_t, self.hp_regen_t = 0.25, P["hp_regen_delay"]
        self.hurt_t -= dt
        self.hp_regen_t -= dt
        if self.hp_regen_t <= 0 and self.hp < P["hp"]:
            self.hp = min(P["hp"], self.hp + P["hp_regen"] * dt)
        self.msg_t -= dt
        if self.hp <= 0:
            self._die()

    def _die(self):
        """Поки без перма-смерті: відродження на старті, зомбі втрачають слід."""
        P = config.PLAYER
        self.deaths += 1
        self.hp, self.stamina, self.exhausted = float(P["hp"]), float(P["stamina"]), False
        self.px, self.py = self.spawn_pos
        self.msg_t = 3.0
        self.zombies.calm_all()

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

        return {"roads": road, "buildings": bidx,
                "zombies": self.zombies.view(x, y, hw, hh),
                "trees": win(self.tree_x, self.trees, 3.5),
                "rocks": win(self.rock_x, self.rocks, 2.5)}
