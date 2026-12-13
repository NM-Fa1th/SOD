"""Генерація світу на грубій сітці: біоми -> бази -> дороги -> будівлі (далі: дерева, каміння).

Принцип: кожен об'єкт ставиться через карту ваги (масив чисел на всю мапу),
далі випадкова клітинка обирається пропорційно вазі.
"""
from dataclasses import dataclass, field

try:
    import numpy as np
except ImportError:                      # автовстановлення numpy (pip у Pydroid / на ПК)
    import subprocess
    import sys
    print("[deps] numpy не знайдено, встановлюю...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "numpy"])
    except Exception as e:
        raise SystemExit("Не вдалося встановити numpy: %s\nВстанови вручну (Pydroid: меню Pip -> numpy)." % e)
    import numpy as np

import config  # noqa: E402

# Окремий генератор випадкових чисел на кожен шар: додавання нових шарів
# не змінює вже згенеровані (той самий seed дає ті самі біоми й бази).
LAYERS = {"biomes": 0, "bases": 1, "roads": 2, "buildings": 3, "nature": 4, "streets": 5, "dirt": 6}


@dataclass
class Base:
    x: int
    y: int
    radius: int
    kind: str = "village"     # "town" (містечко, щільна забудова) або "village"
    elong: float = 1.0        # витягнутість еліпса (1 = коло)
    rot: float = 0.0          # поворот еліпса, рад
    harm: tuple = ()          # гармоніки краю: ((k, амплітуда, фаза), ...) -> частки, вирости, затоки

    def edge(self, dx, dy):
        """Радіус краю зони (клітинок) у напрямку (dx, dy); працює з масивами."""
        a, b = self.radius * self.elong ** 0.5, self.radius / self.elong ** 0.5
        th = np.arctan2(dy, dx)
        t = th - self.rot
        r = a * b / np.sqrt((b * np.cos(t)) ** 2 + (a * np.sin(t)) ** 2)
        m = np.ones_like(th)
        for k, amp, ph in self.harm:
            m = m + amp * np.cos(k * th + ph)
        return r * np.maximum(m, 0.55)

    def inside(self, dx, dy, shrink=0.0):
        return np.hypot(dx, dy) <= self.edge(dx, dy) - shrink

    @property
    def reach(self):
        """Верхня межа відстані від центру до краю (клітинок)."""
        return int(np.ceil(self.radius * self.elong ** 0.5 * (1 + sum(h[1] for h in self.harm)))) + 1


def random_shape(rng, kind, radius):
    """Випадкова форма зони: витягнутий еліпс + гармоніки краю."""
    sh = config.BASES["shape"][kind]
    elong = float(rng.uniform(*sh["elong"]))
    harm = []
    ks = rng.choice([2, 3, 4, 5, 6], size=int(rng.integers(sh["harmonics"][0], sh["harmonics"][1] + 1)), replace=False)
    for k in ks:
        harm.append((int(k), float(rng.uniform(*sh["amp"])) / (1 + 0.15 * (k - 2)), float(rng.uniform(0, 2 * np.pi))))
    return Base(0, 0, radius, kind, elong, float(rng.uniform(0, np.pi)), tuple(harm))


@dataclass
class World:
    seed: int
    size: int
    biome: np.ndarray                      # (size, size) uint8, індекс у config.BIOMES
    bases: list = field(default_factory=list)
    roads: np.ndarray = None               # (size, size) uint8: ROAD_NONE / ROAD_MAIN / ROAD_SIDE
    buildings: list = field(default_factory=list)
    building_stats: dict = field(default_factory=dict)   # тип -> (поставлено, ціль)
    trees: np.ndarray = None    # (N, 3) float32: x, y, радіус крони (метри)
    rocks: np.ndarray = None    # (M, 3) float32: x, y, радіус (метри)


@dataclass
class Building:
    kind: str
    x: int          # лівий верхній кут, метри (y вниз, як рядки масиву)
    y: int
    w: int          # метри
    h: int
    door: str       # "N" / "E" / "S" / "W": сторона дверей (до найближчої дороги)


ROAD_NONE, ROAD_MAIN, ROAD_SIDE, ROAD_STREET, ROAD_DIRT = 0, 1, 2, 3, 4


def _rngs(seed):
    seqs = np.random.SeedSequence(seed).spawn(len(LAYERS))
    return {name: np.random.default_rng(seqs[i]) for name, i in LAYERS.items()}


# --- Шум ------------------------------------------------------------------
def _noise_layer(rng, size, k):
    """Один шар value-noise: сітка k x k випадкових значень, згладжена до size x size."""
    g = rng.random((k + 2, k + 2))
    xs = np.linspace(0, k, size, endpoint=False)
    i = xs.astype(int)
    t = xs - i
    t = t * t * (3 - 2 * t)  # smoothstep
    ty = t[:, None]
    tx = t[None, :]
    g00 = g[np.ix_(i, i)]
    g01 = g[np.ix_(i, i + 1)]
    g10 = g[np.ix_(i + 1, i)]
    g11 = g[np.ix_(i + 1, i + 1)]
    return (g00 * (1 - tx) * (1 - ty) + g01 * tx * (1 - ty)
            + g10 * (1 - tx) * ty + g11 * tx * ty)


def value_noise(rng, size, scale, octaves, persistence):
    out = np.zeros((size, size))
    amp, total = 1.0, 0.0
    for o in range(octaves):
        out += amp * _noise_layer(rng, size, max(1, int(scale * 2 ** o)))
        total += amp
        amp *= persistence
    return out / total


def warp_field(rng, field, amp, scale):
    """Спотворення поля іншим шумом (білінійна вибірка): органічні, неправильні межі."""
    n = field.shape[0]
    dx = (value_noise(rng, n, scale, 3, 0.5) - 0.5) * 2.0 * amp
    dy = (value_noise(rng, n, scale, 3, 0.5) - 0.5) * 2.0 * amp
    yy, xx = np.mgrid[0:n, 0:n]
    sx = np.clip(xx + dx, 0, n - 1.001)
    sy = np.clip(yy + dy, 0, n - 1.001)
    x0, y0 = sx.astype(int), sy.astype(int)
    fx, fy = sx - x0, sy - y0
    return (field[y0, x0] * (1 - fx) * (1 - fy) + field[y0, x0 + 1] * fx * (1 - fy)
            + field[y0 + 1, x0] * (1 - fx) * fy + field[y0 + 1, x0 + 1] * fx * fy)


# --- Шар 1: біоми ---------------------------------------------------------
def water_mask(biome):
    """Булева маска клітинок води (біоми з іменем "water")."""
    ids = [i for i, b in enumerate(config.BIOMES) if b["name"] == "water"]
    return np.isin(biome, ids)


def generate_biomes(rng, size):
    cfg = config.BIOME_NOISE
    noise = value_noise(rng, size, cfg["scale"], cfg["octaves"], cfg["persistence"])
    noise = warp_field(rng, noise, **config.WARP["biome"])

    biome = np.zeros((size, size), dtype=np.uint8)
    taken = np.zeros((size, size), dtype=bool)

    # Накладні біоми (вода): найнижчі значення власного шуму, відсоток від усієї мапи
    wn = config.WATER_NOISE
    for i, b in enumerate(config.BIOMES):
        if not b.get("overlay"):
            continue
        n2 = value_noise(rng, size, wn["scale"], wn["octaves"], wn["persistence"])
        n2 = warp_field(rng, n2, **config.WARP["water"])
        mask = (n2 <= np.quantile(n2, b["percent"] / 100.0)) & ~taken
        biome[mask] = i
        taken |= mask

    # Решта біомів: смуги шуму лише по суходолу, відсотки точні
    land = [i for i, b in enumerate(config.BIOMES) if not b.get("overlay")]
    percents = np.array([config.BIOMES[i]["percent"] for i in land], dtype=float)
    cum = np.cumsum(percents / percents.sum())
    thresholds = np.quantile(noise[~taken], cum[:-1])    # межі між біомами
    bands = np.digitize(noise, thresholds)
    land_ids = np.array(land, dtype=np.uint8)
    return np.where(taken, biome, land_ids[bands]).astype(np.uint8)


# --- Шар 2: бази ----------------------------------------------------------
def place_bases(rng, biome):
    cfg = config.BASES
    size = biome.shape[0]
    yy, xx = np.mgrid[0:size, 0:size]

    names = [b["name"] for b in config.BIOMES]
    bw = np.array([cfg["biome_weight"].get(n, 0.0) for n in names])
    base_w = bw[biome]                              # вага за біомом

    m = cfg["edge_margin"]
    water = water_mask(biome)
    dist_water = distance_transform(water) if water.any() else np.full((size, size), 1e9)

    dist = np.full((size, size), np.inf)            # відстань до найближчої бази
    bases = []
    # Які бази будуть містечками: випадкові, а не просто перші
    n_town = min(cfg["town_count"], cfg["max_count"])
    kinds = ["town"] * n_town + ["village"] * (cfg["max_count"] - n_town)
    rng.shuffle(kinds)
    for kind in kinds:
        # Радіус обираємо наперед: зона бази не має зачіпати воду
        r0, r1 = cfg["radius_cells_town"] if kind == "town" else cfg["radius_cells"]
        r = int(rng.integers(r0, r1 + 1))
        shape = random_shape(rng, kind, r)
        ext = shape.reach
        e = max(m, ext + 3)
        valid = np.zeros((size, size), dtype=bool)
        valid[e:size - e, e:size - e] = True
        w = base_w * valid * (dist_water >= ext)
        if bases:
            far = np.clip(dist / cfg["ref_dist"], 0.0, 1.0) ** cfg["dist_power"]
            ok = dist >= cfg["min_dist"]
            for ob in bases:                        # зони не мають зливатися
                ok &= np.hypot(xx - ob.x, yy - ob.y) >= ob.reach + ext * 0.8 + 4
            w = w * far * ok
        total = w.sum()
        if total <= 0:
            break                                   # вільних місць більше нема
        idx = rng.choice(w.size, p=(w / total).ravel())
        y, x = divmod(int(idx), size)
        shape.x, shape.y = x, y
        bases.append(shape)
        dist = np.minimum(dist, np.hypot(xx - x, yy - y))
    return bases


# --- Шар 3: дороги --------------------------------------------------------
import heapq  # noqa: E402

_SQRT2 = 2 ** 0.5
_DIRS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, _SQRT2), (1, -1, _SQRT2), (-1, 1, _SQRT2), (-1, -1, _SQRT2)]


