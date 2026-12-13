"""Лут просто неба (без Kivy): розбиті машини, сумки, смітники, ящики.

Предмети — це Furn (як меблі в інтер'єрах): прямокутники в метрах із лутом. Машини, смітники й ящики
твердо блокують рух, сумки — ні (на них можна стати). Усе детерміновано від seed світу.
"""
import numpy as np

import config
from interiors import Furn
from worldgen import water_mask

CAR_COLORS = [(150, 40, 40), (60, 80, 120), (150, 150, 150), (200, 190, 120), (70, 100, 70), (40, 40, 45), (170, 110, 50)]
BAG_COLORS = [(105, 85, 60), (70, 90, 70), (110, 60, 50), (60, 70, 100), (130, 110, 60)]
SIZES = {"car": (4.4, 2.0), "van": (5.2, 2.2), "bag": (0.9, 0.6), "dumpster": (2.0, 1.2), "crate_out": (1.2, 1.2)}


def _roll(rng, table):
    for _ in range(3):
        loot = {}
        for res, lo, hi, p in table:
            if rng.random() < p:
                n = int(rng.integers(lo, hi + 1))
                if n:
                    loot[res] = loot.get(res, 0) + n
        if loot:
            return loot
    return {}


def build_outdoor(world, trees, rocks):
    """Список Furn просто неба, відсортований за x0. trees/rocks: масиви (N,3) x, y, радіус."""
    cfg = config.OUTDOOR
    rng = np.random.default_rng((world.seed, 777))
    cm, size = config.CELL_M, world.size * config.CELL_M
    water = water_mask(world.biome)
    roads = world.roads
    items = []
    B = np.array([[b.x, b.y, b.x + b.w, b.y + b.h] for b in world.buildings], float).reshape(-1, 4)

    doors = []
    for b in world.buildings:
        mx, my = b.x + b.w / 2, b.y + b.h / 2
        doors.append({"N": (mx, b.y), "S": (mx, b.y + b.h), "W": (b.x, my), "E": (b.x + b.w, my)}[b.door])
    doors = np.array(doors, float).reshape(-1, 2)
    T = trees[np.argsort(trees[:, 0])] if len(trees) else np.zeros((0, 3))
    R = rocks[np.argsort(rocks[:, 0])] if len(rocks) else np.zeros((0, 3))
    placed = np.zeros((0, 4))

    def free(x0, y0, x1, y1, allow_roads=True):
        nonlocal placed
        if x0 < 1 or y0 < 1 or x1 > size - 1 or y1 > size - 1:
            return False
        for px, py in ((x0, y0), (x1, y0), (x0, y1), (x1, y1), ((x0 + x1) / 2, (y0 + y1) / 2)):
            if water[int(py // cm), int(px // cm)]:
                return False
        if len(B) and ((B[:, 0] - 1.2 < x1) & (x0 < B[:, 2] + 1.2) & (B[:, 1] - 1.2 < y1) & (y0 < B[:, 3] + 1.2)).any():
            return False
        d = cfg["door_clear_m"]
        if len(doors) and ((doors[:, 0] > x0 - d) & (doors[:, 0] < x1 + d) & (doors[:, 1] > y0 - d) & (doors[:, 1] < y1 + d)).any():
            return False
        if len(placed) and ((placed[:, 0] - 0.5 < x1) & (x0 < placed[:, 2] + 0.5) & (placed[:, 1] - 0.5 < y1) & (y0 < placed[:, 3] + 0.5)).any():
            return False
        for arr, pad in ((T, 0.6), (R, 0.0)):
            if len(arr):
                lo, hi = np.searchsorted(arr[:, 0], [x0 - 4, x1 + 4])
                a = arr[lo:hi]
                if len(a):
                    r = a[:, 2] * (0.9 if pad == 0.0 else 0.0) + pad
                    dx = np.clip(a[:, 0], x0, x1) - a[:, 0]
                    dy = np.clip(a[:, 1], y0, y1) - a[:, 1]
                    if ((dx * dx + dy * dy) < r * r).any():
                        return False
        return True

    def add(kind, cx, cy, horizontal=True, table="car"):
        nonlocal placed
        w, h = SIZES[kind]
        if not horizontal:
            w, h = h, w
        x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
        if not free(x0, y0, x1, y1):
            return False
        col = (CAR_COLORS[int(rng.integers(len(CAR_COLORS)))] if kind in ("car", "van")
               else BAG_COLORS[int(rng.integers(len(BAG_COLORS)))] if kind == "bag" else None)
        items.append(Furn(kind, x0, y0, x1, y1, _roll(rng, config.LOOT[table]), False, col, kind != "bag"))
        placed = np.vstack([placed, [x0, y0, x1, y1]])
        return True

    def car_at(cx, cy, horizontal):
        return add("van" if rng.random() < 0.2 else "car", cx, cy, horizontal, "car")

    # --- Машини вздовж доріг
    ry, rx = np.nonzero(roads)
    typ = roads[ry, rx]
    w = np.array([cfg["car_road_weight"].get(int(t), 0.0) for t in typ])
    if len(w) and w.sum() > 0:
        for i in rng.choice(len(w), size=min(cfg["cars"] * 3, len(w)), replace=False, p=w / w.sum()):
            if sum(1 for it in items if it.kind in ("car", "van")) >= cfg["cars"]:
                break
            y, x = int(ry[i]), int(rx[i])
            horiz = (roads[y, max(x - 1, 0)] > 0) + (roads[y, min(x + 1, world.size - 1)] > 0) >= \
                    (roads[max(y - 1, 0), x] > 0) + (roads[min(y + 1, world.size - 1), x] > 0)
            car_at((x + rng.random()) * cm, (y + rng.random()) * cm, bool(horiz))

    def ring(b, lo, hi):
        """Випадкова точка навколо будівлі на відстані lo..hi м від її контуру."""
        for _ in range(12):
            ang = rng.random() * 2 * np.pi
            cx, cy = b.x + b.w / 2, b.y + b.h / 2
            dx, dy = np.cos(ang), np.sin(ang)
            t = min((b.w / 2) / max(abs(dx), 1e-6), (b.h / 2) / max(abs(dy), 1e-6)) + rng.uniform(lo, hi)
            yield cx + dx * t, cy + dy * t

    def around(b, n, kind, table, lo, hi):
        done = 0
        for px, py in ring(b, lo, hi):
            if done >= n:
                break
            if add(kind, px, py, bool(rng.random() < 0.5), table):
                done += 1

    for b in world.buildings:
        if b.kind == "gas":
            around(b, int(rng.integers(cfg["cars_per_gas"][0], cfg["cars_per_gas"][1] + 1)), "car", "car", 3.0, 9.0)
        if b.kind in ("gas", "warehouse", "farm"):
            around(b, int(rng.integers(cfg["crates_per_site"][0], cfg["crates_per_site"][1] + 1)), "crate_out", "crate_out", 1.5, 4.0)
        if b.kind == "camping":
            around(b, int(rng.integers(cfg["bags_per_camp"][0], cfg["bags_per_camp"][1] + 1)), "bag", "bag", 1.0, 3.5)

    # --- Смітники біля будинків і магазинів
    homes = [b for b in world.buildings if b.kind in ("house", "shop", "pharmacy")]
    n = 0
    for k in rng.permutation(len(homes)):
        if n >= cfg["dumpsters"] or not homes:
            break
        for px, py in ring(homes[k], 1.2, 3.5):
            if add("dumpster", px, py, bool(rng.random() < 0.5), "dumpster"):
                n += 1
                break

    # --- Загублені сумки біля доріг
    ok = np.nonzero(typ != 3)[0] if len(typ) else []
    for _ in range(cfg["bags_random"] * 4):
        if sum(1 for it in items if it.kind == "bag") >= cfg["bags_random"] + 3 * len(world.buildings) // 10 or len(ok) == 0:
            break
        i = ok[int(rng.integers(len(ok)))]
        add("bag", (rx[i] + rng.random()) * cm + rng.uniform(-8, 8), (ry[i] + rng.random()) * cm + rng.uniform(-8, 8),
            bool(rng.random() < 0.5), "bag")

    items.sort(key=lambda f: f.x0)
    return items
