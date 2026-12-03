import ctypes
import math
import random
import time
import tkinter as tk
from ctypes import wintypes as wt
from tkinter import messagebox

from autostart import autostart_enabled, set_autostart
from minigames import GameWindow
from sprites import BODY, COL, CW, CH, H, KEY, LEGS, OX, OY, PATTERNS, S, W
from stats_window import StatsWindow
from storage import load_state, save_state
from ui import resource_path

user32 = ctypes.windll.user32
dwm = ctypes.windll.dwmapi
user32.SetProcessDPIAware()
user32.GetParent.argtypes = [wt.HWND]
user32.GetParent.restype = wt.HWND
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongW.restype = ctypes.c_long

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def get_platforms(me):
    res = {}

    @WNDENUMPROC
    def cb(hwnd, _):
        if hwnd == me or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        if user32.GetWindowTextLengthW(hwnd) == 0:
            return True
        cloaked = wt.DWORD()
        dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
        if cloaked.value:
            return True
        r = wt.RECT()
        dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r))
        if r.top <= 0 or r.right - r.left < 150 or r.bottom - r.top < 50:
            return True
        res[hwnd] = (r.left, r.top, r.right)
        return True

    user32.EnumWindows(cb, 0)
    return res


def work_area():
    r = wt.RECT()
    user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    return r


