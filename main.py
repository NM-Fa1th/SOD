"""Точка входу: заставка -> головне меню (тут генерація зі шкалою) -> гра / меню паузи / мапа.

Мапа в грі без генерації: перетягування, зум (щипок, +/-, колесо миші), позначка гравця.
"""
import random
import threading
import traceback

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

from kivy.app import App  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.animation import Animation  # noqa: E402
from kivy.graphics import Color, Ellipse, Line, Rectangle  # noqa: E402
from kivy.graphics.texture import Texture  # noqa: E402
from kivy.metrics import dp  # noqa: E402
from kivy.uix.boxlayout import BoxLayout  # noqa: E402
from kivy.uix.floatlayout import FloatLayout  # noqa: E402
from kivy.uix.button import Button  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.progressbar import ProgressBar  # noqa: E402
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager  # noqa: E402
from kivy.uix.widget import Widget  # noqa: E402

import config  # noqa: E402
import sprites  # noqa: E402
from game import GameScreen, GameView  # noqa: E402
from gamelogic import GameState  # noqa: E402
from render import render_rgb  # noqa: E402
from worldgen import generate_world  # noqa: E402

MAX_ZOOM = 16.0
TITLE = "ЗАПУСТІННЯ"
SUBTITLE = "виживання в зоні зараження"
BG = (0.06, 0.07, 0.08)


