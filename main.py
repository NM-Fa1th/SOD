"""Перегляд згенерованої мапи (біоми, води, бази, дороги, будівлі, дерева, каміння).

Керування: один палець = перетягування, два пальці = зум (на ПК: колесо миші).
Генерація йде у фоновому потоці зі шкалою завантаження.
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
from kivy.graphics import Color, Rectangle  # noqa: E402
from kivy.graphics.texture import Texture  # noqa: E402
from kivy.metrics import dp  # noqa: E402
from kivy.uix.boxlayout import BoxLayout  # noqa: E402
from kivy.uix.button import Button  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.progressbar import ProgressBar  # noqa: E402
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager  # noqa: E402
from kivy.uix.widget import Widget  # noqa: E402

import config  # noqa: E402
from game import GameScreen  # noqa: E402
from gamelogic import GameState  # noqa: E402
from render import describe, render_rgb  # noqa: E402
from worldgen import generate_world  # noqa: E402

MAX_ZOOM = 12.0


class MapView(Widget):
    """Мапа з перетягуванням і зумом.

    zoom=1: вся мапа вміщується квадратом. (cu, cv) = точка мапи в центрі
    екрана, у частках 0..1 (cu вправо, cv вгору).
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.texture = None
        self.zoom = 1.0
        self.cu = self.cv = 0.5
        self._touches = {}
        self._pinch = None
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

    def _set_zoom(self, zoom):
        self.zoom = max(1.0, min(MAX_ZOOM, zoom))
        self._redraw()

    # --- Дотики -----------------------------------------------------------
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if touch.is_mouse_scrolling:
            self._set_zoom(self.zoom * (1.2 if touch.button == "scrolldown" else 1 / 1.2))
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
                self._set_zoom(self.zoom * dist / self._pinch)
            self._pinch = dist
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            self._touches.pop(touch.uid, None)
            self._pinch = None
            return True
        return False


class WorldApp(App):
    def build(self):
        self.seed = config.SEED
        self.busy = False
        self.world = None
        self.game_state = None

        root = BoxLayout(orientation="vertical")
        self.view = MapView()
        self.progress = ProgressBar(max=100, value=0, size_hint_y=None, height=dp(10))
        self.info = Label(size_hint_y=None, height=dp(110), font_size="12sp", halign="center")
        self.info.bind(size=lambda w, s: setattr(w, "text_size", s))

        bar = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(6), padding=dp(6))
        self.buttons = []
        for text, cb in (("<  seed", lambda *_: self.set_seed(self.seed - 1)),
                         ("Випадковий", lambda *_: self.set_seed(random.randint(0, 999999))),
                         ("seed  >", lambda *_: self.set_seed(self.seed + 1))):
            btn = Button(text=text, on_release=cb)
            self.buttons.append(btn)
            bar.add_widget(btn)

        self.play_btn = Button(text="Грати", on_release=lambda *_: self.play())
        self.buttons.append(self.play_btn)
        bar.add_widget(self.play_btn)

        root.add_widget(self.view)
        root.add_widget(self.progress)
        root.add_widget(self.info)
        root.add_widget(bar)

        # Два екрани: перегляд мапи і гра
        self.sm = ScreenManager(transition=NoTransition())
        map_screen = Screen(name="map")
        map_screen.add_widget(root)
        self.game = GameScreen(on_back=self.back_to_map, name="game")
        self.sm.add_widget(map_screen)
        self.sm.add_widget(self.game)

        self.regenerate()
        return self.sm

    def play(self):
        if self.game_state is not None and not self.busy:
            self.game.enter(self.game_state)
            self.sm.current = "game"

    def back_to_map(self):
        self.game.leave()
        self.sm.current = "map"

    def set_seed(self, seed):
        if not self.busy:
            self.seed = seed
            self.regenerate()

    # --- Генерація у фоні -------------------------------------------------
    def regenerate(self):
        self.busy = True
        for b in self.buttons:
            b.disabled = True
        self.progress.value = 0
        self.info.text = f"seed {self.seed}: генерація..."
        threading.Thread(target=self._work, args=(self.seed,), daemon=True).start()

    def _work(self, seed):
        """Фоновий потік: жодних віджетів і текстур, лише обчислення."""
        try:
            world = generate_world(seed, progress=self._on_progress)
            self._on_progress(1.0, "Малюю мапу...")
            rgb = render_rgb(world)
            info = describe(world)
            self._on_progress(1.0, "Готую гру: зомбі...")
            game_state = GameState(world)        # важкі масиви й поява зомбі: у фоні, не в UI
            Clock.schedule_once(lambda dt: self._done(world, game_state, rgb, info))
        except Exception:
            err = traceback.format_exc()
            Clock.schedule_once(lambda dt: self._failed(err))

    def _on_progress(self, frac, text):
        Clock.schedule_once(lambda dt: self._show_progress(frac, text))

    def _show_progress(self, frac, text):
        self.progress.value = frac * 100
        if self.busy:
            self.info.text = f"seed {self.seed}: {text}"

    def _done(self, world, game_state, rgb, info):
        self.world = world
        self.game_state = game_state
        self.view.set_image(rgb)
        self.progress.value = 100
        self.info.text = info
        self._finish()

    def _failed(self, err):
        print(err)
        self.info.text = "Помилка генерації:\n" + err.strip().splitlines()[-1]
        self._finish()

    def _finish(self):
        self.busy = False
        for b in self.buttons:
            b.disabled = False


if __name__ == "__main__":
    WorldApp().run()
