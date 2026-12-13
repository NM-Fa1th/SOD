"""Процедурні спрайти персонажів (без Kivy, лише numpy): 8 напрямків, ходьба, спокій, удар.

Вигляд «зверху під кутом» (псевдо-ізометрія): тіло збирається з частин (ноги, руки, торс, голова),
які проєктуються за напрямком погляду, тому будь-який поворот виглядає узгоджено.
Кожен персонаж = «look» (випадкові колір шкіри, волосся, одягу + тип статури, зачіска, аксесуар).

Атлас: рядки = 8 напрямків (E, SE, S, SW, W, NW, N, NE), колонки = кадри:
0-1 спокій, 2-5 ходьба, 6-8 удар. Один кадр = 16x24 пікселів.
"""
import numpy as np

W, H = 16, 24
FRAMES = 9
IDLE0, WALK0, ATK0 = 0, 2, 6
VIEWS = 8                      # k = round(кут/45°) % 8 за напрямком у світі (y вниз): E, SE, S, SW, W, NW, N, NE
STRIDE_M = 1.5                 # метрів за повний цикл ходьби (2 кроки)
ATTACK_S = 0.3                 # тривалість анімації удару, с
SPRITE_W_M, SPRITE_H_M = 1.17, 1.75

# (кут повороту відносно «обличчям до глядача», дзеркалити?) для k = 0..7
_VIEW_PHI = [(90, False), (45, False), (0, False), (45, True), (90, True), (135, True), (180, False), (135, False)]

SKINS = [(255, 224, 196), (240, 200, 165), (224, 172, 130), (198, 134, 95), (160, 105, 70), (120, 78, 52), (90, 58, 40)]
HAIRS = [(30, 24, 20), (60, 40, 25), (100, 65, 35), (150, 105, 50), (205, 170, 90), (170, 60, 35), (150, 150, 150), (35, 35, 55)]
PANTS = [(55, 70, 110), (40, 45, 60), (90, 80, 60), (70, 70, 72), (60, 85, 60), (110, 90, 70), (30, 30, 34)]
SHOES = [(40, 30, 25), (30, 30, 32), (110, 110, 115), (70, 45, 30)]
BODIES = {                     # ширина торса, довжина ніг, ширина ноги, ширина руки
    "normal": (8, 7, 3, 2),
    "broad": (10, 7, 3, 3),
    "slim": (6, 8, 2, 2),
    "short": (7, 5, 3, 2),
}


def _hsv(h, s, v):
    h = h % 1.0
    i = int(h * 6)
    f = h * 6 - i
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    r, g, b = [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i % 6]
    return int(r * 255), int(g * 255), int(b * 255)


def random_look(rng, zombie=False):
    """Випадковий вигляд персонажа."""
    shirt = _hsv(rng.random(), rng.uniform(0.25, 0.75), rng.uniform(0.45, 0.9))
    look = {
        "skin": tuple(int(c) for c in np.clip(np.array(SKINS[rng.integers(len(SKINS))]) + rng.integers(-8, 9, 3), 0, 255)),
        "hair": HAIRS[rng.integers(len(HAIRS))],
        "hair_style": ["short", "long", "bald", "cap", "short"][rng.integers(5)],
        "shirt": shirt,
        "long_sleeves": bool(rng.random() < 0.5),
        "pants": PANTS[rng.integers(len(PANTS))],
        "shoes": SHOES[rng.integers(len(SHOES))],
        "body": ["normal", "normal", "broad", "slim", "short"][rng.integers(5)],
        "backpack": None if rng.random() < 0.6 else _hsv(rng.random(), 0.5, 0.5),
        "cap": _hsv(rng.random(), rng.uniform(0.3, 0.8), rng.uniform(0.4, 0.8)),
        "belt": bool(rng.random() < 0.5),
        "zombie": zombie,
        "wounds": [],
    }
    if zombie:                                  # зеленувато-сіра шкіра, подерте вбрання, рани, руки вперед
        k = rng.uniform(0.8, 1.0)
        look["skin"] = tuple(int(c) for c in (np.array(look["skin"]) * k * np.array([0.8, 1.0, 0.72])).clip(0, 255))
        look["shirt"] = tuple(int(c * 0.7) for c in shirt)
        look["backpack"] = None
        look["wounds"] = [(int(rng.integers(0, 8)), int(rng.integers(0, 7)), bool(rng.random() < 0.5))
                          for _ in range(int(rng.integers(1, 4)))]
    return look


def _shade(c, k):
    return tuple(int(min(255, max(0, v * k))) for v in c)


def _rect(img, x0, y0, x1, y1, col, shade_bottom=True):
    """Заповнює [x0,x1) x [y0,y1); нижній рядок трохи темніший (об'єм)."""
    x0, x1, y0, y1 = int(round(x0)), int(round(x1)), int(round(y0)), int(round(y1))
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, W), min(y1, H)
    if x1 <= x0 or y1 <= y0:
        return
    img[y0:y1, x0:x1, :3] = col
    img[y0:y1, x0:x1, 3] = 255
    if shade_bottom and y1 - y0 >= 3:
        img[y1 - 1, x0:x1, :3] = _shade(col, 0.78)


