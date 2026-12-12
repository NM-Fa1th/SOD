"""Логіка гри без Kivy: стан гравця, рух, зіткнення, вибірка видимих об'єктів.

Координати: метри, x вправо, y ВНИЗ (як рядки масивів світу).
"""
import numpy as np

import config
from worldgen import water_mask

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

        self.px, self.py = self._spawn()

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

    def step(self, vx, vy, dt):
        """vx, vy: напрямок у світових осях (довжина 0..1); рух по осях окремо = ковзання вздовж стін."""
        dt = min(dt, 0.05)
        dx, dy = vx * SPEED * dt, vy * SPEED * dt
        if dx and not self.blocked(self.px + dx, self.py):
            self.px += dx
        if dy and not self.blocked(self.px, self.py + dy):
            self.py += dy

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
                "trees": win(self.tree_x, self.trees, 3.5),
                "rocks": win(self.rock_x, self.rocks, 2.5)}
