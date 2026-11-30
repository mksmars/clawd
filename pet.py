import ctypes
import random
import time
import tkinter as tk
from ctypes import wintypes as wt
user32 = ctypes.windll.user32
dwm = ctypes.windll.dwmapi
user32.SetProcessDPIAware()
user32.GetParent.argtypes = [wt.HWND]
user32.GetParent.restype = wt.HWND
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongW.restype = ctypes.c_long
S = 7
KEY = "#ff00ff"
COL = {"O": "#DA7756", "K": "#000000"}
BODY = [
    "..OOOOOOOO..",
    "..OOOOOOOO..",
    "OOOOOOOOOOOO",
    "OOOOOOOOOOOO",
    "..OOOOOOOO..",
    "..OOOOOOOO..",
]
LEGS = [
    ["..O.O..O.O..",
     "..O.O..O.O.."],
    ["...OO..OO...",
     "...OO..OO..."],
]
W, H = 12 * S, 8 * S
CW, CH = W + 160, H + 190
OX, OY = (CW - W) // 2, CH - H
PATTERNS = {
    "heart": (["01010", "11111", "11111", "01110", "00100"], "#F2545B", 2),
    "z":     (["111", "001", "010", "100", "111"], "#A9D6FF", 3),
}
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
        self.me = user32.GetParent(r.winfo_id())
        self.menu = tk.Menu(r, tearoff=0)
        self.menu.add_command(label="Pet", command=self.pet_me)
        self.menu.add_command(label="Dance", command=self.start_dance)
        self.menu.add_command(label="Throw", command=self.launch)
        self.menu.add_command(label="Move here", command=self.teleport_here)
        self.menu.add_separator()
        self.menu.add_command(label="Sleep / Wake", command=self.toggle_sleep)
        self.topmost = tk.BooleanVar(value=True)
        self.menu.add_checkbutton(label="Always on top", variable=self.topmost,
                                  command=self.apply_topmost)
        self.menu.add_separator()
        self.menu.add_command(label="Exit", command=r.destroy)
        self.x, self.y = 300.0, 0.0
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
        self.fx = []
        self.ct = None
        self.tick()
        r.mainloop()
    def wake(self):
        self.last_action = self.t
        self.asleep = False
    def pet_me(self):
        self.wake()
        self.spawn("heart", 4, y=OY + 8)
    def start_dance(self, event=None):
        self.wake()
        if self.dragging or self.on is None:
            return
        self.dance_until = self.t + 110
        self.spawn("heart", 3, y=OY + 6)
    def launch(self):
        self.wake()
        self.dance_until = 0
        self.on, self.vx, self.vy = None, random.uniform(-5, 5), -random.uniform(17, 23)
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
            self.pet_me()
            return
        self.on = None
        self.vx, self.vy = self.tvx, self.tvy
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
        except tk.TclError:
            return
        c = self.x + W / 2
        self.look = 1 if mx > c + 24 else (-1 if mx < c - 24 else 0)
    def draw_face(self, ox, oy):
        cv = self.cv
        lx, rx = 3 + self.look, 8 + self.look
        def cell(i, j, color=COL["K"]):
            cv.create_rectangle(ox + i * S, oy + j * S, ox + (i + 1) * S,
                                oy + (j + 1) * S, fill=color, outline="")
        if self.asleep:
            for i in (lx, lx + 1, rx, rx + 1):
                cell(i, 1, COL["K"])
        else:
            cell(lx, 1)
            cell(rx, 1)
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
    def draw(self, frame):
        cv = self.cv
        cv.delete("all")
        hop = -abs((self.t // 4) % 6 - 3) * 2 if self.t < self.dance_until else 0
        ox, oy = OX, OY + hop
        for j, row in enumerate(BODY + LEGS[frame]):
            for i, c in enumerate(row):
                if c in COL:
                    cv.create_rectangle(ox + i * S, oy + j * S, ox + (i + 1) * S,
                                        oy + (j + 1) * S, fill=COL[c], outline="")
        self.draw_face(ox, oy)
        for f in self.fx:
            self.draw_fx(f)
    def place(self):
        self.root.geometry(f"{CW}x{CH}+{int(self.x - OX)}+{int(self.y - H - OY)}")
    def tick(self):
        self.t += 1
        wa = work_area()
        plats = get_platforms(self.me)
        plats[0] = (wa.left, wa.bottom, wa.right)
        cx = self.x + W / 2
        walking = False
        self.update_fx()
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
        frame = 0
        if dancing:
            frame = (self.t // 4) % 2
        elif walking:
            frame = (self.t // 6) % 2
        self.draw(frame)
        self.place()
        if not self.dragging:
            self.set_click_through(not over)
        self.root.after(30, self.tick)
if __name__ == "__main__":
    Pet()