def _line(img, x0, y0, x1, y1, col):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for i in range(n + 1):
        t = i / max(n, 1)
        x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
        if 0 <= x < W and 0 <= y < H:
            img[y, x, :3] = col
            img[y, x, 3] = 255


def paint(look, phi_deg, anim, t):
    """Один кадр (H, W, 4) uint8. phi_deg: 0 = обличчям до глядача, 90 = убік (вправо), 180 = спиною.
    anim: 'idle' (t = 0 або 0.5), 'walk' (t = фаза 0..1), 'atk' (t = 0, 0.5, 1)."""
    phi = np.radians(phi_deg)
    s, c = np.sin(phi), np.cos(phi)
    img = np.zeros((H, W, 4), np.uint8)
    tw, leg_len, leg_w, arm_w = BODIES[look["body"]]
    zomb = look["zombie"]
    cx = 7.5

    bob = 0
    head_dy = 0
    leg_f = arm_f = 0.0
    arm_f_r = None
    lean = 0.0
    if anim == "walk":
        sw = np.sin(2 * np.pi * t)
        leg_f, arm_f = 2.6 * sw, -2.2 * sw
        bob = -1 if abs(sw) < 0.45 else 0
    elif anim == "idle":
        head_dy = 1 if t >= 0.5 else 0
    elif anim == "atk":
        k = int(round(t * 2))                          # 0 замах, 1 удар, 2 повернення
        arm_f_r = [-2.5, 5.0, 2.0][k]
        lean = [-0.5, 1.2, 0.4][k]
    if zomb:                                            # руки вперед і трохи хитаються
        arm_f = 3.2 + (0.8 * np.sin(2 * np.pi * t) if anim == "walk" else 0.0)
        if arm_f_r is None:
            arm_f_r = arm_f

    def proj(u, f):
        f = f + lean
        return cx + u * c + f * s, (f * c - u * s) * 0.6

    foot_y = 22
    hip_y = foot_y - leg_len
    torso_h = 7
    torso_y0 = hip_y - torso_h + bob + 1
    skin, shirt, pants, shoes = look["skin"], look["shirt"], look["pants"], look["shoes"]
    sleeve = shirt if look["long_sleeves"] or zomb else skin

    # --- ноги (малюємо першими, від дальньої до ближньої)
    legs = []
    for sgn in (-1, 1):
        f = leg_f * sgn
        x, dy = proj(sgn * (leg_w / 2 + 0.2), f)
        lift = 1 if abs(f) < 1.0 and anim == "walk" else 0
        legs.append((dy, x, lift))
    for dy, x, lift in sorted(legs):
        y1 = foot_y + dy - lift * 0
        _rect(img, x - leg_w / 2, hip_y + dy * 0.5, x + leg_w / 2, y1, pants)
        _rect(img, x - leg_w / 2 - (0.4 if abs(s) > 0.7 else 0), y1 - 2, x + leg_w / 2 + (1.2 * (1 if s > 0 else 0) if abs(s) > 0.5 else 0),
              y1, shoes, shade_bottom=False)

    # --- частини, що сортуються за глибиною: торс (0), руки, рюкзак
    parts = []
    arm_y0 = torso_y0 + 1
    for sgn in (-1, 1):
        f = (arm_f_r if (sgn == 1 and arm_f_r is not None) else arm_f * sgn if not zomb else arm_f)
        x, dy = proj(sgn * (tw / 2 + arm_w / 2 - 0.3), f)
        parts.append((dy, "arm", x, sgn, f))
    parts.append((0.0, "torso", None, 0, 0))
    if look["backpack"] is not None:
        x, dy = proj(0, -3.0)
        parts.append((dy - 0.05, "pack", x, 0, 0))
    wt = max(tw * abs(c) + 5 * abs(s), 4)
    hand = None
    for dy, kind, x, sgn, f in sorted(parts, key=lambda p: p[0]):
        if kind == "torso":
            _rect(img, cx - wt / 2, torso_y0, cx + wt / 2, hip_y + 1, shirt)
            if look["belt"]:
                _rect(img, cx - wt / 2, hip_y - 1, cx + wt / 2, hip_y, _shade(pants, 0.7), shade_bottom=False)
            if c > 0.2:                                           # рани й пошкодження спереду
                for wx, wy, blood in look["wounds"]:
                    px, py = int(cx - wt / 2) + wx % max(int(wt), 1), torso_y0 + 1 + wy % torso_h
                    if 0 <= px < W and 0 <= py < H and img[py, px, 3]:
                        img[py, px, :3] = (110, 20, 20) if blood else _shade(shirt, 0.55)
        elif kind == "arm":
            y0 = arm_y0 + dy
            y1 = y0 + 6
            _rect(img, x - arm_w / 2, y0, x + arm_w / 2, y0 + 3, sleeve)
            _rect(img, x - arm_w / 2, y0 + 3, x + arm_w / 2, y1, sleeve if look["long_sleeves"] and not zomb else skin)
            _rect(img, x - arm_w / 2, y1 - 1, x + arm_w / 2, y1, skin, shade_bottom=False)
            if sgn == 1:
                hand = (x, y1 - 1)
        else:
            _rect(img, x - 3, torso_y0 + 1, x + 3, torso_y0 + 7, look["backpack"])

    # зброя: бита у правій руці під час удару
    if anim == "atk" and hand is not None and not zomb:
        k = int(round(t * 2))
        L = [3, 7, 4][k]
        ex, ey = hand[0] + s * L, hand[1] + c * L * 0.6 - (2 if k == 1 else 0)
        _line(img, hand[0], hand[1], ex, ey, (125, 85, 45))
        if 0 <= int(round(ex)) < W and 0 <= int(round(ey)) < H:
            img[int(round(ey)), int(round(ex)), :3] = (170, 130, 80)

    # --- голова
    hw = 6 * abs(c) + 5 * abs(s)
    hw = max(round(hw), 5)
    hy0 = torso_y0 - 6 + head_dy + (1 if bob else 0)
    hcx = cx + s * 0.6
    hx0 = int(round(hcx - hw / 2))
    hair, style = look["hair"], look["hair_style"]
    face = c > 0.2
    _rect(img, hx0, hy0, hx0 + hw, hy0 + 6, skin)
    if style == "long" and c < 0.5:                          # довге волосся ззаду
        bx = hcx - s * 1.5
        _rect(img, bx - (hw - 1) / 2, hy0 + 2, bx + (hw - 1) / 2, hy0 + 10, hair)
        _rect(img, hx0, hy0, hx0 + hw, hy0 + 6, skin)
    if style != "bald":
        col = look["cap"] if style == "cap" else hair
        for yy in range(6):
            for xx in range(hw):
                rear = s * (xx - (hw - 1) / 2) < -0.4 and abs(s) > 0.3
                if yy < 2 or c < -0.2 or rear:
                    px, py = hx0 + xx, hy0 + yy
                    if 0 <= px < W and 0 <= py < H:
                        img[py, px, :3] = col
                        img[py, px, 3] = 255
        if style == "cap":                                    # козирок вперед
            if face:
                _rect(img, hx0 - 1 + s * 1, hy0 + 2, hx0 + hw + 1 + s * 1, hy0 + 3, _shade(col, 0.7), shade_bottom=False)
            elif abs(s) > 0.5:
                _rect(img, hx0 + hw, hy0 + 2, hx0 + hw + 2, hy0 + 3, _shade(col, 0.7), shade_bottom=False)
    if face:                                                   # очі
        for u in (-1.5, 1.5):
            if 2.5 * c - u * s > -0.5:
                ex = int(round(hcx + u * c + 2.5 * s - 0.5))
                ey = hy0 + 3
                if 0 <= ex < W and 0 <= ey < H:
                    img[ey, ex, :3] = (150, 20, 20) if zomb else (25, 25, 30)
                    img[ey, ex, 3] = 255

    # --- контур 1 px
    a = img[..., 3] > 0
    pad = np.pad(a, 1)
    nb = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
    edge = nb & ~a
    img[edge, :3] = (22, 20, 26)
    img[edge, 3] = 255
    return img