def astar(cost, start, goal, hmin, hweight):
    """Найдешевший шлях по карті вартості. start/goal = (y, x). Повертає список (y, x)."""
    size = cost.shape[0]
    flat = cost.ravel().tolist()
    n = size * size
    gy, gx = goal
    s = start[0] * size + start[1]
    t = gy * size + gx

    g = [float("inf")] * n
    prev = [-1] * n
    closed = bytearray(n)
    g[s] = 0.0
    heap = [(0.0, s)]
    hk = hmin * hweight
    push, pop = heapq.heappush, heapq.heappop

    while heap:
        _, i = pop(heap)
        if closed[i]:
            continue
        if i == t:
            break
        closed[i] = 1
        y, x = divmod(i, size)
        gi = g[i]
        for dx, dy, step in _DIRS:
            nx, ny = x + dx, y + dy
            if nx < 0 or ny < 0 or nx >= size or ny >= size:
                continue
            ni = ny * size + nx
            if closed[ni]:
                continue
            ng = gi + step * flat[ni]
            if ng < g[ni]:
                g[ni] = ng
                prev[ni] = i
                ax, ay = abs(nx - gx), abs(ny - gy)
                h = (ax + ay + (_SQRT2 - 2) * min(ax, ay)) * hk
                push(heap, (ng + h, ni))

    path = []
    i = t
    while i != -1:
        path.append(divmod(i, size))
        i = prev[i]
    return path[::-1]


