"""Інтер'єри будівель (без Kivy): стіни, двері, кімнати, меблі, контейнери з лутом.

Сітка 0.5 м у межах будівлі. Усе детерміноване: rng = (seed світу, номер будівлі).
Гарантії: у кожну кімнату можна пройти від вхідних дверей, ніщо не перекриває дверні отвори.
"""
from collections import deque
from dataclasses import dataclass, field

import numpy as np

import config

CELL = 0.5
FREE, WALL, FURN = 0, 1, 2

# назва: (ширина, висота в клітинках, колір, тип лута або None)
CATALOG = {
    "bed":      (3, 4, (205, 170, 175), None),
    "wardrobe": (3, 1, (130, 95, 60), "wardrobe"),
    "dresser":  (2, 1, (150, 110, 70), "dresser"),
    "couch":    (5, 2, (120, 130, 160), None),
    "table":    (4, 3, (165, 125, 80), None),
    "tv":       (2, 1, (60, 60, 70), None),
    "fridge":   (2, 2, (225, 230, 235), "fridge"),
    "cupboard": (3, 1, (150, 115, 75), "cupboard"),
    "counter":  (5, 2, (190, 190, 195), "counter"),
    "tub":      (4, 2, (210, 225, 235), None),
    "toilet":   (1, 1, (235, 235, 235), None),
    "shelf":    (6, 1, (110, 120, 140), "shelf"),
    "crate":    (2, 2, (150, 120, 70), "crate"),
    "bag":      (2, 1, (105, 85, 60), "bag"),
}
FLOOR_COLORS = {"living": (190, 165, 130), "kitchen": (200, 205, 210), "bedroom": (215, 190, 195),
                "bath": (190, 220, 230), "storage": (160, 155, 150), "shop": (205, 200, 190),
                "pharmacy": (215, 225, 225), "warehouse": (150, 150, 145), "office": (185, 170, 140),
                "camp": (170, 150, 110)}


@dataclass
class Furn:
    kind: str
    x0: float
    y0: float
    x1: float
    y1: float
    loot: dict = None          # {"food": 2, ...} або None, якщо не контейнер
    searched: bool = False
    color: tuple = None       # свій колір (для предметів просто неба)
    solid: bool = True        # чи блокує рух


@dataclass
class Interior:
    walls: list = field(default_factory=list)     # [(x0, y0, x1, y1)] метри
    rooms: list = field(default_factory=list)     # [(x0, y0, x1, y1, тип)] метри
    furn: list = field(default_factory=list)      # [Furn]


def _rects(mask):
    """Мінімум прямокутників (у клітинках), що покривають True-клітинки маски."""
    out, open_ = [], {}
    H, W = mask.shape
    for y in range(H + 1):
        runs = set()
        if y < H:
            row = np.concatenate(([0], mask[y].astype(np.int8), [0]))
            d = np.diff(row)
            runs = set(zip(np.nonzero(d == 1)[0].tolist(), np.nonzero(d == -1)[0].tolist()))
        for key in list(open_):
            if key not in runs:
                out.append((key[0], open_.pop(key), key[1], y))
        for key in runs:
            open_.setdefault(key, y)
    return out


def _forbidden(doorways, x0, y0, x1, y1, axis):
    """Координати, де нову стіну ставити не можна (інакше вона заблокує існуючі двері)."""
    bad = set()
    for orient, fixed, lo, hi in doorways:
        if axis == "v" and orient == "h" and fixed in (y0 - 1, y1):
            bad.update(range(lo - 1, hi + 2))
        if axis == "h" and orient == "v" and fixed in (x0 - 1, x1):
            bad.update(range(lo - 1, hi + 2))
    return bad