def build_atlas(look):
    """Атлас персонажа: масив (VIEWS*H, FRAMES*W, 4) uint8 (рядки = напрямки, колонки = кадри)."""
    base = {}
    out = np.zeros((VIEWS * H, FRAMES * W, 4), np.uint8)
    for k, (phi, mirror) in enumerate(_VIEW_PHI):
        for f in range(FRAMES):
            if f < WALK0:
                key = (phi, "idle", f * 0.5)
            elif f < ATK0:
                key = (phi, "walk", (f - WALK0) / 4)
            else:
                key = (phi, "atk", (f - ATK0) / 2)
            if key not in base:
                base[key] = paint(look, *key)
            fr = base[key][:, ::-1] if mirror else base[key]
            out[k * H:(k + 1) * H, f * W:(f + 1) * W] = fr
    return out


def view_index(heading):
    """Номер напрямку 0..7 за кутом погляду (радіани, світ: y вниз)."""
    return int(round(np.degrees(heading) / 45.0)) % 8


def frame_index(moving, phase, atk_left=0.0, idle_t=0.0):
    """Колонка кадру: удар (atk_left>0, залишок часу), ходьба (phase = пройдено/STRIDE_M), спокій."""
    if atk_left > 0:
        return ATK0 + min(2, int((1.0 - atk_left / ATTACK_S) * 3))
    if moving:
        return WALK0 + int((phase % 1.0) * 4) % 4
    return IDLE0 + int(idle_t / 0.6) % 2