def _mark_path(path, roads, cost, kind, discount):
    for y, x in path:
        if roads[y, x] == ROAD_NONE:
            roads[y, x] = kind
            cost[y, x] *= discount


def _road_graph(rng, bases, extra):
    """Ребра між базами: мінімальне остовне дерево (Prim) + кілька додаткових коротких."""
    n = len(bases)
    if n < 2:
        return []

    def d(i, j):
        return ((bases[i].x - bases[j].x) ** 2 + (bases[i].y - bases[j].y) ** 2) ** 0.5

    in_tree = {0}
    edges = []
    while len(in_tree) < n:
        best = min(((d(i, j), i, j) for i in in_tree for j in range(n) if j not in in_tree))
        edges.append((best[1], best[2]))
        in_tree.add(best[2])

    used = {frozenset(e) for e in edges}
    rest = sorted((d(i, j), i, j) for i in range(n) for j in range(i + 1, n)
                  if frozenset((i, j)) not in used)
    pool = rest[:max(extra * 2, extra)]          # серед найкоротших вибираємо випадкові
    if pool and extra > 0:
        pick = rng.choice(len(pool), size=min(extra, len(pool)), replace=False)
        edges += [(pool[k][1], pool[k][2]) for k in pick]
    return edges


def generate_roads(rng, biome, bases):
    cfg = config.ROADS
    size = biome.shape[0]
    names = [b["name"] for b in config.BIOMES]

    # Базова вартість за біомом; для кожної дороги додається власний шум (звивистість),
    # тому дороги не повторюють одну й ту саму лінію і не виходять довгими прямими.
    bc = np.array([cfg["biome_cost"].get(nm, 3.0) for nm in names])
    base = bc[biome].astype(float)
    strength = cfg["noise_strength"]
    disc = cfg["road_discount"]
    hmin = float(base.min()) * (1.0 - strength) * disc
    hw = cfg["astar_weight"]

    def path_cost():
        n = value_noise(rng, size, cfg["noise_scale"], 3, 0.5)
        return base * (1.0 + strength * (n - 0.5) * 2.0)

    roads = np.zeros((size, size), dtype=np.uint8)

    # 3a. Головні дороги між базами
    for i, j in _road_graph(rng, bases, cfg["extra_edges"]):
        a, b = bases[i], bases[j]
        path = astar(path_cost(), (a.y, a.x), (b.y, b.x), hmin, hw)
        _mark_path(path, roads, base, ROAD_MAIN, disc)

    # 3b. Бічні дороги: від найближчої дороги до віддаленої точки
    if not roads.any():
        return roads
    sw = np.array([cfg["side_biome_weight"].get(nm, 0.0) for nm in names])
    lo, hi = cfg["side_len"]
    m = cfg["side_margin"]
    for _ in range(cfg["side_roads"]):
        pts = np.argwhere(roads > 0).astype(np.int32)           # (R, 2): y, x
        cy = rng.integers(m, size - m, 400).astype(np.int32)
        cx = rng.integers(m, size - m, 400).astype(np.int32)
        dy = cy[:, None] - pts[None, :, 0]
        dx = cx[:, None] - pts[None, :, 1]
        d = np.sqrt((dy * dy + dx * dx).astype(np.float32))
        nearest = d.argmin(axis=1)
        dmin = d.min(axis=1)
        w = sw[biome[cy, cx]] * ((dmin >= lo) & (dmin <= hi))
        total = w.sum()
        if total <= 0:
            continue
        k = int(rng.choice(len(w), p=w / total))
        start = tuple(pts[nearest[k]])
        path = astar(path_cost(), start, (int(cy[k]), int(cx[k])), hmin, hw)
        _mark_path(path, roads, base, ROAD_SIDE, disc)
    return roads


