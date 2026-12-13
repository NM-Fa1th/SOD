"""Екран гри (Kivy): вид зверху з камерою за гравцем, джойстик, бій, зум.

Уся логіка (рух, зіткнення, зомбі, бій) в gamelogic.py / zombies.py.
Керування: джойстик знизу зліва + кнопки «Біг» (утримувати) і «Удар» справа;
на ПК: WASD/стрілки, Shift = біг, пробіл = удар.
"""
import numpy as np

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

import config
import interiors
from gamelogic import PLAYER_R

ROAD_COLORS = {1: (0.75, 0.75, 0.73), 2: (0.60, 0.47, 0.30),
               3: (0.84, 0.84, 0.82), 4: (0.47, 0.35, 0.21)}   # головна, бічна, вулиця, ґрунтівка
# Зомбі за станом: блукає / йде на шум / женеться
ZOMBIE_COLORS = {0: (0.42, 0.58, 0.38), 1: (0.80, 0.62, 0.25), 2: (0.80, 0.25, 0.22)}
DOOR_W, DOOR_T = 1.6, 0.6      # розмір позначки дверей, м
ZOOM_MIN, ZOOM_MAX, ZOOM_START = 3.0, 16.0, 7.0    # dp на метр
ZOMBIE_R = 0.45


class Joystick(Widget):
    """Віртуальний джойстик. vx, vy: напрямок на екрані (y вгору), довжина 0..1."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.vx = self.vy = 0.0
        self._touch = None
        self.bind(pos=self._draw, size=self._draw)

    @property
    def radius(self):
        return min(self.width, self.height) / 2

    def _set_from(self, touch):
        r = self.radius
        dx, dy = (touch.x - self.center_x) / r, (touch.y - self.center_y) / r
        length = (dx * dx + dy * dy) ** 0.5
        if length > 1:
            dx, dy, length = dx / length, dy / length, 1.0
        if length < 0.12:                      # мертва зона
            dx = dy = 0.0
        self.vx, self.vy = dx, dy
        self._draw()

    def on_touch_down(self, touch):
        if self._touch is None and self.collide_point(*touch.pos):
            self._touch = touch
            touch.grab(self)
            self._set_from(touch)
            return True
        return False

    def on_touch_move(self, touch):
        if touch is self._touch:
            self._set_from(touch)
            return True
        return False

    def on_touch_up(self, touch):
        if touch is self._touch:
            touch.ungrab(self)
            self._touch = None
            self.vx = self.vy = 0.0
            self._draw()
            return True
        return False

    def _draw(self, *_):
        self.canvas.clear()
        r = self.radius
        with self.canvas:
            Color(1, 1, 1, 0.12)
            Ellipse(pos=(self.center_x - r, self.center_y - r), size=(2 * r, 2 * r))
            Color(1, 1, 1, 0.35)
            Line(circle=(self.center_x, self.center_y, r), width=1.2)
            Color(1, 1, 1, 0.55)
            kr = r * 0.38
            kx, ky = self.center_x + self.vx * r * 0.62, self.center_y + self.vy * r * 0.62
            Ellipse(pos=(kx - kr, ky - kr), size=(2 * kr, 2 * kr))


class GameView(Widget):
    """Малює світ навколо гравця і оновлює гру кожен кадр."""

    def __init__(self, joystick, **kwargs):
        super().__init__(**kwargs)
        self.joystick = joystick
        self.state = None
        self.ground = None
        self.zoom = ZOOM_START
        self.keys = set()
        self.running = False
        self.sprint_btn = False          # кнопка «Біг» утримується
        self.attack_req = False          # кнопка «Удар» натиснута
        self.interact_req = False        # кнопка «Обшукати» натиснута
        self.on_hud = None               # callback(hud_text, повідомлення, можна_обшукати, прогрес_обшуку)

    # --- Життєвий цикл ----------------------------------------------------
    def set_state(self, state):
        """Лише з головного потоку (створює текстуру). state будується заздалегідь у фоні."""
        self.state = state
        world = state.world
        palette = np.array([b["color"] for b in config.BIOMES], dtype=np.uint8)
        rgb = palette[world.biome].astype(float)
        rgb *= 1.0 + np.random.default_rng(world.seed).normal(0, 0.025, rgb.shape[:2])[..., None]
        rgba = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8),
                          np.full(rgb.shape[:2], 255, np.uint8)])
        h, w = rgba.shape[:2]
        tex = Texture.create(size=(w, h), colorfmt="rgba")
        tex.mag_filter = tex.min_filter = "linear"          # м'які переходи між біомами
        tex.blit_buffer(np.ascontiguousarray(rgba[::-1]).tobytes(), colorfmt="rgba", bufferfmt="ubyte")
        self.ground = tex

    def start(self):
        if not self.running:
            self.running = True
            Window.bind(on_key_down=self._key_down, on_key_up=self._key_up)
            Clock.schedule_interval(self._tick, 1 / 60)

    def stop(self):
        if self.running:
            self.running = False
            Window.unbind(on_key_down=self._key_down, on_key_up=self._key_up)
            Clock.unschedule(self._tick)
            self.keys.clear()
            self.sprint_btn = self.attack_req = self.interact_req = False

    def change_zoom(self, factor):
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, self.zoom * factor))

    # --- Клавіатура (ПК) --------------------------------------------------
    def _key_down(self, _w, key, *args):
        self.keys.add(key)
        if key == 32:                                    # пробіл = удар
            self.attack_req = True
        elif key == 101:                                 # E = обшукати
            self.interact_req = True
        return False

    def _key_up(self, _w, key, *args):
        self.keys.discard(key)
        return False

    def _keyboard_vec(self):
        k = self.keys
        x = (275 in k or 100 in k) - (276 in k or 97 in k)
        y = (273 in k or 119 in k) - (274 in k or 115 in k)       # вгору на екрані
        n = (x * x + y * y) ** 0.5
        return (x / n, y / n) if n else (0.0, 0.0)

    # --- Цикл -------------------------------------------------------------
    def _tick(self, dt):
        st = self.state
        if st is None:
            return
        sx, sy = self.joystick.vx, self.joystick.vy
        if not (sx or sy):
            sx, sy = self._keyboard_vec()
        sprint = self.sprint_btn or bool(self.keys & {303, 304})      # Shift
        attack, self.attack_req = self.attack_req, False
        interact, self.interact_req = self.interact_req, False
        st.update(sx, -sy, dt, sprint=sprint, attack=attack, interact=interact)   # екранний "вгору" = зменшення світового y
        self._draw()
        if self.on_hud:
            if st.msg_t > 0:
                msg = "Вас повалили! Відродження на старті"
            elif st.found_t > 0:
                msg = st.found_text
            else:
                msg = ""
            can = st.search is None and st.near_container() is not None
            prog = st.search_t / st.search_dur if st.search else -1.0
            self.on_hud(f"{st.inventory_text()}\nвбито {st.kills} | {Clock.get_fps():.0f} fps", msg, can, prog)

    def _draw_roof(self, b, X, Y, ppm):
        col = config.BUILDINGS[b.kind]["color"]
        Color(col[0] / 255, col[1] / 255, col[2] / 255, 1)
        Rectangle(pos=(X(b.x), Y(b.y + b.h)), size=(b.w * ppm, b.h * ppm))
        Color(0.1, 0.1, 0.12, 1)
        Line(rectangle=(X(b.x), Y(b.y + b.h), b.w * ppm, b.h * ppm), width=1.2)
        mx, my = b.x + b.w / 2, b.y + b.h / 2
        dx0, dy0, dx1, dy1 = {"N": (mx - DOOR_W / 2, b.y - DOOR_T / 2, mx + DOOR_W / 2, b.y + DOOR_T / 2),
                              "S": (mx - DOOR_W / 2, b.y + b.h - DOOR_T / 2, mx + DOOR_W / 2, b.y + b.h + DOOR_T / 2),
                              "W": (b.x - DOOR_T / 2, my - DOOR_W / 2, b.x + DOOR_T / 2, my + DOOR_W / 2),
                              "E": (b.x + b.w - DOOR_T / 2, my - DOOR_W / 2, b.x + b.w + DOOR_T / 2, my + DOOR_W / 2)}[b.door]
        Color(0.35, 0.2, 0.1, 1)
        Rectangle(pos=(X(dx0), Y(dy1)), size=((dx1 - dx0) * ppm, (dy1 - dy0) * ppm))

    def _draw_interior(self, st, i, X, Y, ppm):
        b, it = st.world.buildings[i], st.interiors[i]
        Color(0.2, 0.2, 0.2, 1)
        Rectangle(pos=(X(b.x), Y(b.y + b.h)), size=(b.w * ppm, b.h * ppm))
        for x0, y0, x1, y1, typ in it.rooms:                       # підлога кімнат
            c = interiors.FLOOR_COLORS.get(typ, (180, 180, 180))
            Color(c[0] / 255, c[1] / 255, c[2] / 255, 1)
            Rectangle(pos=(X(x0), Y(y1)), size=((x1 - x0) * ppm, (y1 - y0) * ppm))
        for f in it.furn:
            c = interiors.CATALOG[f.kind][2]
            Color(c[0] / 255, c[1] / 255, c[2] / 255, 1)
            Rectangle(pos=(X(f.x0), Y(f.y1)), size=((f.x1 - f.x0) * ppm, (f.y1 - f.y0) * ppm))
            if f.loot is not None and not f.searched:              # необшукані контейнери — золота рамка
                Color(1.0, 0.8, 0.15, 1)
                Line(rectangle=(X(f.x0), Y(f.y1), (f.x1 - f.x0) * ppm, (f.y1 - f.y0) * ppm), width=1.6)
        Color(0.12, 0.11, 0.12, 1)
        for x0, y0, x1, y1 in it.walls:
            Rectangle(pos=(X(x0), Y(y1)), size=((x1 - x0) * ppm + 0.5, (y1 - y0) * ppm + 0.5))

    def _draw(self):
        st = self.state
        ppm = dp(1) * self.zoom                              # пікселів на метр
        cx, cy = self.center_x, self.center_y
        hw, hh = self.width / 2 / ppm + 1, self.height / 2 / ppm + 1
        px, py = st.px, st.py

        def X(wx):
            return cx + (wx - px) * ppm

        def Y(wy):
            return cy - (wy - py) * ppm

        vis = st.visible(hw, hh)
        cm = st.cm
        self.canvas.clear()
        with self.canvas:
            Color(0.05, 0.05, 0.06, 1)
            Rectangle(pos=self.pos, size=self.size)

            # Ґрунт: уся мапа одним прямокутником (текстура 500x500, лінійна фільтрація)
            Color(1, 1, 1, 1)
            side = st.size_m * ppm
            Rectangle(texture=self.ground, pos=(X(0), Y(st.size_m)), size=(side, side))

            # Дороги (клітинки по 4 м; +1 px, щоб не було щілин)
            ry, rx, rt = vis["roads"]
            for t, col in ROAD_COLORS.items():
                sel = rt == t
                if not sel.any():
                    continue
                Color(*col, 1)
                for iy, ix in zip(ry[sel], rx[sel]):
                    Rectangle(pos=(X(ix * cm), Y((iy + 1) * cm)), size=(cm * ppm + 1, cm * ppm + 1))

            # Каміння
            Color(0.52, 0.52, 0.55, 1)
            for x, y, r in vis["rocks"]:
                d = 2 * r * ppm
                Ellipse(pos=(X(x) - d / 2, Y(y) - d / 2), size=(d, d), segments=8)

            # Інтер'єр будівлі, у якій стоїть гравець (решта будівель — дахи, див. нижче)
            cur = st.cur_building
            if cur >= 0:
                self._draw_interior(st, cur, X, Y, ppm)

            # Зомбі: колір за станом, білий спалах при влучанні, риска = куди дивиться
            zx, zy, zh, zs, zf = vis["zombies"]
            zr = max(ZOMBIE_R * ppm, dp(4))
            for i in range(len(zx)):
                if zf[i] > 0:
                    Color(1, 1, 1, 1)
                else:
                    Color(*ZOMBIE_COLORS[int(zs[i])], 1)
                sx_, sy_ = X(zx[i]), Y(zy[i])
                Ellipse(pos=(sx_ - zr, sy_ - zr), size=(2 * zr, 2 * zr), segments=12)
                Color(0.1, 0.1, 0.1, 1)
                Line(points=[sx_, sy_, sx_ + np.cos(zh[i]) * zr * 1.3, sy_ - np.sin(zh[i]) * zr * 1.3], width=1.2)

            # Гравець (+ риска напрямку, дуга удару)
            pr = max(PLAYER_R * ppm, dp(5))
            Color(1.0, 0.85, 0.2, 1)
            Ellipse(pos=(cx - pr, cy - pr), size=(2 * pr, 2 * pr), segments=16)
            Color(0.1, 0.1, 0.1, 1)
            Line(circle=(cx, cy, pr), width=1.3)
            hx, hy = np.cos(st.heading), -np.sin(st.heading)
            Line(points=[cx, cy, cx + hx * pr * 1.6, cy + hy * pr * 1.6], width=1.5)
            if st.attack_flash > 0:
                Color(1, 1, 1, 0.8)
                reach = config.PLAYER["melee_range"] * ppm
                Line(points=[cx, cy, cx + hx * reach, cy + hy * reach], width=3)

            # Дахи всіх інших будівель (приховують зомбі й лут усередині)
            for i in vis["buildings"]:
                if i != cur:
                    self._draw_roof(st.world.buildings[i], X, Y, ppm)

            # Крони дерев зверху (напівпрозорі, щоб гравця й зомбі було видно під ними)
            Color(0.07, 0.30, 0.12, 0.78)
            for x, y, r in vis["trees"]:
                d = 2 * r * ppm
                Ellipse(pos=(X(x) - d / 2, Y(y) - d / 2), size=(d, d), segments=12)

            # Червоний спалах при ударі по гравцю
            if st.hurt_t > 0:
                Color(1, 0, 0, min(0.35, st.hurt_t * 1.4))
                Rectangle(pos=self.pos, size=self.size)

            # Смуги здоров'я та витривалості
            bw, bh = dp(150), dp(10)
            bx, by = self.x + dp(12), self.top - dp(112)
            P = config.PLAYER
            Color(0, 0, 0, 0.5)
            Rectangle(pos=(bx - 2, by - 2), size=(bw + 4, bh + 4))
            Rectangle(pos=(bx - 2, by - dp(16) - 2), size=(bw + 4, bh + 4))
            Color(0.85, 0.2, 0.2, 1)
            Rectangle(pos=(bx, by), size=(bw * max(st.hp, 0) / P["hp"], bh))
            Color(0.95, 0.8, 0.2, 1) if not st.exhausted else Color(0.6, 0.4, 0.15, 1)
            Rectangle(pos=(bx, by - dp(16)), size=(bw * st.stamina / P["stamina"], bh))


class GameScreen(Screen):
    """Екран гри: світ, джойстик, кнопки, підписи."""

    def __init__(self, on_back, **kwargs):
        super().__init__(**kwargs)
        self._on_back = on_back
        root = FloatLayout()
        self.joystick = Joystick(size_hint=(None, None), size=(dp(150), dp(150)), pos=(dp(24), dp(24)))
        self.view = GameView(self.joystick)

        self.hud = Label(text="", size_hint=(None, None), size=(dp(300), dp(40)),
                         pos_hint={"x": 0.01, "top": 0.93}, font_size="12sp", halign="left")
        self.hud.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.msg = Label(text="", size_hint=(1, None), height=dp(40),
                         pos_hint={"center_x": 0.5, "center_y": 0.7}, font_size="18sp", color=(1, 0.85, 0.4, 1))
        self.view.on_hud = self._set_hud

        back = Button(text="Карта", size_hint=(None, None), size=(dp(84), dp(40)),
                      pos_hint={"x": 0.01, "top": 0.99}, on_release=lambda *_: self._on_back())
        zin = Button(text="+", size_hint=(None, None), size=(dp(44), dp(44)),
                     pos_hint={"right": 0.99, "top": 0.99}, on_release=lambda *_: self.view.change_zoom(1.25))
        zout = Button(text="-", size_hint=(None, None), size=(dp(44), dp(44)),
                      pos_hint={"right": 0.99, "top": 0.99 - 0.075}, on_release=lambda *_: self.view.change_zoom(0.8))

        attack = Button(text="Удар", size_hint=(None, None), size=(dp(84), dp(84)),
                        pos_hint={"right": 0.97, "y": 0.04}, background_color=(0.9, 0.35, 0.3, 1),
                        on_press=lambda *_: setattr(self.view, "attack_req", True))
        self.search_btn = Button(text="Обшукати", size_hint=(None, None), size=(dp(100), dp(56)),
                                 pos_hint={"right": 0.97, "y": 0.30}, background_color=(0.3, 0.7, 0.4, 1),
                                 opacity=0, disabled=True,
                                 on_press=lambda *_: setattr(self.view, "interact_req", True))
        sprint = Button(text="Біг", size_hint=(None, None), size=(dp(72), dp(72)),
                        pos_hint={"right": 0.72, "y": 0.04}, background_color=(0.95, 0.8, 0.3, 1))
        # Утримування рахуємо за станом кнопки: on_release не спрацьовує, якщо палець зсунули з кнопки
        sprint.bind(state=lambda _w, v: setattr(self.view, "sprint_btn", v == "down"))

        for w in (self.view, self.hud, self.msg, back, zin, zout, attack, sprint, self.search_btn, self.joystick):
            root.add_widget(w)                                   # джойстик останнім = першим отримує дотик
        self.add_widget(root)

    def _set_hud(self, text, message, can_search=False, progress=-1.0):
        self.hud.text = text
        self.msg.text = message
        self.search_btn.opacity = 1.0 if can_search else 0.0
        self.search_btn.disabled = not can_search
        self.search_btn.text = "Обшукати" if progress < 0 else f"{int(progress * 100)}%"
        if progress >= 0:
            self.search_btn.opacity = 1.0

    def enter(self, state):
        if self.view.state is not state:
            self.view.set_state(state)
        self.view.start()

    def leave(self):
        self.view.stop()
