"""Desktop-native arcade games.

The games run on a transparent, topmost canvas the size of the virtual
desktop instead of a separate game window: the real windows stay visible and
usable underneath, Clawd himself is drawn into the scene, and every game is a
short session that returns to the desktop on its own.  Only the pixels that
belong to the game (pet, ball, cookies, HUD) receive mouse input; the rest of
the screen keeps working normally.
"""

import ctypes
import math
import time
import tkinter as tk
from tkinter import font as tkfont

from i18n import t
from cosmetics import draw_accessories
from platforms import dpi_scale, get_monitors, get_platforms, user32, virtual_bounds
from sprites import KEY
from ui import (
    ACCENT,
    BORDER,
    FAINT,
    GOLD,
    MUTED,
    PANEL,
    TEXT,
    draw_icon,
    draw_pet,
    ICONS,
    round_rect,
)

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x20
WS_EX_TOOLWINDOW = 0x80

VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_SPACE = 0x20
VK_ESCAPE = 0x1B
VK_A = 0x41
VK_D = 0x44

user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short


def _key_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


class KeyState:
    """Global keyboard state.

    Reading keys through GetAsyncKeyState keeps the game playable even when
    the transparent overlay does not own the keyboard focus, which happens as
    soon as the player clicks one of their real windows.
    """

    TRACKED = (VK_LEFT, VK_RIGHT, VK_UP, VK_DOWN, VK_SPACE, VK_ESCAPE,
               VK_A, VK_D)

    def __init__(self):
        self.now = {vk: _key_down(vk) for vk in self.TRACKED}
        self.was = dict(self.now)

    def poll(self):
        self.was = self.now
        self.now = {vk: _key_down(vk) for vk in self.TRACKED}

    def down(self, vk):
        return self.now.get(vk, _key_down(vk))

    def pressed(self, vk):
        return self.now.get(vk, False) and not self.was.get(vk, False)


def _style_game_window(win):
    """Keep the overlay out of Alt+Tab while letting it receive input."""
    hwnd = user32.GetParent(win.winfo_id())
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    style &= ~WS_EX_TRANSPARENT
    style |= WS_EX_TOOLWINDOW
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
    return hwnd