# --- Шар 3b: вулиці міст і сіл -------------------------------------------
def _line_offsets(rng, spacing, limit):
    """Позиції ліній від центру (0) в обидва боки з випадковим кроком, не далі limit."""
    pos = [0]
    for sign in (1, -1):
        p = 0
        while True:
            p += sign * int(rng.integers(spacing[0], spacing[1] + 1))
            if abs(p) > limit:
                break
            pos.append(p)
    return sorted(pos)


def _paint_segment(roads, x0, y0, x1, y1):
    """Вісь-вирівняний відрізок вулиці (не перезаписує існуючі дороги)."""
    size = roads.shape[0]
    if y0 == y1:
        a, b = sorted((x0, x1))
        a, b = max(a, 0), min(b, size - 1)
        row = roads[y0, a:b + 1]
        row[row == ROAD_NONE] = ROAD_STREET
    else:
        a, b = sorted((y0, y1))
        a, b = max(a, 0), min(b, size - 1)
        col = roads[a:b + 1, x0]
        col[col == ROAD_NONE] = ROAD_STREET


def _edge_along(b, off, sign, horizontal, margin):
    """Остання координата вздовж лінії зі зсувом off (від центру), що ще всередині зони."""
    last = 0
    for t in range(0, b.reach + 1):
        dx, dy = (sign * t, off) if horizontal else (off, sign * t)
        if b.inside(dx, dy, margin):
            last = sign * t
    return last


