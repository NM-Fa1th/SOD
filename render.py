"""Перетворення світу на картинку (numpy RGB). Не залежить від Kivy."""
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

BASE_COLOR = np.array([210, 60, 50], dtype=float)     # село
TOWN_COLOR = np.array([150, 60, 200], dtype=float)    # містечко
ROCK_COLOR = np.array([128, 128, 134], dtype=float)
ROAD_COLORS = {1: (205, 205, 200), 2: (166, 132, 86), 3: (232, 232, 226),
               4: (128, 94, 56)}   # головна, бічна, вулиця, ґрунтівка до будівлі


def _dilate(mask):
    """Потовщення маски на 1 піксель (3x3)."""
    out = mask.copy()
    out[1:, :] |= mask[:-1, :]
    out[:-1, :] |= mask[1:, :]
    out[:, 1:] |= mask[:, :-1]
    out[:, :-1] |= mask[:, 1:]
    return out


def render_rgb(world, scale=2):
    """Повертає (size*scale, size*scale, 3) uint8: рядок 0 = верх мапи.

    scale=2: кожна клітинка 2x2 пікселі, щоб дороги було видно на малому екрані.
    """
    palette = np.array([b["color"] for b in config.BIOMES], dtype=np.uint8)
    img = palette[world.biome].repeat(scale, 0).repeat(scale, 1).astype(float)
    n = world.size * scale
    yy, xx = np.mgrid[0:n, 0:n]
    ppm = scale / config.CELL_M                      # пікселів на метр

    # Дерева: затемнений піксель (густота лісу, галявини й гаї стають видимими)
    if world.trees is not None and len(world.trees):
        t = world.trees
        ty = np.clip((t[:, 1] * ppm).astype(int), 0, n - 1)
        tx = np.clip((t[:, 0] * ppm).astype(int), 0, n - 1)
        r0, r1 = config.NATURE["tree_radius"]
        shade = 0.50 + 0.22 * (t[:, 2] - r0) / (r1 - r0)       # більші дерева світліші
        img[ty, tx] = img[ty, tx] * shade[:, None]
    if world.rocks is not None and len(world.rocks):
        rk = world.rocks
        ry = np.clip((rk[:, 1] * ppm).astype(int), 0, n - 1)
        rx = np.clip((rk[:, 0] * ppm).astype(int), 0, n - 1)
        img[ry, rx] = ROCK_COLOR

    # Бази (зона напівпрозора, щоб під нею було видно біом і дороги)
    for b in world.bases:
        color = TOWN_COLOR if b.kind == "town" else BASE_COLOR
        cx, cy = (b.x + 0.5) * scale, (b.y + 0.5) * scale
        dx, dy = xx - cx, yy - cy
        d, r = np.hypot(dx, dy), b.edge(dx, dy) * scale
        zone = d <= r
        img[zone] = img[zone] * 0.75 + color * 0.25
        img[zone & (d > r - 1.5)] = color

    # Дороги: бічні тонкі, головні товщі
    if world.roads is not None:
        up = world.roads.repeat(scale, 0).repeat(scale, 1)
        side = up == 2
        main = _dilate(up == 1)
        img[side] = ROAD_COLORS[2]
        img[up == 4] = ROAD_COLORS[4]
        img[up == 3] = ROAD_COLORS[3]
        img[main] = ROAD_COLORS[1]

    # Будівлі (метри -> пікселі; мінімум 2 px, щоб було видно)
    px_per_m = scale / config.CELL_M
    for b in world.buildings:
        x0, y0 = int(b.x * px_per_m), int(b.y * px_per_m)
        x1 = max(x0 + 2, int(round((b.x + b.w) * px_per_m)))
        y1 = max(y0 + 2, int(round((b.y + b.h) * px_per_m)))
        img[y0:y1, x0:x1] = config.BUILDINGS[b.kind]["color"]

    # Центри баз зверху
    for b in world.bases:
        cx, cy = (b.x + 0.5) * scale, (b.y + 0.5) * scale
        img[np.hypot(xx - cx, yy - cy) <= 2.5 * scale] = (255, 255, 255)
    return img.astype(np.uint8)


def describe(world):
    total = world.biome.size
    parts = []
    for i, b in enumerate(config.BIOMES):
        pct = 100.0 * np.count_nonzero(world.biome == i) / total
        parts.append(f"{b['label']} {pct:.0f}%")
    km = world.size * config.CELL_M / 1000
    text = (f"seed {world.seed} | {km:g}x{km:g} км | " + ", ".join(parts)
            + f" | баз: {len(world.bases)} (міст {sum(b.kind == 'town' for b in world.bases)})")
    if world.roads is not None:
        main = np.count_nonzero(world.roads == 1) * config.CELL_M / 1000
        side = np.count_nonzero(world.roads == 2) * config.CELL_M / 1000
        streets = np.count_nonzero(world.roads == 3) * config.CELL_M / 1000
        text += f" | доріг: {main:.1f} км + бічних {side:.1f} км + вулиць {streets:.1f} км"
        dirt = np.count_nonzero(world.roads == 4) * config.CELL_M / 1000
        text += f" + ґрунтівок {dirt:.1f} км"
    if world.trees is not None:
        text += f"\nдерев: {len(world.trees):,}, каміння: {len(world.rocks):,}".replace(",", " ")
    if world.building_stats:
        parts = [f"{config.BUILDINGS[k]['label']} {p}/{t}"
                 for k, (p, t) in world.building_stats.items()]
        text += "\nбудівлі: " + ", ".join(parts)
    return text