def _split_rooms(rng, grid, kind, doorways):
    cfg = config.INTERIOR
    plan = cfg["plan"][kind]
    mr, dc = cfg["min_room_cells"], cfg["door_cells"]
    H, W = grid.shape
    leaves = []

    def rec(x0, y0, x1, y1, depth):
        w, h = x1 - x0, y1 - y0
        can_v, can_h = w >= 2 * mr + 1, h >= 2 * mr + 1
        if (depth >= plan["splits"] or not (can_v or can_h)
                or w * h / 4 < plan["min_area"] or rng.random() > plan["p"]):
            leaves.append((x0, y0, x1, y1))
            return
        axes = [a for a, ok in (("v", can_v), ("h", can_h)) if ok]
        if len(axes) == 2:
            axes = ["v", "h"] if (w >= h) == (rng.random() < 0.75) else ["h", "v"]
        for axis in axes:
            if axis == "v":
                lo_, hi_ = x0 + mr, x1 - mr - 1
                bad = _forbidden(doorways, x0, y0, x1, y1, "v")
                cand = [c for c in range(lo_, hi_ + 1) if c not in bad]
            else:
                lo_, hi_ = y0 + mr, y1 - mr - 1
                bad = _forbidden(doorways, x0, y0, x1, y1, "h")
                cand = [c for c in range(lo_, hi_ + 1) if c not in bad]
            if not cand:
                continue
            mid = (lo_ + hi_) / 2
            cand.sort(key=lambda c: abs(c - mid))                 # ближче до середини
            c = cand[int(rng.integers(0, max(1, min(len(cand), 5))))]
            if axis == "v":
                g0 = int(rng.integers(y0 + 1, y1 - dc))           # отвір не впритул до кутів
                grid[y0:y1, c] = WALL
                grid[g0:g0 + dc, c] = FREE
                doorways.append(("v", c, g0, g0 + dc - 1))
                rec(x0, y0, c, y1, depth + 1)
                rec(c + 1, y0, x1, y1, depth + 1)
            else:
                g0 = int(rng.integers(x0 + 1, x1 - dc))
                grid[c, x0:x1] = WALL
                grid[c, g0:g0 + dc] = FREE
                doorways.append(("h", c, g0, g0 + dc - 1))
                rec(x0, y0, x1, c, depth + 1)
                rec(x0, c + 1, x1, y1, depth + 1)
            return
        leaves.append((x0, y0, x1, y1))

    rec(1, 1, W - 1, H - 1, 0)
    return leaves


def _room_types(rng, kind, rooms, door_room):
    area = [(r[2] - r[0]) * (r[3] - r[1]) for r in rooms]
    types = [None] * len(rooms)
    if kind in ("house", "farm"):
        types[door_room] = "living"
        order = ["bedroom", "kitchen", "bedroom", "bath", "storage", "storage"]
        rest = sorted((i for i in range(len(rooms)) if i != door_room), key=lambda i: -area[i])
        for k, i in enumerate(rest):
            types[i] = order[min(k, len(order) - 1)]
    else:
        main = {"shop": "shop", "pharmacy": "pharmacy", "warehouse": "warehouse",
                "gas": "shop", "camping": "camp"}[kind]
        side = "office" if kind == "warehouse" else "storage"
        types = [main if i == door_room else side for i in range(len(rooms))]
    return types