class GameOverlay:
    """Shared transparent canvas, HUD, countdown and result screen."""

    game_id = "game"
    hint_key = ""
    lower_is_better = False

    def __init__(self, pet):
        self.pet = pet
        self.alive = True
        self.left, self.top, self.right, self.bottom = virtual_bounds(
            get_monitors()
        )
        self.width = max(480, self.right - self.left)
        self.height = max(360, self.bottom - self.top)
        self.u = dpi_scale()

        win = tk.Toplevel(pet.root)
        win.withdraw()
        win.overrideredirect(True)
        win.title("")
        win.attributes("-topmost", True)
        win.attributes("-transparentcolor", KEY)
        win.configure(bg=KEY)
        win.geometry(f"{self.width}x{self.height}+{self.left}+{self.top}")
        self.win = win
        self.cv = tk.Canvas(
            win, width=self.width, height=self.height,
            bg=KEY, highlightthickness=0, takefocus=True,
        )
        self.cv.pack()
        win.update_idletasks()
        self.hwnd = _style_game_window(win)
        pet.ignore.add(self.hwnd)

        self.f_small = tkfont.Font(family="Segoe UI", size=9)
        self.f_body = tkfont.Font(family="Segoe UI", size=10, weight="bold")
        self.f_label = tkfont.Font(family="Segoe UI", size=8)
        self.f_title = tkfont.Font(family="Segoe UI", size=19, weight="bold")
        self.f_big = tkfont.Font(family="Segoe UI", size=34, weight="bold")

        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<ButtonPress-3>", lambda e: self.close())
        win.bind("<Escape>", lambda e: self.close())
        win.protocol("WM_DELETE_WINDOW", self.close)

        self.keys = KeyState()
        self.t = 0.0
        self.last = time.perf_counter()
        self.mode = "ready"
        self.ready_left = 2.4
        self.result_title = ""
        self.result_lines = []
        self.result_at = 0.0
        self.score = 0
        self.saved = False
        self.best = int(pet.stats.get("best_" + self.game_id, 0))
        self.best_now = self.best

        win.deiconify()
        win.lift()
        win.after(40, self._focus)
        win.after(16, self.loop)

    def _focus(self):
        if not self.alive:
            return
        try:
            self.win.focus_force()
            self.cv.focus_set()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ input

    def _press(self, event):
        if self.mode == "over":
            self.close()
            return
        if self._on_quit_button(event.x, event.y):
            self.close()
            return
        if self.mode == "ready":
            return
        self.press(event.x, event.y)

    def _motion(self, event):
        if self.mode == "play":
            self.motion(event.x, event.y)

    def _release(self, event):
        if self.mode == "play":
            self.release(event.x, event.y)

    # -------------------------------------------------------------- lifecycle

    def loop(self):
        if not self.alive:
            return
        now = time.perf_counter()
        dt = min(max(now - self.last, 0.0), 0.05)
        self.last = now
        self.t += dt
        try:
            self.keys.poll()
            if self.keys.pressed(VK_ESCAPE):
                self.close()
                return
            if self.mode == "ready":
                self.ready_left -= dt
                if self.ready_left <= 0:
                    self.mode = "play"
                    self.started()
            elif self.mode == "play":
                self.step(dt)
            elif self.mode == "over" and self.t >= self.result_at:
                self.close()
                return
            self.draw()
        except Exception:
            from log import log_exception

            log_exception()
            self.close()
            return
        try:
            self.win.after(16, self.loop)
        except tk.TclError:
            pass

    def close(self):
        if not self.alive:
            return
        if self.mode != "over":
            try:
                self.save_result()
            except Exception:
                from log import log_exception

                log_exception()
        self.alive = False
        self.pet.ignore.discard(self.hwnd)
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        self.pet.game_finished(self)

    def finish(self, title, lines):
        if self.mode == "over":
            return
        self.save_result()
        self.mode = "over"
        self.result_title = title
        self.result_lines = list(lines)
        self.result_at = self.t + 5.0

    # --------------------------------------------------------------- overrides

    def started(self):
        pass

    def step(self, dt):
        pass

    def draw_scene(self):
        pass

    def press(self, x, y):
        pass

    def motion(self, x, y):
        pass

    def release(self, x, y):
        pass

    def hud_text(self):
        return ""

    def save_result(self):
        self.report()

    def report(self, counts=None, best=None):
        if self.saved:
            return
        self.saved = True
        self.pet.arcade_result(
            self.game_id,
            score=self.score,
            counts=counts or {},
            best=best,
            lower=self.lower_is_better,
        )

    # ---------------------------------------------------------------- drawing

    def panel(self, x1, y1, x2, y2, r=14, fill=PANEL, outline=BORDER):
        return round_rect(self.cv, x1, y1, x2, y2, r, fill,
                          outline=outline, width=1)

    def label(self, x, y, text, font=None, color=TEXT, anchor="center"):
        return self.cv.create_text(
            x, y, text=text, fill=color,
            font=font or self.f_body, anchor=anchor,
        )

    def chip(self, x, y, text, font=None, color=TEXT, fill=PANEL,
             outline=BORDER, pad=12):
        font = font or self.f_small
        width = font.measure(text) + pad * 2
        height = font.metrics("linespace") + pad
        self.panel(x - width / 2, y - height / 2, x + width / 2, y + height / 2,
                   10, fill, outline)
        return self.cv.create_text(x, y, text=text, fill=color, font=font)

    def pet_size(self, cells=3):
        return max(2, int(round(cells * self.u)))

    def draw_clawd(self, cx, bottom, s, frame=0, look=0):
        draw_pet(self.cv, cx, bottom, s, look=look, frame=frame)
        draw_accessories(self.cv, self.pet.hat, self.pet.glasses,
                         cx - 6 * s, bottom - 8 * s, s)

    def icon(self, name, cx, cy, p):
        pattern, color = ICONS[name]
        draw_icon(self.cv, pattern, color,
                  cx - len(pattern[0]) * p / 2, cy - len(pattern) * p / 2, p)

    def _on_quit_button(self, x, y):
        return self.width - 52 <= x <= self.width - 12 and 10 <= y <= 50

    def _draw_chrome(self):
        # quit button
        self.panel(self.width - 52, 10, self.width - 12, 50, 10, PANEL, BORDER)
        self.label(self.width - 32, 28, "×", self.f_title, TEXT)

        hint = t(self.hint_key) if self.hint_key else ""
        if hint:
            w = self.f_small.measure(hint) + 24
            x1 = 16
            y2 = self.height - 14
            self.panel(x1, y2 - 34, x1 + w, y2, 10, PANEL, BORDER)
            self.label(x1 + 12, y2 - 17, hint, self.f_small, MUTED,
                       anchor="w")

    def _draw_ready(self):
        cx, cy = self.width / 2, self.height / 2
        self.panel(cx - 170, cy - 96, cx + 170, cy + 96, 22, PANEL, BORDER)
        number = max(1, int(math.ceil(self.ready_left)))
        self.label(cx, cy - 16, str(number), self.f_big, GOLD)
        self.label(cx, cy + 52, t("arcade.ready"), self.f_small, MUTED)

    def _draw_result(self):
        cx, cy = self.width / 2, self.height / 2
        w, h = 460, 246
        x1, y1 = cx - w / 2, cy - h / 2
        self.panel(x1, y1, x1 + w, y1 + h, 22, PANEL, BORDER)
        self.label(cx, y1 + 40, self.result_title, self.f_title, GOLD)
        for i, line in enumerate(self.result_lines[:4]):
            self.label(cx, y1 + 86 + i * 26, line, self.f_body, TEXT)
        self.label(cx, y1 + h - 24, t("arcade.return"), self.f_small, MUTED)

    def draw(self):
        cv = self.cv
        cv.delete("all")
        self.draw_scene()
        self._draw_chrome()

        if self.mode == "ready":
            self._draw_ready()
        elif self.mode == "over":
            self._draw_result()
        else:
            hud = self.hud_text()
            if hud:
                w = self.f_body.measure(hud) + 60
                self.panel(self.width / 2 - w / 2, 12,
                           self.width / 2 + w / 2, 54, 12, PANEL, BORDER)
                self.label(self.width / 2, 33, hud, self.f_body, TEXT)

    # ---------------------------------------------------------------- helpers

    def platforms_local(self, refresh=False, interval=0.25):
        """Visible window rectangles plus the monitor work areas.

        Keys are window handles (or ``("ground", index)``) so a game can tell
        which surface the pet is standing on and follow it when the window
        moves.
        """
        now = time.perf_counter()
        if refresh or now - getattr(self, "plats_at", 0.0) > interval:
            self.plats_at = now
            raw = get_platforms(self.pet.ignore)
            for idx, (ml, mt, mr, mb) in enumerate(get_monitors()):
                raw[("ground", idx)] = (ml, mb - 3, mr, mb + 400)
            self.plats = {
                key: (l - self.left, t - self.top, r - self.left, b - self.top)
                for key, (l, t, r, b) in raw.items()
            }
        return self.plats

    def platforms_due(self, interval=0.25):
        """True when the cached window layout is older than ``interval``."""
        return time.perf_counter() - getattr(self, "plats_at", 0.0) >= interval

    def monitor_local(self, cx):
        """Work area of the monitor under the given absolute x, in canvas space."""
        monitors = self.pet.monitors
        chosen = monitors[0]
        for mon in monitors:
            if mon[0] <= cx < mon[2]:
                chosen = mon
                break
        l, t, r, b = chosen
        return l - self.left, t - self.top, r - self.left, b - self.top

    @staticmethod
    def circle_rect(cx, cy, radius, rect):
        """Return (nx, ny, penetration) for a circle overlapping an AABB."""
        l, t, r, b = rect
        px = min(max(cx, l), r)
        py = min(max(cy, t), b)
        dx, dy = cx - px, cy - py
        d2 = dx * dx + dy * dy
        if d2 > radius * radius:
            return None
        if d2 > 1e-6:
            dist = math.sqrt(d2)
            return dx / dist, dy / dist, radius - dist
        # Centre is inside the rectangle: leave through the nearest edge.
        dl, dr = cx - l, r - cx
        dt, db = cy - t, b - cy
        edge = min(dl, dr, dt, db)
        if edge == dl:
            return -1.0, 0.0, dl + radius
        if edge == dr:
            return 1.0, 0.0, dr + radius
        if edge == dt:
            return 0.0, -1.0, dt + radius
        return 0.0, 1.0, db + radius

    def draw_shadow(self, cx, bottom, width):
        self.cv.create_oval(
            cx - width / 2, bottom - 4 * self.u,
            cx + width / 2, bottom + 4 * self.u,
            fill="#1a2029", outline="",
        )
