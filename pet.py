import math
import random
import time
import tkinter as tk
from tkinter import messagebox

from autostart import autostart_enabled, set_autostart
from golf import GolfFlag
from platforms import (
    get_monitors,
    get_platforms,
    set_click_through,
    user32,
    virtual_bounds,
)
from sprites import CH, CW, H, KEY, OX, OY, PATTERNS, S, W
from stats_window import StatsWindow
from storage import load_state, save_state
from ui import (
    ACCENT,
    GOLD,
    MUTED,
    TEXT,
    draw_grid,
    pet_grid,
    resource_path,
    rotate_grid,
    round_rect,
)

STAT_KEYS = (
    "pets", "throws", "feeds", "holes", "best_hole", "golf_strokes",
    "sleep", "uptime", "distance",
)
CONFETTI = ("#F2545B", "#F2C14E", "#8FD3C7", "#9B8CFF", "#DA7756", "#FFFFFF")


class Pet:
    def __init__(self):
        state = load_state()
        self.name = state["name"]
        self.stats = {key: state[key] for key in STAT_KEYS}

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
        self.menu.add_command(label="Desktop golf", command=self.toggle_golf)
        self.golf_index = self.menu.index("end")
        self.menu.add_command(label="Stats", command=self.open_stats)
        self.menu.add_separator()
        self.menu.add_command(label="Sleep / Wake", command=self.toggle_sleep)
        self.topmost = tk.BooleanVar(value=True)
        self.menu.add_checkbutton(
            label="Always on top", variable=self.topmost, command=self.apply_topmost
        )
        try:
            enabled = autostart_enabled()
        except OSError:
            enabled = False
        self.autostart = tk.BooleanVar(value=enabled)
        self.menu.add_checkbutton(
            label="Autostart", variable=self.autostart, command=self.toggle_autostart
        )
        self.menu.add_separator()
        self.menu.add_command(label="Exit", command=self.quit)

        self.monitors = get_monitors()
        bounds = virtual_bounds(self.monitors)
        self.x = max(float(bounds[0]), min(float(state["x"]), float(bounds[2] - W)))
        self.y = max(float(bounds[1] + H), min(float(state["y"]), float(bounds[3])))

        self.vx = self.vy = 0.0
        self.dir = 1
        self.on = None
        self.wall = None
        self.wall_cool = 0
        self.wall_dir = 1
        self.wall_idle = 0
        self.dragging = False
        self.aiming = False
        self.aim_start = None
        self.aim_now = None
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
        self.last_time = time.perf_counter()
        self.ride_sx = self.ride_sy = 0.0
        self.ride_vx = self.ride_vy = 0.0
        self.lean = 0.0
        self.alert_until = 0
        self.golf = None
        self.flag = None
        self.plats = {}
        self.edge_walls = {}
        self.plat_prev = {}
        self.plat_delta = {}
        self.plats_at = 0.0
        self.monitors_at = time.perf_counter()
        self.ignore = {self.me}
        self.refresh_platforms(force=True)

    def run(self):
        self.tick()
        self.root.mainloop()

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
        bonus = max(0, 12 - self.stats["best_hole"]) if self.stats["best_hole"] else 0
        xp = (
            self.stats["pets"] * 2
            + self.stats["throws"] * 5
            + self.stats["feeds"] * 4
            + self.stats["holes"] * 30
            + bonus * 4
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

    def body_rect(self, visual=True):
        rx = self.ride_sx if visual else 0.0
        ry = self.ride_sy if visual else 0.0
        if self.wall:
            return (self.x + rx, self.y + ry - W, self.x + rx + H, self.y + ry)
        return (self.x + rx, self.y + ry - H, self.x + rx + W, self.y + ry)

    def body_center_local(self):
        if self.wall:
            return OX + H / 2, OY + H - W / 2
        return OX + W / 2, OY + H / 2

    def head_local(self):
        if self.wall:
            y = OY + H - W / 2
            if self.wall["side"] == "right":
                return OX + H + 8, y
            return OX - 8, y
        return OX + W / 2 + 12, OY - 2

    def spawn(self, kind, n=1, x=None, y=None, up=1.0, spread=18):
        bx, by = self.body_center_local()
        if x is not None:
            bx = x
        if y is not None:
            by = y
        for _ in range(n):
            color = random.choice(CONFETTI) if kind == "confetti" else None
            self.fx.append({
                "kind": kind,
                "x": bx + random.uniform(-spread, spread),
                "y": by + random.uniform(-4, 4),
                "vx": random.uniform(-1.3, 1.3),
                "vy": -random.uniform(0.7, 2.0) * up,
                "life": random.randint(26, 48),
                "grav": 0.0 if kind == "wind" else 0.05,
                "color": color,
            })

    def spawn_at_head(self, kind, n=1, up=1.0):
        hx, hy = self.head_local()
        self.spawn(kind, n, x=hx, y=hy, up=up)

    def spawn_wind(self, dx, dy):
        bx, by = self.body_center_local()
        bw, bh = (H, W) if self.wall else (W, H)
        for _ in range(2):
            if abs(dx) >= abs(dy):
                side = -1 if dx > 0 else 1
                x = bx + side * (bw / 2 + 8)
                y = by + random.uniform(-bh / 2, bh / 2)
                vx = side * random.uniform(1.5, 3.5)
                vy = random.uniform(-0.4, 0.4)
            else:
                side = -1 if dy > 0 else 1
                x = bx + random.uniform(-bw / 2, bw / 2)
                y = by + side * (bh / 2 + 8)
                vx = random.uniform(-0.6, 0.6)
                vy = side * random.uniform(1.5, 3.0)
            self.fx.append({
                "kind": "wind", "x": x, "y": y, "vx": vx, "vy": vy,
                "life": random.randint(10, 18), "grav": 0.0, "color": None,
            })

    def update_fx(self):
        for f in self.fx:
            f["x"] += f["vx"]
            f["y"] += f["vy"]
            f["vy"] += f.get("grav", 0.05)
            f["life"] -= 1
        self.fx = [f for f in self.fx if f["life"] > 0]

    def pet_me(self):
        self.wake()
        self.stats["pets"] += 1
        self.last_pet_at = time.perf_counter()
        self.spawn_at_head("heart", 4)

    def start_dance(self, event=None):
        self.wake()
        if self.dragging or self.aiming or self.wall is not None or self.on is None:
            return
        self.dance_until = self.t + 110
        self.spawn_at_head("heart", 3)

    def feed(self):
        self.wake()
        if self.wall is not None or self.snack is not None:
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
            self.spawn_at_head("heart", 2)

    def launch(self):
        self.wake()
        if self.wall is not None:
            self.detach_wall(push=False)
        self.dance_until = 0
        self.on = None
        self.vx = random.uniform(-5, 5)
        self.vy = -random.uniform(17, 23)
        self.stats["throws"] += 1
        if self.golf is not None and not self.golf["holed"]:
            self.golf["strokes"] += 1
            self.golf["shot"] = True

    def toggle_sleep(self):
        if self.asleep:
            self.wake()
        elif self.on is not None or self.wall is not None:
            self.asleep = True
            self.dance_until = 0
            self.spawn_at_head("z", 2)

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
        set_click_through(self.me, on)

    def place(self):
        self.root.geometry(
            f"{CW}x{CH}+{int(self.x + self.ride_sx - OX)}"
            f"+{int(self.y + self.ride_sy - H - OY)}"
        )

    def quit(self):
        if self.flag is not None:
            self.ignore.discard(self.flag.hwnd)
            self.flag.destroy()
            self.flag = None
        self.save()
        self.root.destroy()

    def refresh_platforms(self, force=False):
        now = time.perf_counter()
        if not force and now - self.plats_at < 0.12:
            return
        self.plats_at = now
        if force or now - self.monitors_at > 2.0:
            self.monitors = get_monitors()
            self.monitors_at = now
        plats = get_platforms(self.ignore)
        for idx, (ml, mt, mr, mb) in enumerate(self.monitors):
            plats[("ground", idx)] = (ml, mb, mr, mb)
        bounds = virtual_bounds(self.monitors)
        self.edge_walls = {}
        for idx, (ml, mt, mr, mb) in enumerate(self.monitors):
            if ml <= bounds[0]:
                self.edge_walls[f"screen:{idx}:left"] = (ml, mt, ml, mb)
            if mr >= bounds[2]:
                self.edge_walls[f"screen:{idx}:right"] = (mr, mt, mr, mb)
        delta = {}
        for key, rect in plats.items():
            old = self.plat_prev.get(key)
            if old is not None:
                dx = rect[0] - old[0]
                dy = rect[1] - old[1]
                if dx or dy:
                    delta[key] = (dx, dy)
        self.plat_delta = delta
        self.plat_prev = plats
        self.plats = plats

    def update_ride(self):
        if self.on is not None:
            delta = self.plat_delta.pop(self.on, None)
            if delta:
                dx, dy = delta
                self.x += dx
                self.y += dy
                self.ride_sx -= dx
                self.ride_sy -= dy
                if abs(dx) > 5 or abs(dy) > 5:
                    self.spawn_wind(-dx, -dy)
        self.ride_vx += -self.ride_sx * 0.28
        self.ride_vy += -self.ride_sy * 0.28
        self.ride_vx *= 0.74
        self.ride_vy *= 0.74
        self.ride_sx += self.ride_vx
        self.ride_sy += self.ride_vy
        self.ride_sx = max(-36.0, min(36.0, self.ride_sx))
        self.ride_sy = max(-36.0, min(36.0, self.ride_sy))
        self.lean = max(-1.6, min(1.6, self.ride_vx * 0.14))

    def update_look(self):
        try:
            mx = self.root.winfo_pointerx()
            my = self.root.winfo_pointery()
        except tk.TclError:
            return
        x1, y1, x2, y2 = self.body_rect(visual=False)
        cx = (x1 + x2) / 2
        cy = (y1 + y2) / 2
        sx = 1 if mx > cx + 24 else (-1 if mx < cx - 24 else 0)
        sy = 1 if my > cy + 30 else (-1 if my < cy - 30 else 0)
        if self.wall is not None:
            if self.wall["side"] == "right":
                self.look, self.look_y = sy, -sx
            else:
                self.look, self.look_y = -sy, sx
        else:
            self.look, self.look_y = sx, sy

    def try_attach_wall(self, plats, prev_x):
        if self.on is not None or self.wall is not None or self.dragging:
            return False
        if self.wall_cool > 0 or self.golf is not None:
            return False
        bounds = virtual_bounds(self.monitors)
        surfaces = [(key, rect, False) for key, rect in plats.items()
                    if not isinstance(key, tuple)]
        surfaces += [(key, rect, True) for key, rect in self.edge_walls.items()]
        for key, rect, edge in surfaces:
            l, t, r, b = rect
            if b - t < W + 16:
                continue
            if self.y <= t + 8 or self.y - H >= b - 8:
                continue
            if edge:
                if self.vx < 0 and prev_x >= l - 1 and self.x <= l:
                    self.attach_wall(key, "right", rect, edge=True, px=l)
                    return True
                if self.vx > 0 and prev_x + W <= r + 1 and self.x + W >= r:
                    self.attach_wall(key, "left", rect, edge=True, px=r - H)
                    return True
                continue
            if self.vx > 0 and prev_x + W <= l + 1 and self.x + W >= l:
                if l - H < bounds[0]:
                    continue
                self.attach_wall(key, "left", rect)
                return True
            if self.vx < 0 and prev_x >= r - 1 and self.x <= r:
                if r + H > bounds[2]:
                    continue
                self.attach_wall(key, "right", rect)
                return True
        return False

    def attach_wall(self, hwnd, side, rect, edge=False, px=None):
        l, t, r, b = rect
        bounds = virtual_bounds(self.monitors)
        center = self.y - H / 2
        center = max(t + W / 2 + 2, bounds[1] + W / 2,
                     min(center, b - W / 2 - 2, bounds[3] - W / 2))
        if edge and px is not None:
            self.x = float(px)
        elif side == "left":
            self.x = l - H
        else:
            self.x = r
        self.y = center + W / 2
        self.on = None
        self.vx = self.vy = 0.0
        self.wall = {
            "hwnd": hwnd, "side": side, "prev_t": t, "prev_b": b,
            "edge": edge,
        }
        self.wall_dir = random.choice((-1, 1))
        self.wall_idle = 0
        self.wall_cool = 0
        self.ride_sx = self.ride_sy = 0.0
        self.ride_vx = self.ride_vy = 0.0
        self.lean = 0.0
        self.dance_until = 0

    def detach_wall(self, push):
        wall = self.wall
        if wall is None:
            return
        side = wall["side"]
        self.wall = None
        self.wall_cool = 18
        self.on = None
        self.vx = 0.0
        self.vy = 0.0
        self.ride_sx = self.ride_sy = 0.0
        self.ride_vx = self.ride_vy = 0.0
        if push:
            self.vx = 2.2 if side == "right" else -2.2

    def update_wall(self, plats, move=True):
        wall = self.wall
        if wall is None:
            return
        if wall.get("edge"):
            rect = self.edge_walls.get(wall["hwnd"])
        else:
            rect = plats.get(wall["hwnd"])
        if rect is None:
            self.detach_wall(push=False)
            self.alert_until = self.t + 18
            self.spawn_at_head("alert", 1)
            return
        l, t, r, b = rect
        dy = t - wall["prev_t"]
        if dy:
            self.y += dy
            self.ride_sy -= dy
        wall["prev_t"], wall["prev_b"] = t, b
        if wall.get("edge"):
            self.x = float(l) if wall["side"] == "right" else float(r - H)
        elif wall["side"] == "left":
            self.x = l - H
        else:
            self.x = r
        bounds = virtual_bounds(self.monitors)
        if not wall.get("edge") and (
                self.x < bounds[0] or self.x + H > bounds[2]
                or self.y > bounds[3] or self.y - W < bounds[1]):
            self.detach_wall(push=False)
            self.x = max(float(bounds[0]), min(self.x, float(bounds[2] - W)))
            self.y = max(float(bounds[1] + H), min(self.y, float(bounds[3])))
            return
        if move and self.wall_idle > 0:
            self.wall_idle -= 1
        elif move:
            self.y += self.wall_dir * 2.6
            if random.random() < 0.008:
                self.wall_idle = random.randint(15, 45)
            if random.random() < 0.012:
                self.wall_dir *= -1
        if self.y - W <= t + 1:
            self.detach_wall(push=True)
        elif self.y >= b - 1:
            self.detach_wall(push=True)

    def toggle_golf(self):
        if self.golf is not None:
            self.end_golf()
        else:
            self.start_golf()

    def start_golf(self):
        self.wake()
        if self.wall is not None:
            self.detach_wall(push=False)
        self.refresh_platforms(force=True)
        self.golf = {
            "hole": 1, "strokes": 0, "shot": False,
            "holed": False, "wait": 0, "target": None,
        }
        self.flag = GolfFlag(self)
        self.ignore.add(self.flag.hwnd)
        self.pick_hole()
        self.menu.entryconfigure(self.golf_index, label="End golf")
        self.root.lift()

    def end_golf(self):
        if self.flag is not None:
            self.ignore.discard(self.flag.hwnd)
            self.flag.destroy()
            self.flag = None
        self.golf = None
        self.aiming = False
        self.aim_start = self.aim_now = None
        self.menu.entryconfigure(self.golf_index, label="Desktop golf")
        self.save()

    def pick_hole(self):
        if self.golf is None:
            return
        cx = self.x + W / 2
        window_candidates = []
        ground_candidates = []
        for key, rect in self.plats.items():
            l, t, r, b = rect
            if isinstance(key, tuple):
                if r - l < 320:
                    continue
                fx = random.randint(int(l) + 90, int(r) - 90)
                fy = t - 8
                dist = abs(fx - cx) + abs(fy - self.y)
                if dist < 220:
                    continue
                ground_candidates.append((dist, key, fx, fy))
            else:
                if r - l < 240 or t < 130 or b - t < 160:
                    continue
                fx = random.randint(int(l) + 50, int(r) - 50)
                fy = t
                dist = abs(fx - cx) + abs(fy - self.y)
                if dist < 220:
                    continue
                window_candidates.append((dist, key, fx, fy))
        candidates = window_candidates
        if ground_candidates and (not window_candidates or random.random() < 0.3):
            candidates = ground_candidates
        if not candidates:
            grounds = [(k, v) for k, v in self.plats.items()
                       if isinstance(k, tuple) and v[2] - v[0] >= 320]
            if grounds:
                key, (l, t, r, b) = max(
                    grounds, key=lambda kv: abs((kv[1][0] + kv[1][2]) / 2 - cx)
                )
                candidates.append((0, key, int((l + r) / 2), t - 8))
        if not candidates:
            return
        candidates.sort(key=lambda c: c[0])
        dist, key, fx, fy = random.choice(candidates[:min(5, len(candidates))])
        off = fx - self.plats[key][0]
        self.golf["target"] = {
            "hwnd": key, "off": off, "fx": fx, "fy": fy,
            "ground": isinstance(key, tuple),
        }
        self.golf["shot"] = False
        self.golf["holed"] = False
        self.golf["wait"] = 0
        self.flag.set_target(fx, fy)

    def update_golf(self):
        if self.golf is None:
            return
        g = self.golf
        if g["wait"] > 0:
            g["wait"] -= 1
            if g["wait"] == 0:
                g["hole"] += 1
                g["strokes"] = 0
                self.pick_hole()
            return
        target = g["target"]
        if target is None:
            self.pick_hole()
            return
        rect = self.plats.get(target["hwnd"])
        if rect is None:
            self.pick_hole()
            return
        l, t, r, b = rect
        target["fx"] = l + target["off"]
        target["fy"] = (t - 8) if target.get("ground") else t
        if self.flag is not None:
            self.flag.set_target(target["fx"], target["fy"])
        if (g["shot"] and not self.aiming and self.on is not None
                and abs(self.vx) < 0.1 and abs(self.vy) < 0.1):
            g["shot"] = False
            if (self.on == target["hwnd"]
                    and abs((self.x + W / 2) - target["fx"]) <= 50):
                self.hole_in()

    def hole_in(self):
        g = self.golf
        if g is None or g["holed"]:
            return
        g["holed"] = True
        g["wait"] = 100
        strokes = g["strokes"]
        self.stats["holes"] += 1
        self.stats["golf_strokes"] += strokes
        if self.stats["best_hole"] == 0 or strokes < self.stats["best_hole"]:
            self.stats["best_hole"] = strokes
        self.save()
        self.spawn("confetti", 26, up=1.6, spread=60)
        self.spawn_at_head("heart", 6)
        self.dance_until = self.t + 70

    def aim_vector(self):
        if self.aim_start is None or self.aim_now is None:
            return 0.0, 0.0
        return (
            self.aim_now[0] - self.aim_start[0],
            self.aim_now[1] - self.aim_start[1],
        )

    def aim_power(self):
        dx, dy = self.aim_vector()
        return min(math.hypot(dx, dy), 220.0)

    def grab(self, e):
        if self.golf is not None:
            self.wake()
            if self.golf["shot"] or self.golf["holed"] or self.golf["wait"] > 0:
                return
            self.aiming = True
            self.aim_start = (e.x_root, e.y_root)
            self.aim_now = self.aim_start
            self.dance_until = 0
            return
        self.press = (e.x_root, e.y_root)
        self.motion = (e.x_root, e.y_root, time.time())
        self.tvx = self.tvy = 0.0
        self.moved = False
        self.dragging = True
        self.dance_until = 0
        self.vx = self.vy = 0.0
        self.wake()

    def drag(self, e):
        if self.aiming:
            self.aim_now = (e.x_root, e.y_root)
            return
        if not self.moved:
            if abs(e.x_root - self.press[0]) < 5 and abs(e.y_root - self.press[1]) < 5:
                return
            self.moved = True
            self.on = None
            if self.wall is not None:
                self.wall = None
                self.wall_cool = 10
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
        if self.aiming:
            self.aiming = False
            dx, dy = self.aim_vector()
            power = math.hypot(dx, dy)
            self.aim_start = self.aim_now = None
            if power < 12:
                return
            power = min(power, 220.0)
            ux, uy = dx / math.hypot(dx, dy), dy / math.hypot(dx, dy)
            speed = power * 0.26
            self.vx = ux * speed
            self.vy = uy * speed
            self.on = None
            self.wall = None
            self.dance_until = 0
            self.golf["strokes"] += 1
            self.golf["shot"] = True
            self.golf["holed"] = False
            self.stats["throws"] += 1
            return
        self.dragging = False
        if not self.moved:
            self.wake()
            return
        self.on = None
        self.wall = None
        self.vx, self.vy = self.tvx, self.tvy
        if abs(self.vx) + abs(self.vy) > 1.5:
            self.stats["throws"] += 1

    def draw_pattern(self, kind, x, y, color=None):
        pat, base, p = PATTERNS[kind]
        if color is None:
            color = base
        x0 = x - len(pat[0]) * p / 2
        y0 = y - len(pat) * p / 2
        for j, row in enumerate(pat):
            for i, ch in enumerate(row):
                if ch == "1":
                    self.cv.create_rectangle(
                        x0 + i * p, y0 + j * p,
                        x0 + (i + 1) * p, y0 + (j + 1) * p,
                        fill=color, outline="",
                    )

    def draw_fx(self, f):
        self.draw_pattern(f["kind"], f["x"], f["y"], f.get("color"))

    def draw_arms(self, ox, oy, phase):
        up = (1, 2)
        down = (3, 4)
        left = up if phase == 0 else down
        right = down if phase == 0 else up
        for col, rows in ((0, left), (11, right)):
            for j in rows:
                sh = int(round(self.lean * (j - 3.5))) if self.lean else 0
                self.cv.create_rectangle(
                    ox + (col + sh) * S, oy + j * S,
                    ox + (col + sh + 1) * S, oy + (j + 1) * S,
                    fill="#DA7756", outline="",
                )

    def draw(self, frame, dancing=False):
        cv = self.cv
        cv.delete("all")
        hop = -abs((self.t // 4) % 6 - 3) * 2 if dancing else 0
        ox, oy = OX, OY + hop
        grid = pet_grid(frame, self.look, self.look_y, self.asleep)
        skip = {(0, 2), (0, 3), (11, 2), (11, 3)} if dancing else set()
        draw_grid(cv, grid, ox, oy, S, skip=skip, shear=self.lean)
        if dancing:
            self.draw_arms(ox, oy, (self.t // 5) % 2)
        if self.snack is not None:
            x, y = self.snack["x"], self.snack["y"]
            cv.create_rectangle(x - 9, y - 9, x + 9, y + 9, fill="#C98A4B", outline="")
            cv.create_rectangle(x - 5, y - 5, x - 2, y - 2, fill="#5A3A1E", outline="")
            cv.create_rectangle(x + 2, y + 2, x + 5, y + 5, fill="#5A3A1E", outline="")
        for f in self.fx:
            self.draw_fx(f)
        if self.t < self.alert_until:
            hx, hy = self.head_local()
            self.draw_pattern("alert", hx, hy - 16)
        if self.golf is not None:
            self.draw_golf_hud()

    def draw_wall(self, frame):
        cv = self.cv
        cv.delete("all")
        grid = pet_grid(frame, self.look, self.look_y, self.asleep)
        rotated = rotate_grid(grid, self.wall["side"] == "right")
        draw_grid(cv, rotated, OX, OY + H - W, S)
        for f in self.fx:
            self.draw_fx(f)
        if self.t < self.alert_until:
            hx, hy = self.head_local()
            self.draw_pattern("alert", hx, hy - 16)

    def draw_golf_hud(self):
        cv = self.cv
        g = self.golf
        round_rect(cv, 40, 6, CW - 40, 64, 10, "#12121b")
        cv.create_text(CW / 2, 13, text=f"HOLE {g['hole']}", fill=GOLD,
                       font=("Segoe UI", 9, "bold"), anchor="n")
        cv.create_text(CW / 2, 29, text=f"STROKES {g['strokes']}", fill=TEXT,
                       font=("Segoe UI", 9, "bold"), anchor="n")
        target = g["target"]
        if g["holed"]:
            cv.create_text(CW / 2, 45, text="IN!", fill=GOLD,
                           font=("Segoe UI", 9, "bold"), anchor="n")
        elif target is not None:
            dist = math.hypot((self.x + W / 2) - target["fx"], self.y - target["fy"])
            cv.create_text(CW / 2, 45, text=f"{int(dist)} px", fill=MUTED,
                           font=("Segoe UI", 8), anchor="n")
        if self.aiming:
            power = self.aim_power()
            round_rect(cv, 52, 70, CW - 52, 80, 5, "#2b2b3d")
            width = int((CW - 104) * min(power / 220.0, 1.0))
            if width > 2:
                round_rect(cv, 52, 70, 52 + width, 80, 5, ACCENT)
            ax, ay = self.body_center_local()
            dx, dy = self.aim_vector()
            length = math.hypot(dx, dy)
            if length > 1:
                ux, uy = dx / length, dy / length
                reach = 28 + min(length, 220) * 0.35
                cv.create_line(ax, ay, ax + ux * reach, ay + uy * reach,
                               fill=ACCENT, width=2, dash=(4, 4), arrow="last")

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
        if self.wall_cool > 0:
            self.wall_cool -= 1

        self.refresh_platforms()
        self.update_fx()
        self.update_snack()
        self.update_ride()
        if self.golf is not None:
            self.update_golf()
        self.update_look()

        body = self.body_rect()
        try:
            mx, my = self.root.winfo_pointerx(), self.root.winfo_pointery()
        except tk.TclError:
            mx = my = -9999
        over = body[0] - 8 <= mx <= body[2] + 8 and body[1] - 8 <= my <= body[3] + 4
        if over and self.asleep:
            self.wake()
        if (not self.dragging and not self.aiming and not self.asleep
                and (self.on is not None or self.wall is not None)
                and self.golf is None
                and self.t - self.last_action > self.sleep_after):
            self.asleep = True
            self.spawn_at_head("z", 2)
        if over and not self.dragging and not self.asleep and not self.aiming:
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
            if self.wall is not None:
                self.update_wall(self.plats, move=False)
                if self.wall is None:
                    self.wake()
            elif self.on is not None:
                if self.on in self.plats:
                    self.y = self.plats[self.on][1]
                else:
                    self.on = None
                    self.wake()
                    self.alert_until = self.t + 18
                    self.spawn_at_head("alert", 1)
            else:
                self.wake()
            if self.asleep:
                if self.t % 24 == 0:
                    hx, hy = self.head_local()
                    self.spawn("z", 1, x=hx + 6, y=hy, up=0.5, spread=4)
                if self.wall is not None:
                    self.draw_wall(0)
                else:
                    self.draw(0)
                self.place()
                self.set_click_through(not (over or self.dragging or self.aiming))
                self.root.after(30, self.tick)
                return

        if self.wall is not None:
            self.update_wall(self.plats, move=True)
            if self.wall is not None:
                frame = (self.t // 6) % 2 if self.wall_idle == 0 else 0
                self.draw_wall(frame)
                self.place()
                self.set_click_through(not (over or self.dragging or self.aiming))
                self.root.after(30, self.tick)
                return

        walking = False
        dancing = self.t < self.dance_until and self.on is not None
        if not self.dragging and not self.aiming:
            if dancing:
                if self.on in self.plats:
                    self.y = self.plats[self.on][1]
                else:
                    self.on = None
                    self.dance_until = 0
                    dancing = False
                if self.t % 16 == 0:
                    self.spawn_at_head("heart", 1)
            elif self.on is not None and self.on in self.plats:
                l, t, r, b = self.plats[self.on]
                self.y = t
                if self.golf is None:
                    if self.idle > 0:
                        self.idle -= 1
                    else:
                        walking = True
                        self.x += self.dir * 3
                        self.stats["distance"] += 3
                        cx = self.x + W / 2
                        if (self.dir > 0 and cx > r - 6) or (self.dir < 0 and cx < l + 6):
                            if random.random() < 0.3:
                                self.on = None
                                self.vx = self.dir * 2
                                self.vy = 0.0
                            else:
                                self.dir *= -1
                        elif random.random() < 0.015:
                            self.on = None
                            self.vx = self.dir * 4
                            self.vy = -random.choice((12, 18))
                        elif random.random() < 0.01:
                            self.idle = random.randint(30, 90)
                        elif random.random() < 0.01:
                            self.dir *= -1
            else:
                self.on = None

            if self.on is None and not dancing:
                prev_x, prev_y = self.x, self.y
                self.vy += 1.2
                self.y += self.vy
                self.x += self.vx
                attached = False
                if self.golf is None:
                    attached = self.try_attach_wall(self.plats, prev_x)
                if not attached:
                    cx = self.x + W / 2
                    if self.vy > 0:
                        for key, (l, t, r, b) in self.plats.items():
                            if l <= cx <= r and prev_y <= t <= self.y:
                                self.on, self.y = key, t
                                self.vx = self.vy = 0.0
                                self.spawn("dust", 4, y=OY + H, up=0.5, spread=26)
                                break
                    bounds = virtual_bounds(self.monitors)
                    if self.y - H < bounds[1] and self.vy < 0:
                        self.y = float(bounds[1] + H)
                        self.vy = 0.0
                    if self.x < bounds[0]:
                        self.x, self.vx = float(bounds[0]), abs(self.vx) * 0.6
                    elif self.x > bounds[2] - W:
                        self.x, self.vx = float(bounds[2] - W), -abs(self.vx) * 0.6
                    if self.y > bounds[3] + 120:
                        self.y = float(bounds[3])
                        self.on = ("ground", 0)
                        self.vx = self.vy = 0.0

        if self.wall is not None:
            frame = (self.t // 6) % 2 if self.wall_idle == 0 else 0
            self.draw_wall(frame)
            self.place()
            self.set_click_through(not (over or self.dragging or self.aiming))
            self.root.after(30, self.tick)
            return

        frame = (self.t // 6) % 2 if walking and not dancing else 0
        self.draw(frame, dancing)
        self.place()
        if not self.dragging and not self.aiming:
            self.set_click_through(not over)
        self.root.after(30, self.tick)


if __name__ == "__main__":
    import sys

    pet = Pet()
    if "--smoke" in sys.argv:
        pet.root.after(300, pet.toggle_golf)
        pet.root.after(1200, pet.toggle_golf)
        pet.root.after(1700, pet.quit)
    pet.run()