def build_interior(rng, b):
    """Інтер'єр однієї будівлі b (World Building) -> Interior."""
    dc = config.INTERIOR["door_cells"]
    W, H = b.w * 2, b.h * 2
    grid = np.zeros((H, W), np.uint8)
    grid[0, :] = grid[-1, :] = WALL
    grid[:, 0] = grid[:, -1] = WALL

    # Вхідні двері посередині сторони
    cx, cy = W // 2, H // 2
    if b.door == "N":
        grid[0, cx - 1:cx - 1 + dc] = FREE
        doorways = [("h", 0, cx - 1, cx - 2 + dc)]
        inside = (1, cx)
    elif b.door == "S":
        grid[H - 1, cx - 1:cx - 1 + dc] = FREE
        doorways = [("h", H - 1, cx - 1, cx - 2 + dc)]
        inside = (H - 2, cx)
    elif b.door == "W":
        grid[cy - 1:cy - 1 + dc, 0] = FREE
        doorways = [("v", 0, cy - 1, cy - 2 + dc)]
        inside = (cy, 1)
    else:
        grid[cy - 1:cy - 1 + dc, W - 1] = FREE
        doorways = [("v", W - 1, cy - 1, cy - 2 + dc)]
        inside = (cy, W - 2)

    rooms = _split_rooms(rng, grid, b.kind, doorways)
    door_room = next(i for i, r in enumerate(rooms)
                     if r[0] <= inside[1] < r[2] and r[1] <= inside[0] < r[3])
    types = _room_types(rng, b.kind, rooms, door_room)

    # Зона біля дверей, де меблі ставити не можна
    reserved = np.zeros((H, W), bool)
    for orient, fixed, lo, hi in doorways:
        if orient == "h":
            reserved[max(fixed - 3, 0):fixed + 4, max(lo - 3, 0):hi + 4] = True
        else:
            reserved[max(lo - 3, 0):hi + 4, max(fixed - 3, 0):fixed + 4] = True

    placed = []        # (kind, x, y, w, h) у клітинках

    def try_put(room, name, side=None):
        rw, rh, *_ = CATALOG[name]
        x0, y0, x1, y1 = room
        for _ in range(14):
            sd = side or int(rng.integers(4))                 # 0 верх, 1 низ, 2 ліво, 3 право
            w, h = (rw, rh) if sd < 2 else (rh, rw)
            if x1 - x0 < w or y1 - y0 < h:
                continue
            if sd == 0:
                x, y = int(rng.integers(x0, x1 - w + 1)), y0
            elif sd == 1:
                x, y = int(rng.integers(x0, x1 - w + 1)), y1 - h
            elif sd == 2:
                x, y = x0, int(rng.integers(y0, y1 - h + 1))
            else:
                x, y = x1 - w, int(rng.integers(y0, y1 - h + 1))
            if (grid[y:y + h, x:x + w] == FREE).all() and not reserved[y:y + h, x:x + w].any():
                grid[y:y + h, x:x + w] = FURN
                placed.append((name, x, y, w, h))
                return True
        return False

    def lattice(room, name, pitch_x, pitch_y, margin=4):
        rw, rh, *_ = CATALOG[name]
        x0, y0, x1, y1 = room
        for y in range(y0 + margin, y1 - margin - rh + 1, pitch_y):
            for x in range(x0 + margin, x1 - margin - rw + 1, pitch_x):
                if (grid[y:y + rh, x:x + rw] == FREE).all() and not reserved[y:y + rh, x:x + rw].any():
                    grid[y:y + rh, x:x + rw] = FURN
                    placed.append((name, x, y, rw, rh))

    def put(room, name, lo, hi=None):
        for _ in range(int(rng.integers(lo, (hi if hi is not None else lo) + 1))):
            try_put(room, name)

    for room, typ in zip(rooms, types):
        if typ == "living":
            put(room, "couch", 1); put(room, "table", 1); put(room, "tv", 1); put(room, "cupboard", 0, 1)
        elif typ == "kitchen":
            put(room, "fridge", 1); put(room, "counter", 1); put(room, "cupboard", 1, 2); put(room, "table", 0, 1)
        elif typ == "bedroom":
            put(room, "bed", 1, 2); put(room, "wardrobe", 1); put(room, "dresser", 0, 1)
        elif typ == "bath":
            put(room, "tub", 1); put(room, "toilet", 1)
        elif typ == "storage":
            put(room, "crate", 2, 5); put(room, "shelf", 0, 2)
        elif typ in ("shop", "pharmacy"):
            put(room, "shelf", 3, 6); put(room, "counter", 1)
            if room[2] - room[0] >= 14 and room[3] - room[1] >= 12:
                lattice(room, "shelf", 9, 6)
        elif typ == "warehouse":
            put(room, "shelf", 3, 5)
            lattice(room, "crate", 6, 6)
        elif typ == "office":
            put(room, "table", 1); put(room, "cupboard", 1); put(room, "crate", 0, 1)
        elif typ == "camp":
            put(room, "bed", 2); put(room, "crate", 1, 2); put(room, "bag", 1, 2)

    # Перевірка прохідності: від дверей має бути досяжний кожен отвір і кожен контейнер
    def reachable():
        seen = np.zeros((H, W), bool)
        q = deque([inside])
        seen[inside] = True
        while q:
            y, x = q.popleft()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < H and 0 <= xx < W and not seen[yy, xx] and grid[yy, xx] == FREE:
                    seen[yy, xx] = True
                    q.append((yy, xx))
        return seen

    def ok(seen):
        for orient, fixed, lo, hi in doorways:
            cells = [(fixed, c) for c in range(lo, hi + 1)] if orient == "h" else [(c, fixed) for c in range(lo, hi + 1)]
            if not all(grid[c] != FREE or seen[c] for c in cells):
                return False
        for name, x, y, w, h in placed:
            if CATALOG[name][3]:
                ring = seen[max(y - 1, 0):y + h + 1, max(x - 1, 0):x + w + 1]
                if not ring.any():
                    return False
        return True

    # Скільки контейнерів з лутом: залежить від розміру будівлі (малі ~1, середні ~3, великі ~5), ~10% порожні
    lc = config.LOOT_COUNT
    area = b.w * b.h
    mean = lc["kind_mean"].get(b.kind) or next(m for bound, m in lc["tiers"] if area < bound)
    n_loot = 0 if rng.random() < lc["empty_p"] else 1 + int(rng.poisson(max(mean / (1 - lc["empty_p"]) - 1, 0)))
    extra_kinds = (["cupboard", "crate", "dresser", "bag"] if b.kind in ("house", "farm")
                   else ["bag", "crate"] if b.kind == "camping" else ["crate", "shelf", "cupboard", "bag"])
    for _ in range(40):
        if sum(1 for p_ in placed if CATALOG[p_[0]][3]) >= n_loot:
            break
        try_put(rooms[int(rng.integers(len(rooms)))], extra_kinds[int(rng.integers(len(extra_kinds)))])

    while placed and not ok(reachable()):          # запасний варіант: прибираємо меблі з кінця
        name, x, y, w, h = placed.pop()
        grid[y:y + h, x:x + w] = FREE

    # Переклад у метри
    it = Interior()
    for x0, y0, x1, y1 in _rects(grid == WALL):
        it.walls.append((b.x + x0 * CELL, b.y + y0 * CELL, b.x + x1 * CELL, b.y + y1 * CELL))
    for (x0, y0, x1, y1), typ in zip(rooms, types):
        it.rooms.append((b.x + x0 * CELL, b.y + y0 * CELL, b.x + x1 * CELL, b.y + y1 * CELL, typ))
    cont = [i for i, p_ in enumerate(placed) if CATALOG[p_[0]][3]]
    chosen = set(int(i) for i in rng.permutation(cont)[:n_loot]) if cont else set()
    for idx, (name, x, y, w, h) in enumerate(placed):
        loot_key = CATALOG[name][3]
        loot = None
        if loot_key and idx in chosen:
            table = config.LOOT.get(f"{loot_key}_{b.kind}") or config.LOOT[loot_key]
            for _ in range(3):                                   # зазвичай щось знаходиться
                loot = {}
                for res, lo, hi, p in table:
                    if rng.random() < p:
                        n = int(rng.integers(lo, hi + 1))
                        if n:
                            loot[res] = loot.get(res, 0) + n
                if loot:
                    break
        it.furn.append(Furn(name, b.x + x * CELL, b.y + y * CELL, b.x + (x + w) * CELL,
                            b.y + (y + h) * CELL, loot))
    return it


def build_all(world):
    """Інтер'єри всіх будівель світу (детерміновано від seed)."""
    return [build_interior(np.random.default_rng((world.seed, i)), b)
            for i, b in enumerate(world.buildings)]