def _base_streets(rng, b, roads):
    cfg = config.STREETS
    mg = cfg["margin"]
    R = b.reach - mg
    axis_h = None                                   # для села: головна вулиця горизонтальна?

    if b.kind == "town":
        t = cfg["town"]
        xs = _line_offsets(rng, t["spacing"], R)
        ys = _line_offsets(rng, t["spacing"], R)
        keep_extra, keep_stub = t["keep_extra"], t["keep_stub"]
    else:
        v = cfg["village"]
        axis_h = bool(rng.integers(2))
        offs = [0]
        for _ in range(int(rng.integers(v["branches"][0], v["branches"][1] + 1))):
            o = int(rng.integers(4, max(5, R - 2))) * int(rng.choice([-1, 1]))
            if all(abs(o - q) >= 6 for q in offs):  # бічні вулиці не впритул
                offs.append(o)
        offs = sorted(offs)
        xs, ys = (offs, [0]) if axis_h else ([0], offs)
        keep_extra, keep_stub = 1.0, v["keep_stub"]

    # Перехрестя всередині зони
    nodes = {(i, j) for i, dx in enumerate(xs) for j, dy in enumerate(ys)
             if b.inside(dx, dy, mg)}
    # лишаємо лише частину, зв'язану з центром (форма може розпадатися на острівці)
    if nodes:
        c0 = min(nodes, key=lambda n: xs[n[0]] ** 2 + ys[n[1]] ** 2)
        comp, stack = {c0}, [c0]
        while stack:
            i, j = stack.pop()
            for nb in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if nb in nodes and nb not in comp:
                    comp.add(nb)
                    stack.append(nb)
        nodes = comp

    # Ребра між сусідніми перехрестями: випадкове остовне дерево (зв'язність) + частина зайвих
    edges = []
    for (i, j) in nodes:
        if (i + 1, j) in nodes:
            edges.append(((i, j), (i + 1, j)))
        if (i, j + 1) in nodes:
            edges.append(((i, j), (i, j + 1)))
    order = rng.permutation(len(edges))
    parent = {n: n for n in nodes}

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    keep = []
    for k in order:
        a, c = edges[k]
        ra, rc = find(a), find(c)
        if ra != rc:
            parent[ra] = rc
            keep.append(edges[k])                   # ребро дерева: лишається завжди
        elif rng.random() < keep_extra:
            keep.append(edges[k])
    for (i1, j1), (i2, j2) in keep:
        _paint_segment(roads, b.x + xs[i1], b.y + ys[j1], b.x + xs[i2], b.y + ys[j2])

    # Тупики від крайніх перехресть до краю зони
    def stub(x0, y0, x1, y1, always):
        if always or rng.random() < keep_stub:
            _paint_segment(roads, b.x + x0, b.y + y0, b.x + x1, b.y + y1)

    for j, dy in enumerate(ys):
        row = sorted(i for (i, jj) in nodes if jj == j)
        if row:
            always = axis_h is True                  # головна вулиця села доходить до країв
            stub(xs[row[0]], dy, _edge_along(b, dy, -1, True, mg), dy, always)
            stub(xs[row[-1]], dy, _edge_along(b, dy, 1, True, mg), dy, always)
    for i, dx in enumerate(xs):
        col = sorted(j for (ii, j) in nodes if ii == i)
        if col:
            always = axis_h is False
            stub(dx, ys[col[0]], dx, _edge_along(b, dx, -1, False, mg), always)
            stub(dx, ys[col[-1]], dx, _edge_along(b, dx, 1, False, mg), always)


def generate_streets(rng, bases, roads):
    roads = roads.copy()
    for b in bases:
        _base_streets(rng, b, roads)
    return roads


# --- Шар 4: будівлі -------------------------------------------------------
def distance_transform(mask):
    """Наближена відстань (у клітинках) до найближчої True-клітинки.

    Chamfer у два проходи; кожен рядок обробляється векторно, тож швидко без scipy.
    """
    ny, nx = mask.shape
    xs = np.arange(nx)
    dd = 2 ** 0.5
    d = np.where(mask, 0.0, 1e9)

    def horizontal(row):
        row = np.minimum.accumulate(row - xs) + xs                 # зліва направо
        rev = row[::-1]
        return (np.minimum.accumulate(rev - xs) + xs)[::-1]        # справа наліво

    def from_neighbour(row, nb):
        cand = nb + 1.0
        cand[1:] = np.minimum(cand[1:], nb[:-1] + dd)
        cand[:-1] = np.minimum(cand[:-1], nb[1:] + dd)
        return np.minimum(row, cand)

    for y in range(ny):
        if y > 0:
            d[y] = from_neighbour(d[y], d[y - 1])
        d[y] = horizontal(d[y])
    for y in range(ny - 1, -1, -1):
        if y < ny - 1:
            d[y] = from_neighbour(d[y], d[y + 1])
        d[y] = horizontal(d[y])
    return d


def base_distance(bases, size):
    """Відстань (клітинок) до краю найближчої зони бази; 0 всередині зони."""
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.full((size, size), 1e9)
    for b in bases:
        dx, dy = xx - b.x, yy - b.y
        d = np.minimum(d, np.maximum(np.hypot(dx, dy) - b.edge(dx, dy), 0.0))
    return d


def _curve(curve, dist):
    xs, ys = zip(*curve)
    return np.interp(dist, xs, ys)


