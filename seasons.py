"""Optional seasonal ambience on the desktop.

The overlay is a click-through, non-activating window pinned behind normal
windows: snow, leaves, petals or pollen drift over the wallpaper and never get
in the way of other programs. It is purely decorative and does not interact
with the pet.
"""

import math
import random
import time
import tkinter as tk

from platforms import dpi_scale, get_monitors, user32, virtual_bounds
from sprites import KEY

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x20
WS_EX_TOOLWINDOW = 0x80
WS_EX_NOACTIVATE = 0x08000000

SEASONS = ("winter", "spring", "summer", "autumn")

MONTH_SEASON = {
    1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
    6: "summer", 7: "summer", 8: "summer", 9: "autumn", 10: "autumn",
    11: "autumn", 12: "winter",
}

COLORS = {
    "winter": ("#ffffff", "#e8f1ff", "#cfe0fa", "#f7fbff"),
    "spring": ("#f6bfd2", "#f9dae6", "#ffffff", "#efadc5"),
    "summer": ("#f2d98a", "#f8ebba", "#ffffff"),
    "autumn": ("#e0893c", "#c9652c", "#e9c46a", "#b4522a"),
}

COUNT = {"winter": 70, "spring": 26, "summer": 18, "autumn": 30}


def current_season(month=None):
    if month is None:
        month = time.localtime().tm_mon
    return MONTH_SEASON.get(month, "winter")


def resolve(choice):
    """Turn an "off"/"auto"/season setting into a season name or None."""
    if choice == "auto":
        return current_season()
    return choice if choice in COUNT else None


class SeasonOverlay:
    def __init__(self, root, season):
        self.season = season
        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.title("")
        self.win.attributes("-topmost", False)
        self.win.attributes("-transparentcolor", KEY)
        self.win.configure(bg=KEY)
        left, top, right, bottom = virtual_bounds(get_monitors())
        self.width = max(320, right - left)
        self.height = max(240, bottom - top)
        self.win.geometry(f"{self.width}x{self.height}+{left}+{top}")
        self.canvas = tk.Canvas(
            self.win, width=self.width, height=self.height,
            bg=KEY, highlightthickness=0,
        )
        self.canvas.pack()
        self.win.update_idletasks()
        self.hwnd = user32.GetParent(self.win.winfo_id())
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(
            self.hwnd, GWL_EXSTYLE,
            style | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
        )
        self.scale = dpi_scale()
        self.particles = [self.make(initial=True) for _ in range(COUNT[season])]
        self.t = 0.0
        self.last = time.perf_counter()
        self.alive = True
        self.win.deiconify()
        self.win.lower()
        self.win.after(40, self.loop)

    # ----------------------------------------------------------------- pieces

    def make(self, initial=False):
        season = self.season
        if initial:
            y = random.uniform(0, self.height)
        else:
            y = random.uniform(-self.height * 0.12, -8)
        particle = {
            "x": random.uniform(0, self.width),
            "y": y,
            "phase": random.uniform(0, math.tau),
            "freq": random.uniform(0.2, 0.9),
            "color": random.choice(COLORS[season]),
        }
        if season == "winter":
            particle.update({
                "vx": random.uniform(-6, 6),
                "vy": random.uniform(22, 48),
                "amp": random.uniform(4, 18),
                "size": random.choice((2, 2, 2, 3)),
            })
        elif season == "autumn":
            particle.update({
                "vx": random.uniform(-14, 10),
                "vy": random.uniform(18, 36),
                "size": random.choice((2, 2, 3)),
                "stem": "#7a3e22",
            })
        elif season == "spring":
            particle.update({
                "vx": random.uniform(10, 26),
                "vy": random.uniform(12, 26),
                "size": random.choice((2, 2, 3)),
            })
        else:  # summer motes
            particle.update({
                "vx": random.uniform(-7, 7),
                "vy": random.uniform(3, 9),
                "size": random.choice((1, 2, 2)),
            })
        return particle

    def step(self, p, dt):
        season = self.season
        if season == "winter":
            p["x"] += (p["vx"] + math.sin(self.t * p["freq"] + p["phase"])
                       * p["amp"]) * dt
            p["y"] += p["vy"] * dt
        elif season == "autumn":
            p["x"] += (p["vx"] + math.sin(self.t * p["freq"] + p["phase"])
                       * 18) * dt
            p["y"] += p["vy"] * dt
        elif season == "spring":
            p["x"] += (p["vx"] + math.sin(self.t * p["freq"] + p["phase"])
                       * 11) * dt
            p["y"] += p["vy"] * dt
        else:
            p["x"] += p["vx"] * dt
            p["y"] += math.sin(self.t * p["freq"] + p["phase"]) * p["vy"] * dt

    def wrap(self, p):
        margin = 14
        if self.season == "summer":
            if p["x"] < -margin:
                p["x"] = self.width + margin
            elif p["x"] > self.width + margin:
                p["x"] = -margin
            if p["y"] < -margin:
                p["y"] = self.height + margin
            elif p["y"] > self.height + margin:
                p["y"] = -margin
            return
        if p["y"] > self.height + margin:
            fresh = self.make()
            p.update(fresh)
            p["y"] = -margin
        if p["x"] < -margin:
            p["x"] = self.width + margin
        elif p["x"] > self.width + margin:
            p["x"] = -margin

    # ----------------------------------------------------------------- render

    def draw(self):
        cv = self.canvas
        cv.delete("p")
        s = max(1, round(self.scale))
        for p in self.particles:
            x, y, size = p["x"], p["y"], p["size"]
            if self.season == "autumn":
                u = size * s
                cv.create_rectangle(x + u, y, x + 3 * u, y + u,
                                    fill=p["color"], outline="", tags=("p",))
                cv.create_rectangle(x, y + u, x + 4 * u, y + 2 * u,
                                    fill=p["color"], outline="", tags=("p",))
                cv.create_rectangle(x + u, y + 2 * u, x + 3 * u, y + 3 * u,
                                    fill=p["color"], outline="", tags=("p",))
                cv.create_rectangle(x + 4 * u, y + u, x + 5 * u, y + 2 * u,
                                    fill=p["stem"], outline="", tags=("p",))
            else:
                px = size * s
                cv.create_rectangle(x, y, x + px, y + px, fill=p["color"],
                                    outline="", tags=("p",))
                if self.season == "spring" and size > 2:
                    cv.create_rectangle(x, y, x + s, y + s, fill="#ffffff",
                                        outline="", tags=("p",))

    def loop(self):
        if not self.alive:
            return
        try:
            if not self.win.winfo_exists():
                return
        except tk.TclError:
            return
        now = time.perf_counter()
        dt = min(max(now - self.last, 0.0), 0.06)
        self.last = now
        self.t += dt
        for p in self.particles:
            self.step(p, dt)
            self.wrap(p)
        self.draw()
        try:
            self.win.after(40, self.loop)
        except tk.TclError:
            pass

    def close(self):
        self.alive = False
        try:
            self.win.destroy()
        except tk.TclError:
            pass