class MapView(Widget):
    """Мапа з перетягуванням, зумом і позначкою гравця.

    zoom=1: вся мапа вміщується квадратом. (cu, cv) = точка мапи в центрі
    екрана, у частках 0..1 (cu вправо, cv вгору).
    marker: функція без аргументів -> (u, v, кут) гравця в частках мапи або None.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.texture = None
        self.zoom = 1.0
        self.cu = self.cv = 0.5
        self.marker = None
        self._touches = {}
        self._pinch = None
        self._pulse = 0.0
        self.bind(pos=self._redraw, size=self._redraw)

    def set_image(self, rgb):
        """Лише з головного потоку: створення текстури потребує GL-контексту."""
        h, w, _ = rgb.shape
        alpha = np.full((h, w, 1), 255, dtype=np.uint8)
        rgba = np.ascontiguousarray(np.dstack([rgb, alpha])[::-1])  # Kivy: y знизу вгору
        tex = Texture.create(size=(w, h), colorfmt="rgba")
        tex.mag_filter = "nearest"
        tex.min_filter = "linear"      # на малому екрані дороги не зникають
        tex.blit_buffer(rgba.tobytes(), colorfmt="rgba", bufferfmt="ubyte")
        self.texture = tex
        self._redraw()

    def center_on_player(self, zoom=None):
        m = self.marker() if self.marker else None
        if m:
            self.cu, self.cv = m[0], m[1]
        if zoom:
            self.zoom = zoom
        self._redraw()

    def tick(self, dt):
        """Пульсація позначки; викликається, поки екран мапи відкритий."""
        self._pulse = (self._pulse + dt) % 1.2
        self._redraw()

    # --- Малювання --------------------------------------------------------
    def _map_px(self):
        return min(self.width, self.height) * self.zoom

    def _redraw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(0.07, 0.07, 0.08, 1)
            Rectangle(pos=self.pos, size=self.size)
            if self.texture is None:
                return
            m = self._map_px()
            left = self.center_x - self.cu * m
            bottom = self.center_y - self.cv * m
            # Видима частина = перетин мапи з віджетом
            x0, x1 = max(left, self.x), min(left + m, self.right)
            y0, y1 = max(bottom, self.y), min(bottom + m, self.top)
            if x1 > x0 and y1 > y0:
                u0, u1 = (x0 - left) / m, (x1 - left) / m
                v0, v1 = (y0 - bottom) / m, (y1 - bottom) / m
                Color(1, 1, 1, 1)
                Rectangle(texture=self.texture, pos=(x0, y0), size=(x1 - x0, y1 - y0),
                          tex_coords=(u0, v0, u1, v0, u1, v1, u0, v1))
            self._draw_marker(left, bottom, m)

    def _draw_marker(self, left, bottom, m):
        mk = self.marker() if self.marker else None
        if not mk:
            return
        u, v, ang = mk
        sx, sy = left + u * m, bottom + v * m
        inside = self.x <= sx <= self.right and self.y <= sy <= self.top
        if not inside:                                   # поза екраном: стрілка-вказівник на краю
            cx, cy = self.center_x, self.center_y
            dx, dy = sx - cx, sy - cy
            k = min((self.width / 2 - dp(24)) / abs(dx) if dx else 1e9, (self.height / 2 - dp(24)) / abs(dy) if dy else 1e9)
            sx, sy = cx + dx * k, cy + dy * k
            Color(1, 0.25, 0.2, 1)
            Ellipse(pos=(sx - dp(7), sy - dp(7)), size=(dp(14), dp(14)))
            return
        r = dp(7)
        pr = r + dp(14) * (self._pulse / 1.2)
        Color(1, 0.25, 0.2, 0.55 * (1 - self._pulse / 1.2))
        Line(circle=(sx, sy, pr), width=dp(2))
        Color(1, 1, 1, 1)
        Ellipse(pos=(sx - r - dp(1.5), sy - r - dp(1.5)), size=(2 * r + dp(3), 2 * r + dp(3)))
        Color(1, 0.2, 0.15, 1)
        Ellipse(pos=(sx - r, sy - r), size=(2 * r, 2 * r))
        Color(1, 1, 1, 1)                               # напрямок погляду
        Line(points=[sx, sy, sx + np.cos(ang) * dp(20), sy + np.sin(ang) * dp(20)], width=dp(2))

    def set_zoom(self, zoom):
        self.zoom = max(1.0, min(MAX_ZOOM, zoom))
        self._redraw()

    # --- Дотики -----------------------------------------------------------
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if touch.is_mouse_scrolling:
            self.set_zoom(self.zoom * (1.2 if touch.button == "scrolldown" else 1 / 1.2))
            return True
        touch.grab(self)
        self._touches[touch.uid] = touch
        self._pinch = None
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is not self or touch.uid not in self._touches:
            return False
        m = self._map_px()
        if len(self._touches) == 1:                       # перетягування
            self.cu = min(1.0, max(0.0, self.cu - touch.dx / m))
            self.cv = min(1.0, max(0.0, self.cv - touch.dy / m))
            self._redraw()
        elif len(self._touches) == 2:                     # щипок
            a, b = list(self._touches.values())
            dist = ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5
            if self._pinch and dist > 0:
                self.set_zoom(self.zoom * dist / self._pinch)
            self._pinch = dist
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            self._touches.pop(touch.uid, None)
            self._pinch = None
            return True
        return False


class SplashScreen(Screen):
    """Заставка: назва, ряд персонажів, що біжать (виживші тікають від зомбі). Дотик = пропустити."""

    def __init__(self, on_done, **kwargs):
        super().__init__(**kwargs)
        self._on_done = on_done
        self._ev = []
        self._t = 0.0
        self._cast = []                                   # (аркуш, зсув x, швидкість)
        root = FloatLayout()
        self.art = Widget()                               # малюємо в окремому віджеті: canvas.before екрана чіпати не можна
        root.add_widget(self.art)
        self.title = Label(text=TITLE, font_size="42sp", bold=True, color=(0.92, 0.35, 0.28, 1),
                           pos_hint={"center_x": 0.5, "center_y": 0.62}, opacity=0)
        self.sub = Label(text=SUBTITLE, font_size="16sp", color=(0.8, 0.8, 0.78, 1),
                         pos_hint={"center_x": 0.5, "center_y": 0.53}, opacity=0)
        self.hint = Label(text="торкніться, щоб продовжити", font_size="12sp", color=(0.6, 0.6, 0.6, 1),
                          pos_hint={"center_x": 0.5, "y": 0.04}, opacity=0)
        for w in (self.title, self.sub, self.hint):
            root.add_widget(w)
        self.add_widget(root)
        self.art.bind(size=lambda *_: self._draw(), pos=lambda *_: self._draw())

    def on_enter(self, *args):
        if not self._cast:                                # аркуші спрайтів створюємо вже в GL-контексті
            rng = np.random.default_rng(2024)
            for i in range(7):
                z = i >= 4                                # 4 живих попереду, 3 зомбі позаду
                self._cast.append((GameView._make_sheet(sprites.random_look(rng, zombie=z)), -i * 1.5 - (1.5 if z else 0), 1.0))
        self._t = 0.0
        Animation(opacity=1, duration=1.2).start(self.title)
        Animation(opacity=1, duration=1.2, t="in_quad").start(self.sub)
        Animation(opacity=0.7, duration=1.0).start(self.hint)
        self._ev = [Clock.schedule_interval(self._tick, 1 / 15), Clock.schedule_once(self._finish, 5.0)]

    def on_leave(self, *args):
        for e in self._ev:
            e.cancel()
        self._ev = []

    def _tick(self, dt):
        self._t += dt
        self._draw()

    def _finish(self, *_):
        self.on_leave()
        self._on_done()

    def on_touch_down(self, touch):
        if self._ev:
            self._finish()
        return True

    def _draw(self):
        a = self.art
        c = a.canvas
        c.clear()
        with c:
            Color(*BG, 1)
            Rectangle(pos=a.pos, size=a.size)
            Color(0.1, 0.12, 0.13, 1)                     # «земля»
            Rectangle(pos=a.pos, size=(a.width, a.height * 0.22))
        if not self._cast:
            return
        ppx = dp(5)
        with c:
            for sheet, off, _ in self._cast:
                x = (self._t * dp(55) + off * dp(40)) % (a.width + dp(160)) - dp(80)
                phase = self._t * 1.3 + off
                frame = sprites.WALK0 + int(phase * 4 % 4)
                reg = GameView._frame(sheet, 0, frame)
                Color(0, 0, 0, 0.3)
                Ellipse(pos=(x - dp(22), a.y + a.height * 0.09 - dp(6)), size=(dp(44), dp(12)))
                Color(1, 1, 1, 1)
                Rectangle(texture=reg, pos=(x - sprites.W / 2 * ppx, a.y + a.height * 0.09),
                          size=(sprites.W * ppx, sprites.H * ppx))


class WorldApp(App):
    def build(self):
        self.seed = config.SEED
        self.busy = False
        self.world = None
        self.game_state = None
        self.map_rgb = None
        self.map_ev = None

        self.sm = ScreenManager(transition=NoTransition())
        self.sm.add_widget(SplashScreen(self.to_menu, name="splash"))
        self.sm.add_widget(self._build_menu())
        self.game = GameScreen(on_menu=self.open_pause, on_map=self.open_map, name="game")
        self.sm.add_widget(self.game)
        self.sm.add_widget(self._build_pause())
        self.sm.add_widget(self._build_map())
        self.sm.current = "splash"
        return self.sm

    # --- Головне меню -----------------------------------------------------
    def _build_menu(self):
        scr = Screen(name="menu")
        root = FloatLayout()
        with root.canvas.before:
            Color(*BG, 1)
            bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda w, v: setattr(bg, "pos", v), size=lambda w, v: setattr(bg, "size", v))
        root.add_widget(Label(text=TITLE, font_size="34sp", bold=True, color=(0.92, 0.35, 0.28, 1),
                              pos_hint={"center_x": 0.5, "top": 0.97}, size_hint=(1, None), height=dp(60)))

        col = BoxLayout(orientation="vertical", spacing=dp(10), size_hint=(None, None),
                        size=(dp(300), dp(340)), pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.new_btn = Button(text="Нова гра", font_size="20sp", background_color=(0.35, 0.7, 0.4, 1))
        self.new_btn.bind(on_release=lambda *_: self.new_game())
        self.continue_btn = Button(text="Продовжити", font_size="20sp", disabled=True)
        self.continue_btn.bind(on_release=lambda *_: self.resume_game())
        self.quit_btn = Button(text="Вихід", font_size="20sp")
        self.quit_btn.bind(on_release=lambda *_: self.stop())

        seed_row = BoxLayout(spacing=dp(6), size_hint_y=None, height=dp(48))
        self.seed_btns = []
        for text, cb in (("<", lambda *_: self.set_seed(self.seed - 1)),
                         ("Випадковий", lambda *_: self.set_seed(random.randint(0, 999999))),
                         (">", lambda *_: self.set_seed(self.seed + 1))):
            b = Button(text=text, size_hint_x=0.2 if len(text) == 1 else 0.6)
            b.bind(on_release=cb)
            self.seed_btns.append(b)
            seed_row.add_widget(b)
        self.seed_label = Label(text="", font_size="14sp", size_hint_y=None, height=dp(24))
        for w in (self.new_btn, self.continue_btn, self.seed_label, seed_row, self.quit_btn):
            col.add_widget(w)
        root.add_widget(col)

        self.progress = ProgressBar(max=100, value=0, size_hint=(0.8, None), height=dp(12),
                                    pos_hint={"center_x": 0.5, "y": 0.12}, opacity=0)
        self.status = Label(text="", font_size="13sp", size_hint=(1, None), height=dp(30),
                            pos_hint={"center_x": 0.5, "y": 0.06}, opacity=0)
        root.add_widget(self.progress)
        root.add_widget(self.status)
        scr.add_widget(root)
        self._refresh_seed()
        return scr

    def to_menu(self):
        self.sm.current = "menu"

    def _refresh_seed(self):
        self.seed_label.text = f"seed мапи: {self.seed}"

    def set_seed(self, seed):
        if not self.busy:
            self.seed = seed
            self._refresh_seed()

    def new_game(self):
        if self.busy:
            return
        self.busy = True
        self._set_menu_enabled(False)
        self.progress.value, self.progress.opacity, self.status.opacity = 0, 1, 1
        self.status.text = "Генерація світу..."
        threading.Thread(target=self._work, args=(self.seed,), daemon=True).start()

    def _set_menu_enabled(self, on):
        self.new_btn.disabled = not on
        self.continue_btn.disabled = (not on) or self.game_state is None
        for b in self.seed_btns:
            b.disabled = not on

    # --- Генерація у фоні -------------------------------------------------
    def _work(self, seed):
        """Фоновий потік: жодних віджетів і текстур, лише обчислення."""
        try:
            world = generate_world(seed, progress=self._on_progress)
            self._on_progress(1.0, "Малюю мапу...")
            rgb = render_rgb(world)
            self._on_progress(1.0, "Будуємо будівлі та зомбі...")
            game_state = GameState(world)        # важкі масиви, інтер'єри й поява зомбі: у фоні
            Clock.schedule_once(lambda dt: self._done(world, game_state, rgb))
        except Exception:
            err = traceback.format_exc()
            Clock.schedule_once(lambda dt: self._failed(err))

    def _on_progress(self, frac, text):
        Clock.schedule_once(lambda dt: self._show_progress(frac, text))

    def _show_progress(self, frac, text):
        if self.busy:
            self.progress.value = frac * 100
            self.status.text = text

    def _done(self, world, game_state, rgb):
        self.world, self.game_state, self.map_rgb = world, game_state, rgb
        self.map_view.set_image(rgb)
        self.progress.value = 100
        self.busy = False
        self._set_menu_enabled(True)
        self.progress.opacity = self.status.opacity = 0
        self.resume_game()                      # одразу в гру

    def _failed(self, err):
        print(err)
        self.status.text = "Помилка генерації: " + err.strip().splitlines()[-1]
        self.busy = False
        self._set_menu_enabled(True)

    # --- Гра, пауза, мапа -------------------------------------------------
    def resume_game(self):
        if self.game_state is not None:
            self.game.enter(self.game_state)
            self.sm.current = "game"

    def _build_pause(self):
        scr = Screen(name="pause")
        root = FloatLayout()
        with root.canvas.before:
            Color(0.03, 0.03, 0.04, 1)
            bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda w, v: setattr(bg, "pos", v), size=lambda w, v: setattr(bg, "size", v))
        root.add_widget(Label(text="Пауза", font_size="30sp", pos_hint={"center_x": 0.5, "top": 0.95},
                              size_hint=(1, None), height=dp(50)))
        col = BoxLayout(orientation="vertical", spacing=dp(10), size_hint=(None, None),
                        size=(dp(280), dp(200)), pos_hint={"center_x": 0.5, "center_y": 0.5})
        for text, cb in (("Продовжити", self.resume_game), ("Карта", self.open_map),
                         ("У головне меню", self.to_menu)):
            b = Button(text=text, font_size="19sp")
            b.bind(on_release=lambda *_, cb=cb: cb())
            col.add_widget(b)
        root.add_widget(col)
        scr.add_widget(root)
        return scr

    def open_pause(self):
        self.game.leave()
        self.sm.current = "pause"

    def _build_map(self):
        scr = Screen(name="map")
        root = FloatLayout()
        self.map_view = MapView()
        self.map_view.marker = self._player_marker
        root.add_widget(self.map_view)
        self.map_info = Label(text="", size_hint=(None, None), size=(dp(220), dp(24)), font_size="12sp",
                              pos_hint={"x": 0.02, "top": 0.99}, halign="left")
        self.map_info.bind(size=lambda w, s: setattr(w, "text_size", s))
        root.add_widget(self.map_info)
        bar = BoxLayout(size_hint=(1, None), height=dp(56), spacing=dp(6), padding=dp(6),
                        pos_hint={"x": 0, "y": 0})
        for text, cb in (("Назад", lambda *_: self.resume_game()),
                         ("Я тут", lambda *_: self.map_view.center_on_player(4.0)),
                         ("-", lambda *_: self.map_view.set_zoom(self.map_view.zoom / 1.5)),
                         ("+", lambda *_: self.map_view.set_zoom(self.map_view.zoom * 1.5))):
            b = Button(text=text, font_size="18sp", size_hint_x=2.0 if len(text) > 1 else 1.0)
            b.bind(on_release=cb)
            bar.add_widget(b)
        root.add_widget(bar)
        scr.add_widget(root)
        scr.bind(on_enter=self._map_enter, on_leave=self._map_leave)
        return scr

    def _player_marker(self):
        st = self.game_state
        if st is None:
            return None
        return st.px / st.size_m, 1.0 - st.py / st.size_m, -st.heading     # y світу вниз -> v мапи вгору

    def open_map(self):
        if self.game_state is not None:
            self.game.leave()
            self.sm.current = "map"

    def _map_enter(self, *_):
        self.map_view.center_on_player(4.0)
        self.map_ev = Clock.schedule_interval(self.map_view.tick, 1 / 15)
        st = self.game_state
        self.map_info.text = f"seed {st.world.seed} | x {st.px:.0f} y {st.py:.0f} м"

    def _map_leave(self, *_):
        if self.map_ev:
            self.map_ev.cancel()
            self.map_ev = None


if __name__ == "__main__":
    WorldApp().run()