class Pet:
    def __init__(self):
        state = load_state()
        self.name = state["name"]
        self.stats = {
            key: state[key]
            for key in ("pets", "throws", "feeds", "games", "best", "sleep", "uptime", "distance")
        }

        self.root = r = tk.Tk()
        r.overrideredirect(True)
        r.attributes("-topmost", True, "-transparentcolor", KEY)
        r.config(bg=KEY)
        self.cv = tk.Canvas(r, width=CW, height=CH, bg=KEY, highlightthickness=0)
        self.cv.pack()
        self.cv.bind("<ButtonPress-1>", self.grab)
        self.cv.bind("<B1-Motion>", self.drag)
        self.cv.bind("<ButtonRelease-1>", self.release)
        self.cv.bind("<Double-Button-1>", self.start_dance)
        self.cv.bind("<Button-3>", self.show_menu)
        r.update_idletasks()
        try:
            r.iconbitmap(resource_path("clawd.ico"))
        except tk.TclError:
            pass
        self.me = user32.GetParent(r.winfo_id())

        self.menu = tk.Menu(r, tearoff=0)
        self.menu.add_command(label="Feed", command=self.feed)
        self.menu.add_command(label="Dance", command=self.start_dance)
        self.menu.add_command(label="Throw", command=self.launch)
        self.menu.add_command(label="Mini-games", command=self.open_games)
        self.menu.add_command(label="Stats", command=self.open_stats)
        self.menu.add_command(label="Move here", command=self.teleport_here)
        self.menu.add_separator()
        self.menu.add_command(label="Sleep / Wake", command=self.toggle_sleep)
        self.topmost = tk.BooleanVar(value=True)
        self.menu.add_checkbutton(label="Always on top", variable=self.topmost,
                                  command=self.apply_topmost)
        try:
            enabled = autostart_enabled()
        except OSError:
            enabled = False
        self.autostart = tk.BooleanVar(value=enabled)
        self.menu.add_checkbutton(label="Autostart", variable=self.autostart,
                                  command=self.toggle_autostart)
        self.menu.add_separator()
        self.menu.add_command(label="Exit", command=self.quit)

        self.x = float(state["x"])
        self.y = float(state["y"])
        wa = work_area()
        self.x = max(float(wa.left), min(self.x, float(wa.right - W)))
        self.y = max(0.0, min(self.y, float(wa.bottom)))

        self.vx = self.vy = 0.0
        self.dir = 1
        self.on = None
        self.dragging = False
        self.moved = False
        self.press = (0, 0)
        self.motion = (0.0, 0.0, 0.0)
        self.tvx = self.tvy = 0.0
        self.idle = 0
        self.t = 0
        self.asleep = False
        self.last_action = 0
        self.sleep_after = 1500
        self.dance_until = 0
        self.look = 0
        self.look_y = 0
        self.fx = []
        self.ct = None
        self.stroke = 0.0
        self.last_mouse = None
        self.last_pet_at = 0.0
        self.snack = None
        self.stats_win = None
        self.game_win = None
        self.last_time = time.perf_counter()
        self.tick()
        r.mainloop()

    def save(self):
        data = dict(self.stats)
        data["name"] = self.name
        data["x"] = self.x
        data["y"] = self.y
        save_state(data)

    def rename(self, name):
        name = name.strip()
        if not name:
            return
        self.name = name[:20]
        self.save()

    def level_info(self):
        xp = (
            self.stats["pets"] * 2
            + self.stats["throws"] * 5
            + self.stats["feeds"] * 4
            + self.stats["games"] * 15
            + self.stats["best"] // 10
        )
        level = int(math.sqrt(xp / 60)) + 1
        base = 60 * (level - 1) ** 2
        nxt = 60 * level ** 2
        progress = (xp - base) / max(nxt - base, 1)
        return level, xp, nxt, progress

    def snapshot(self):
        level, xp, nxt, progress = self.level_info()
        return {
            "name": self.name,
            "level": level,
            "xp": xp,
            "next_xp": nxt,
            "progress": progress,
            **self.stats,
        }

    def wake(self):
        self.last_action = self.t
        self.asleep = False

    def pet_me(self):
        self.wake()
        self.stats["pets"] += 1
        self.last_pet_at = time.perf_counter()
        self.spawn("heart", 4, y=OY + 8)

    def start_dance(self, event=None):
        self.wake()
        if self.dragging or self.on is None:
            return
        self.dance_until = self.t + 110
        self.spawn("heart", 3, y=OY + 6)

    def feed(self):
        self.wake()
        if self.snack is not None:
            return
        self.snack = {"x": OX + W / 2, "y": OY - 54, "vy": 0.0}

    def update_snack(self):
        if self.snack is None:
            return
        snack = self.snack
        snack["vy"] = min(snack["vy"] + 1.2, 16)
        snack["y"] += snack["vy"]
        if snack["y"] >= OY + 8:
            self.snack = None
            self.stats["feeds"] += 1
            self.spawn("heart", 2, y=OY + 4)

    def launch(self):
        self.wake()
        self.dance_until = 0
        self.on, self.vx, self.vy = None, random.uniform(-5, 5), -random.uniform(17, 23)
        self.stats["throws"] += 1

    def teleport_here(self):
        mx, my = self.root.winfo_pointerx(), self.root.winfo_pointery()
        self.x, self.y = mx - W / 2, my + H / 2
        self.on, self.vx, self.vy = None, 0, 0
        self.wake()

    def toggle_sleep(self):
        if self.asleep:
            self.wake()
        elif self.on is not None:
            self.asleep = True
            self.dance_until = 0
            self.spawn("z", 2, x=OX + W / 2 + 14, y=OY - 2)

    def apply_topmost(self):
        self.root.attributes("-topmost", self.topmost.get())

    def toggle_autostart(self):
        try:
            set_autostart(self.autostart.get())
        except OSError as error:
            self.autostart.set(not self.autostart.get())
            messagebox.showerror("Autostart", f"Could not change autostart:\n{error}")

    def open_stats(self):
        self.wake()
        try:
            if self.stats_win is not None and self.stats_win.winfo_exists():
                self.stats_win.deiconify()
                self.stats_win.lift()
                self.stats_win.focus_force()
                return
        except tk.TclError:
            pass
        self.stats_win = StatsWindow(self)

    def open_games(self):
        self.wake()
        try:
            if self.game_win is not None and self.game_win.win.winfo_exists():
                self.game_win.focus()
                return
        except tk.TclError:
            pass
        self.game_win = GameWindow(self)

    def record_game(self, score):
        self.stats["games"] += 1
        if score > self.stats["best"]:
            self.stats["best"] = score
        self.save()

    def quit(self):
        self.save()
        self.root.destroy()

    def show_menu(self, e):
        self.wake()
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def set_click_through(self, on):
        if self.ct == on:
            return
        self.ct = on
        GWL_EXSTYLE, WS_EX_TRANSPARENT = -20, 0x20
        st = user32.GetWindowLongW(self.me, GWL_EXSTYLE)
        st = (st | WS_EX_TRANSPARENT) if on else (st & ~WS_EX_TRANSPARENT)
        user32.SetWindowLongW(self.me, GWL_EXSTYLE, st)

    def grab(self, e):
        self.press = (e.x_root, e.y_root)
        self.motion = (e.x_root, e.y_root, time.time())
        self.tvx = self.tvy = 0.0
        self.moved = False
        self.dragging = True
        self.dance_until = 0
        self.vx = self.vy = 0
        self.wake()

    def drag(self, e):
        if not self.moved:
            if abs(e.x_root - self.press[0]) < 5 and abs(e.y_root - self.press[1]) < 5:
                return
            self.moved = True
            self.on = None
        self.x = e.x_root - W / 2
        self.y = e.y_root + H / 2
        now = time.time()
        px, py, pt = self.motion
        dt = max(now - pt, 0.001)
        self.tvx = max(-35, min(35, (e.x_root - px) / dt * 0.03))
        self.tvy = max(-35, min(35, (e.y_root - py) / dt * 0.03))
        self.motion = (e.x_root, e.y_root, now)
        self.last_action = self.t

    def release(self, e):
        self.dragging = False
        if not self.moved:
            self.wake()
            return
        self.on = None
        self.vx, self.vy = self.tvx, self.tvy
        if abs(self.vx) + abs(self.vy) > 1.5:
            self.stats["throws"] += 1

    def spawn(self, kind, n=1, x=None, y=None, up=1.0, spread=18):
        bx = OX + W / 2 if x is None else x
        by = OY + 6 if y is None else y
        for _ in range(n):
            self.fx.append({
                "kind": kind,
                "x": bx + random.uniform(-spread, spread),
                "y": by + random.uniform(-4, 4),
                "vx": random.uniform(-1.3, 1.3),
                "vy": -random.uniform(0.7, 2.0) * up,
                "life": random.randint(26, 48),
            })

    def update_fx(self):
        for f in self.fx:
            f["x"] += f["vx"]
            f["y"] += f["vy"]
            f["vy"] += 0.05
            f["life"] -= 1
        self.fx = [f for f in self.fx if f["life"] > 0]

    def update_look(self):
        try:
            mx = self.root.winfo_pointerx()
            my = self.root.winfo_pointery()
        except tk.TclError:
            return
        cx = self.x + W / 2
        cy = self.y - H / 2
        self.look = 1 if mx > cx + 24 else (-1 if mx < cx - 24 else 0)
        self.look_y = 1 if my > cy + 30 else (-1 if my < cy - 30 else 0)

    def draw_face(self, ox, oy):
        cv = self.cv
        row = 1 + self.look_y
        lx, rx = 3 + self.look, 8 + self.look

        def cell(i, j, color=COL["K"]):
            cv.create_rectangle(ox + i * S, oy + j * S, ox + (i + 1) * S,
                                oy + (j + 1) * S, fill=color, outline="")

        if self.asleep:
            for i in (lx, lx + 1, rx, rx + 1):
                cell(i, row, COL["K"])
        else:
            cell(lx, row)
            cell(rx, row)

    def draw_arms(self, ox, oy, phase):
        cv = self.cv
        up = (1, 2)
        down = (3, 4)
        left = up if phase == 0 else down
        right = down if phase == 0 else up
        for col, rows in ((0, left), (11, right)):
            for j in rows:
                cv.create_rectangle(ox + col * S, oy + j * S,
                                    ox + (col + 1) * S, oy + (j + 1) * S,
                                    fill=COL["O"], outline="")

    def draw_fx(self, f):
        pat, color, p = PATTERNS[f["kind"]]
        x0 = f["x"] - len(pat[0]) * p / 2
        y0 = f["y"] - len(pat) * p / 2
        for j, row in enumerate(pat):
            for i, ch in enumerate(row):
                if ch == "1":
                    self.cv.create_rectangle(x0 + i * p, y0 + j * p,
                                             x0 + (i + 1) * p, y0 + (j + 1) * p,
                                             fill=color, outline="")

    def draw(self, frame, dancing=False):
        cv = self.cv
        cv.delete("all")
        hop = -abs((self.t // 4) % 6 - 3) * 2 if dancing else 0
        ox, oy = OX, OY + hop
        skip = {(0, 2), (0, 3), (11, 2), (11, 3)} if dancing else set()
        for j, row in enumerate(BODY + LEGS[frame]):
            for i, c in enumerate(row):
                if c in COL and (i, j) not in skip:
                    cv.create_rectangle(ox + i * S, oy + j * S, ox + (i + 1) * S,
                                        oy + (j + 1) * S, fill=COL[c], outline="")
        if dancing:
            self.draw_arms(ox, oy, (self.t // 5) % 2)
        self.draw_face(ox, oy)
        if self.snack is not None:
            x, y = self.snack["x"], self.snack["y"]
            cv.create_rectangle(x - 9, y - 9, x + 9, y + 9, fill="#C98A4B", outline="")
            cv.create_rectangle(x - 5, y - 5, x - 2, y - 2, fill="#5A3A1E", outline="")
            cv.create_rectangle(x + 2, y + 2, x + 5, y + 5, fill="#5A3A1E", outline="")
        for f in self.fx:
            self.draw_fx(f)

    def place(self):
        self.root.geometry(f"{CW}x{CH}+{int(self.x - OX)}+{int(self.y - H - OY)}")

    def tick(self):
        now = time.perf_counter()
        dt = min(now - self.last_time, 0.2)
        self.last_time = now
        self.t += 1
        self.stats["uptime"] += dt
        if self.asleep:
            self.stats["sleep"] += dt
        if self.t % 600 == 0:
            self.save()

        wa = work_area()
        plats = get_platforms(self.me)
        plats[0] = (wa.left, wa.bottom, wa.right)
        cx = self.x + W / 2
        walking = False
        self.update_fx()
        self.update_snack()
        self.update_look()
        try:
            mx, my = self.root.winfo_pointerx(), self.root.winfo_pointery()
        except tk.TclError:
            mx = my = -9999
        over = self.x - 8 <= mx <= self.x + W + 8 and self.y - H - 8 <= my <= self.y + 4
        if over and self.asleep:
            self.wake()
        if (not self.dragging and not self.asleep and self.on is not None
                and self.t - self.last_action > self.sleep_after):
            self.asleep = True
            self.spawn("z", 2, x=OX + W / 2 + 14, y=OY - 2)
        if over and not self.dragging and not self.asleep:
            if self.last_mouse is not None:
                px, py = self.last_mouse
                d = abs(mx - px) + abs(my - py)
                if 0 < d < 160:
                    self.stroke += d
            if self.stroke >= 60 and now - self.last_pet_at > 0.2:
                self.stroke = 0.0
                self.pet_me()
        self.last_mouse = (mx, my) if over else None
        if self.asleep:
            if self.on is not None and self.on in plats:
                self.y = plats[self.on][1]
            elif self.on is not None:
                self.asleep = False
                self.on = None
            if self.t % 24 == 0:
                self.spawn("z", 1, x=OX + W / 2 + 16, y=OY - 2, up=0.5, spread=4)
            self.draw(0)
            self.place()
            self.set_click_through(not over)
            self.root.after(30, self.tick)
            return
        dancing = self.t < self.dance_until and self.on is not None
        if not self.dragging:
            if dancing:
                if self.on in plats:
                    self.y = plats[self.on][1]
                if self.t % 16 == 0:
                    self.spawn("heart", 1, x=OX + W / 2 + random.choice((-26, 26)),
                               y=OY + 8, spread=2)
            elif self.on is not None and self.on in plats:
                l, t, r = plats[self.on]
                self.y = t
                if self.idle > 0:
                    self.idle -= 1
                else:
                    walking = True
                    self.x += self.dir * 3
                    self.stats["distance"] += 3
                    cx = self.x + W / 2
                    if (self.dir > 0 and cx > r - 6) or (self.dir < 0 and cx < l + 6):
                        if random.random() < 0.3:
                            self.on, self.vx, self.vy = None, self.dir * 2, 0
                        else:
                            self.dir *= -1
                    elif random.random() < 0.015:
                        self.on, self.vx, self.vy = None, self.dir * 4, -random.choice((12, 18))
                    elif random.random() < 0.01:
                        self.idle = random.randint(30, 90)
                    elif random.random() < 0.01:
                        self.dir *= -1
            else:
                self.on = None
            if self.on is None and not dancing:
                prev = self.y
                self.vy += 1.2
                self.y += self.vy
                self.x += self.vx
                cx = self.x + W / 2
                if self.vy > 0:
                    for h, (l, t, r) in plats.items():
                        if l <= cx <= r and prev <= t <= self.y:
                            self.on, self.y, self.vx, self.vy = h, t, 0, 0
                            break
                if self.x < wa.left:
                    self.x, self.vx = wa.left, abs(self.vx) * 0.6
                elif self.x > wa.right - W:
                    self.x, self.vx = wa.right - W, -abs(self.vx) * 0.6
        frame = (self.t // 6) % 2 if walking and not dancing else 0
        self.draw(frame, dancing)
        self.place()
        if not self.dragging:
            self.set_click_through(not over)
        self.root.after(30, self.tick)


if __name__ == "__main__":
    Pet()