def _pick_door(rng, road_pts, dist_road_here, cy, cx, bx, by):
    """Двері дивляться на найближчу дорогу (якщо вона поруч), інакше випадково."""
    cm = config.CELL_M
    if len(road_pts) and dist_road_here <= 15:
        k = ((road_pts[:, 0] - cy) ** 2 + (road_pts[:, 1] - cx) ** 2).argmin()
        dx = (road_pts[k, 1] + 0.5) * cm - bx
        dy = (road_pts[k, 0] + 0.5) * cm - by
        if abs(dx) > abs(dy):
            return "E" if dx > 0 else "W"
        return "S" if dy > 0 else "N"
    return "NESW"[int(rng.integers(4))]


def place_buildings(rng, biome, bases, roads):
    bcfg = config.BUILD
    cm = config.CELL_M
    size = biome.shape[0]
    msize = size * cm                                        # розмір мапи в метрах
    road_gap = bcfg["road_gap_m"]
    names = [b["name"] for b in config.BIOMES]

    dist_base = base_distance(bases, size)
    towns = [b for b in bases if b.kind == "town"]
    dist_town = base_distance(towns, size) if towns else np.full((size, size), 1e9)
    town_boost_map = _curve(bcfg["town_falloff"], dist_town)
    has_roads = bool((roads > 0).any())
    dist_road = distance_transform(roads > 0) if has_roads else np.full((size, size), 1e9)
    road_pts = np.argwhere(roads > 0)

    # Зайнятість у метрах: дороги окремо від будівель (різні відступи)
    occ_road = ((roads > 0) | water_mask(biome)).repeat(cm, 0).repeat(cm, 1)   # вода теж не під забудову
    occ_bld = np.zeros_like(occ_road)

    buildings, stats = [], {}
    # Від рідкісних до частих: рідкісні займають найкращі місця першими
    for kind, c in sorted(config.BUILDINGS.items(), key=lambda kv: kv[1]["count"]):
        bw = np.array([c["biome_weight"].get(n, 0.0) for n in names])
        w = bw[biome] * _curve(c["base_curve"], dist_base) * _curve(c["road_curve"], dist_road)
        w = w * (1.0 + c.get("town_boost", 0.0) * town_boost_map)
        cdf = np.cumsum(w.ravel())
        placed, target = 0, c["count"]
        if cdf[-1] > 0:
            (w0, w1), (h0, h1) = c["size"]
            tries = 0
            while placed < target and tries < target * bcfg["attempts"]:
                tries += 1
                idx = min(int(np.searchsorted(cdf, rng.random() * cdf[-1], side="right")),
                          len(cdf) - 1)
                cy, cx = divmod(idx, size)
                px = int((cx + rng.random()) * cm)
                py = int((cy + rng.random()) * cm)
                bw_m = int(rng.integers(w0, w1 + 1))
                bh_m = int(rng.integers(h0, h1 + 1))
                x0, y0 = px - bw_m // 2, py - bh_m // 2
                # У містечках будинки майже впритул, поза ними вільніше
                gap = bcfg["town_gap_m"] if dist_town[cy, cx] == 0 else bcfg["gap_m"]
                m = max(gap, road_gap)
                if x0 - m < 0 or y0 - m < 0 or x0 + bw_m + m > msize or y0 + bh_m + m > msize:
                    continue
                if occ_bld[y0 - gap:y0 + bh_m + gap, x0 - gap:x0 + bw_m + gap].any():
                    continue
                if occ_road[y0 - road_gap:y0 + bh_m + road_gap,
                            x0 - road_gap:x0 + bw_m + road_gap].any():
                    continue
                occ_bld[y0:y0 + bh_m, x0:x0 + bw_m] = True
                door = _pick_door(rng, road_pts, dist_road[cy, cx], cy, cx,
                                  x0 + bw_m / 2, y0 + bh_m / 2)
                buildings.append(Building(kind, x0, y0, bw_m, bh_m, door))
                placed += 1
        stats[kind] = (placed, target)
    return buildings, stats


# --- Шар 5: ґрунтові дороги до віддалених будівель ------------------------
def _door_cell(b, blocked, cm):
    """Найближча вільна (без будівель) клітинка до дверей будівлі або None."""
    size = blocked.shape[0]
    px, py = {"N": (b.x + b.w // 2, b.y - 1), "S": (b.x + b.w // 2, b.y + b.h + 1),
              "W": (b.x - 1, b.y + b.h // 2), "E": (b.x + b.w + 1, b.y + b.h // 2)}[b.door]
    cy = min(max(py // cm, 0), size - 1)
    cx = min(max(px // cm, 0), size - 1)
    best = None
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            y, x = cy + dy, cx + dx
            if 0 <= y < size and 0 <= x < size and not blocked[y, x]:
                d = dy * dy + dx * dx
                if best is None or d < best[0]:
                    best = (d, y, x)
    return None if best is None else (best[1], best[2])


def generate_dirt_roads(rng, biome, bases, roads, buildings):
    rcfg, dcfg = config.ROADS, config.DIRT
    cm = config.CELL_M
    size = biome.shape[0]
    roads = roads.copy()
    names = [b["name"] for b in config.BIOMES]
    disc = rcfg["road_discount"]

    # Карта вартості: біом x шум, існуючі дороги дешеві, будівлі майже непрохідні
    bc = np.array([rcfg["biome_cost"].get(nm, 3.0) for nm in names])
    strength = rcfg["noise_strength"]
    base = np.where(roads > 0, bc[biome] * disc, bc[biome]).astype(float)
    blocked = np.zeros((size, size), dtype=bool)
    for b in buildings:
        blocked[b.y // cm:(b.y + b.h - 1) // cm + 1, b.x // cm:(b.x + b.w - 1) // cm + 1] = True
    blocked |= water_mask(biome)            # ґрунтівки води не перетинають (мости лише для головних доріг)
    hmin = float(base[~blocked].min()) * (1.0 - strength) * disc
    base[blocked] = dcfg["blocked_cost"]
    hw = rcfg["astar_weight"]

    # Кандидати: будівлі поза зонами баз, далеко від доріг. Спершу найближчі,
    # щоб далекі могли приєднатися до вже прокладених ґрунтівок.
    dist_base = base_distance(bases, size)
    dist_road = distance_transform(roads > 0)
    cands = []
    for b in buildings:
        cy, cx = (b.y + b.h // 2) // cm, (b.x + b.w // 2) // cm
        if dist_base[cy, cx] > 0 and dist_road[cy, cx] >= dcfg["min_road_dist"]:
            cands.append((dist_road[cy, cx], b))
    cands.sort(key=lambda t: t[0])

    pts = np.argwhere(roads > 0)
    for _, b in cands:
        start = _door_cell(b, blocked, cm)
        if start is None or len(pts) == 0:
            continue
        d = np.hypot(pts[:, 0] - start[0], pts[:, 1] - start[1])
        k = int(d.argmin())
        if d[k] <= 2:                                  # вже приєдналась до існуючої дороги
            continue
        noise = value_noise(rng, size, rcfg["noise_scale"], 3, 0.5)
        cost = base * (1.0 + strength * (noise - 0.5) * 2.0)
        path = astar(cost, start, (int(pts[k, 0]), int(pts[k, 1])), hmin, hw)
        new = [(y, x) for y, x in path if roads[y, x] == ROAD_NONE]
        for y, x in new:
            roads[y, x] = ROAD_DIRT
            base[y, x] *= disc
        if new:
            pts = np.vstack([pts, np.array(new)])
    return roads


# --- Шар 6: дерева й каміння ---------------------------------------------
def _blur0(a, r):
    k = 2 * r + 1
    p = np.pad(a, ((r, r), (0, 0)), mode="edge")
    c = np.vstack([np.zeros((1, a.shape[1])), np.cumsum(p, axis=0, dtype=np.float64)])
    return (c[k:] - c[:-k]) / k


def box_blur(a, r, passes=2):
    """Швидке розмиття (рухоме середнє, кілька проходів ~ гаусс)."""
    if r <= 0:
        return a
    for _ in range(passes):
        a = _blur0(a, r)
        a = _blur0(a.T, r).T
    return a


def _smooth_clump(n, lo, hi, floor):
    t = np.clip((n - lo) / (hi - lo), 0.0, 1.0)
    return floor + (1.0 - floor) * (t * t * (3 - 2 * t))


def place_nature(rng, biome, bases, roads, buildings):
    ncfg = config.NATURE
    cm = config.CELL_M
    size = biome.shape[0]
    tc = ncfg["tree_cell_m"]
    k = cm // tc                                      # дрібних клітинок на грубу
    F = size * k
    names = [b["name"] for b in config.BIOMES]
    water = water_mask(biome)

    # Зони, де дерев/каміння не буде: біля доріг і будівель
    clear = distance_transform((roads > 0).repeat(k, 0).repeat(k, 1)) * tc <= ncfg["road_clear_m"]
    m = ncfg["building_clear_m"]
    for b in buildings:
        clear[max((b.y - m) // tc, 0):min((b.y + b.h + m) // tc + 1, F),
              max((b.x - m) // tc, 0):min((b.x + b.w + m) // tc + 1, F)] = True

    # --- Дерева: густина = біом x зона бази, розмита (м'які межі), x гаї/галявини
    yy, xx = np.mgrid[0:size, 0:size]
    zone = np.ones((size, size))
    for b in bases:
        zone[b.inside(xx - b.x, yy - b.y)] = ncfg["base_factor"][b.kind]
    tb = np.array([ncfg["tree_biome"].get(n, 0.0) for n in names])
    dens = (tb[biome] * zone).repeat(k, 0).repeat(k, 1)
    dens = box_blur(dens, int(ncfg["blur_m"] / tc))
    dens[water.repeat(k, 0).repeat(k, 1)] = 0.0
    clump = value_noise(rng, F, ncfg["clump_scale"], 4, 0.55)
    dens *= _smooth_clump(clump, *ncfg["clump_range"], ncfg["clump_floor"])
    dens[clear] = 0.0

    ys, xs = np.nonzero(rng.random((F, F)) < ncfg["tree_max_p"] * dens)
    n = len(xs)
    msz = size * cm - 0.5                                       # макс. координата в метрах
    tx = np.minimum(np.round((xs + rng.random(n)) * tc * 2) / 2, msz)      # крок 0.5 м
    ty = np.minimum(np.round((ys + rng.random(n)) * tc * 2) / 2, msz)
    r0, r1 = ncfg["tree_radius"]
    trees = np.stack([tx, ty, r0 + (r1 - r0) * rng.random(n)], axis=1)
    trees = trees[~water[(trees[:, 1] / cm).astype(int), (trees[:, 0] / cm).astype(int)]]  # не у воді
    trees = trees.astype(np.float32)

    # --- Каміння: біом x відстань до бази x скупчення; Пуассон на клітинку
    dist_base = base_distance(bases, size)
    rb = np.array([ncfg["rock_biome"].get(nm, 0.0) for nm in names])
    w = rb[biome] * _curve(ncfg["rock_base_curve"], dist_base)
    rn = value_noise(rng, size, ncfg["rock_clump_scale"], 3, 0.55)
    w *= _smooth_clump(rn, *ncfg["rock_clump_range"], ncfg["rock_clump_floor"])
    counts = rng.poisson(ncfg["rock_rate"] * w)
    cy, cx = np.nonzero(counts)
    reps = counts[cy, cx]
    cy, cx = np.repeat(cy, reps), np.repeat(cx, reps)
    n = len(cx)
    rx = np.minimum(np.round((cx + rng.random(n)) * cm * 2) / 2, msz)
    ry = np.minimum(np.round((cy + rng.random(n)) * cm * 2) / 2, msz)
    ok = ~clear[np.clip((ry / tc).astype(int), 0, F - 1), np.clip((rx / tc).astype(int), 0, F - 1)]
    r0, r1 = ncfg["rock_radius"]
    rr = r0 + (r1 - r0) * rng.random(n) ** 3                    # більшість дрібні
    rocks = np.stack([rx, ry, rr], axis=1)[ok].astype(np.float32)
    return trees, rocks


# --- Точка входу ----------------------------------------------------------
def generate_world(seed=None, progress=None):
    """progress(частка 0..1, текст) викликається між етапами (для шкали завантаження)."""
    def step(frac, text):
        if progress:
            progress(frac, text)

    seed = config.SEED if seed is None else int(seed)
    rngs = _rngs(seed)
    size = config.MAP_CELLS

    step(0.02, "Біоми й озера...")
    biome = generate_biomes(rngs["biomes"], size)
    step(0.12, "Бази...")
    bases = place_bases(rngs["bases"], biome)
    step(0.18, "Дороги між базами...")
    roads = generate_roads(rngs["roads"], biome, bases)
    step(0.45, "Вулиці...")
    roads = generate_streets(rngs["streets"], bases, roads)      # до будівель: вони йдуть вздовж вулиць
    step(0.50, "Будівлі...")
    buildings, stats = place_buildings(rngs["buildings"], biome, bases, roads)
    step(0.70, "Ґрунтові дороги...")
    roads = generate_dirt_roads(rngs["dirt"], biome, bases, roads, buildings)
    step(0.88, "Дерева й каміння...")
    trees, rocks = place_nature(rngs["nature"], biome, bases, roads, buildings)
    step(1.0, "Готово")
    return World(seed=seed, size=size, biome=biome, bases=bases, roads=roads,
                 buildings=buildings, building_stats=stats, trees=trees, rocks=rocks)
