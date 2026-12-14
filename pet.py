import math
import queue
import random
import threading
import time
import tkinter as tk
from tkinter import messagebox

import sprites
import updates as update_mod
from achievements import ACHIEVEMENTS
from achievements_window import AchievementsWindow
from autostart import autostart_enabled, set_autostart, sync_autostart
from cosmetics import GLASSES, HATS, draw_accessories
from i18n import LANGUAGES, set_language, t
from log import install_tk_handler, log_exception
from looks_window import LooksWindow
from platforms import (
    acquire_single_instance,
    get_monitors,
    get_platforms,
    set_click_through,
    user32,
    virtual_bounds,
)
from seasons import SeasonOverlay, resolve
from sprites import KEY, PATTERNS, SIZES
from stats_window import StatsWindow
from storage import load_state, save_state
from ui import (
    ACCENT,
    BORDER,
    FAINT,
    GOLD,
    PANEL,
    TEXT,
    draw_grid,
    pet_grid,
    resource_path,
    rotate_grid,
    round_rect,
)
from whats_new import WhatsNewWindow

STAT_KEYS = (
    "pets", "throws", "feeds", "dances", "walls", "rides", "renames", "dress",
    "sleep", "uptime", "distance", "games", "games_fishing", "games_hopper",
    "games_golf", "best_fishing", "best_hopper", "best_golf", "fish_caught",
    "cookies", "holes",
)
CONFETTI = ("#F2545B", "#F2C14E", "#8FD3C7", "#9B8CFF", "#DA7756", "#FFFFFF")
SAVE_EVERY = 120.0
RIDE_MAX = 8.0
VERSION = "1.3.5-beta"

S = W = H = CW = CH = OX = OY = 0


def sync_sprite_size():
    """Copy the current sprite metrics into this module's globals."""
    global S, W, H, CW, CH, OX, OY
    S, W, H, CW, CH, OX, OY = (
        sprites.S, sprites.W, sprites.H,
        sprites.CW, sprites.CH, sprites.OX, sprites.OY,
    )


sync_sprite_size()


class Pet:
    def __init__(self):
        state = load_state()
        sprites.set_size(state["size"])
        sync_sprite_size()
        self.language = state["language"]
        set_language(self.language)
        self.name = state["name"]
        self.stats = {key: state[key] for key in STAT_KEYS}
        self.achievements = dict(state["achievements"])
        self.size_code = state["size"]
        self.hat = state["hat"] if state["hat"] in {item["id"] for item in HATS} else ""
        self.glasses = (
            state["glasses"]
            if state["glasses"] in {item["id"] for item in GLASSES}
            else ""
        )
        self.streak = int(state["streak"])
        self.streak_day = state["streak_day"]
        self.update_streak()

        self.root = r = tk.Tk()
        r.overrideredirect(True)
        r.attributes("-transparentcolor", KEY)
        r.config(bg=KEY)
        install_tk_handler(r)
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

        self.topmost = tk.BooleanVar(value=bool(state["topmost"]))
        r.attributes("-topmost", self.topmost.get())
        try:
            enabled = autostart_enabled()
        except OSError:
            enabled = False
        self.autostart = tk.BooleanVar(value=enabled)
        self.language_var = tk.StringVar(value=self.language)
        self.size_var = tk.StringVar(value=self.size_code)
        self.season_var = tk.StringVar(value=state["season"])
        self.updates_var = tk.BooleanVar(value=bool(state["updates"]))
        self.last_version = state["last_version"]
        self.smoke = False
        self.update_version = ""
        self.update_url = ""
        self.update_checking = False
        self.update_checked = False
        self.update_results = queue.Queue()
        self.menu = None
        self.build_menu()
        try:
            sync_autostart()
        except OSError:
            pass

        self.monitors = get_monitors()
        bounds = virtual_bounds(self.monitors)
        self.x = max(float(bounds[0]), min(float(state["x"]), float(bounds[2] - W)))
        self.y = max(float(bounds[1] + H), min(float(state["y"]), float(bounds[3])))

        self.vx = self.vy = 0.0
        self.k = 1.0
        self.dir = 1
        self.on = None
        self.wall = None
        self.wall_cool = 0
        self.wall_dir = 1
        self.wall_idle = 0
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
        self.achievements_win = None
        self.looks_win = None
        self.news_win = None
        self.season_overlay = None
        self.game = None
        self.last_time = time.perf_counter()
        self.ride_sx = self.ride_sy = 0.0
        self.ride_vx = self.ride_vy = 0.0
        self.ride_last_at = 0.0
        self.alert_until = 0
        self.plats = {}
        self.edge_walls = {}
        self.plat_prev = {}
        self.plat_delta = {}
        self.plats_at = 0.0
        self.monitors_at = time.perf_counter()
        self.ignore = {self.me}
        self.pet_sig = None
        self.toast = None
        self.toast_queue = []
        self.next_save = time.perf_counter() + SAVE_EVERY
        self.alive = True
        self.refresh_platforms(force=True)
        self.root.after(2500, self.startup_tasks)

    # ------------------------------------------------------------------ setup

    def startup_tasks(self):
        if not self.alive:
            return
        if self.season_var.get() != "off":
            self.apply_season()
        if self.updates_var.get():
            self.check_updates(False)
        if self.last_version and self.last_version != VERSION:
            self.show_whats_new()
        self.last_version = VERSION

    def update_streak(self):
        today = time.strftime("%Y-%m-%d")
        if self.streak_day == today:
            return
        yesterday = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
        self.streak = self.streak + 1 if self.streak_day == yesterday else 1
        self.streak_day = today

    def build_menu(self):
        if self.menu is not None:
            try:
                self.menu.destroy()
            except tk.TclError:
                pass
        menu = tk.Menu(
            self.root, tearoff=0, bg=PANEL, fg=TEXT,
            activebackground=ACCENT, activeforeground="#ffffff",
            disabledforeground=FAINT, bd=0, relief="flat",
            activeborderwidth=0, selectcolor=ACCENT,
            font=("Segoe UI", 9),
        )

        def submenu():
            return tk.Menu(
                menu, tearoff=0, bg=PANEL, fg=TEXT,
                activebackground=ACCENT, activeforeground="#ffffff",
                disabledforeground=FAINT, bd=0, relief="flat",
                activeborderwidth=0, selectcolor=ACCENT,
                font=("Segoe UI", 9),
            )
        menu.add_command(label=t("menu.feed"), command=self.feed)
        menu.add_command(label=t("menu.dance"), command=self.start_dance)
        menu.add_command(label=t("menu.throw"), command=self.launch)
        menu.add_command(label=t("menu.stats"), command=self.open_stats)
        menu.add_command(label=t("menu.achievements"), command=self.open_achievements)
        menu.add_command(label=t("menu.looks"), command=self.open_looks)
        arcade = submenu()
        arcade.add_command(label=t("menu.game_fishing"),
                           command=lambda: self.start_game("fishing"))
        arcade.add_command(label=t("menu.game_hopper"),
                           command=lambda: self.start_game("hopper"))
        arcade.add_command(label=t("menu.game_golf"),
                           command=lambda: self.start_game("golf"))
        menu.add_cascade(label=t("menu.arcade"), menu=arcade)
        menu.add_separator()
        menu.add_command(label=t("menu.sleep"), command=self.toggle_sleep)
        menu.add_checkbutton(
            label=t("menu.topmost"), variable=self.topmost, command=self.apply_topmost
        )
        menu.add_checkbutton(
            label=t("menu.autostart"), variable=self.autostart,
            command=self.toggle_autostart,
        )
        size = submenu()
        for code, key in (("s", "menu.size_s"), ("m", "menu.size_m"),
                          ("l", "menu.size_l")):
            size.add_radiobutton(
                label=t(key), value=code, variable=self.size_var,
                command=self.change_size,
            )
        menu.add_cascade(label=t("menu.size"), menu=size)
        season = submenu()
        for code, key in (
            ("off", "menu.season_off"), ("auto", "menu.season_auto"),
            ("winter", "menu.season_winter"), ("spring", "menu.season_spring"),
            ("summer", "menu.season_summer"), ("autumn", "menu.season_autumn"),
        ):
            season.add_radiobutton(
                label=t(key), value=code, variable=self.season_var,
                command=self.change_season,
            )
        menu.add_cascade(label=t("menu.seasons"), menu=season)
        menu.add_separator()
        menu.add_command(label=t("menu.whats_new"), command=self.show_whats_new)
        menu.add_checkbutton(
            label=t("menu.update_notify"), variable=self.updates_var,
            command=self.toggle_updates,
        )
        menu.add_command(label=t("menu.check_updates"),
                         command=lambda: self.check_updates(True))
        if self.update_version:
            menu.add_command(
                label=t("menu.update_ready", version=self.update_version),
                command=self.open_release,
            )
        menu.add_separator()
        lang = submenu()
        for code, label in LANGUAGES:
            lang.add_radiobutton(
                label=label, value=code, variable=self.language_var,
                command=self.change_language,
            )
        menu.add_cascade(label=t("menu.language"), menu=lang)
        menu.add_separator()
        menu.add_command(label=t("menu.exit"), command=self.quit)
        self.menu = menu

    def change_language(self):
        code = self.language_var.get()
        if code == self.language:
            return
        self.language = code
        set_language(code)
        self.save()
        self.close_info_windows()
        self.root.after(20, self.rebuild_menu_safe)

    def rebuild_menu_safe(self):
        try:
            if self.alive:
                self.build_menu()
        except tk.TclError:
            pass

    def close_info_windows(self):
        for win in (self.stats_win, self.achievements_win, self.looks_win,
                    self.news_win):
            if win is not None:
                try:
                    win.destroy()
                except tk.TclError:
                    pass

    def run(self):
        self.tick()
        self.root.mainloop()

    def save(self):
        data = dict(self.stats)
        data["name"] = self.name
        data["language"] = self.language
        data["topmost"] = bool(self.topmost.get())
        data["size"] = self.size_code
        data["season"] = self.season_var.get()
        data["hat"] = self.hat
        data["glasses"] = self.glasses
        data["updates"] = bool(self.updates_var.get())
        data["last_version"] = self.last_version
        data["streak"] = self.streak
        data["streak_day"] = self.streak_day
        data["achievements"] = dict(self.achievements)
        data["x"] = self.x
        data["y"] = self.y
        save_state(data)

    def rename(self, name):
        name = name.strip()[:24]
        if not name or name == self.name:
            return
        self.name = name
        self.stats["renames"] += 1
        self.save()

    def level_info(self):
        xp = (
            self.stats["pets"] * 2
            + self.stats["throws"] * 5
            + self.stats["feeds"] * 4
            + self.stats["dances"] * 3
            + self.stats["walls"] * 6
            + self.stats["rides"] * 4
            + self.stats["renames"] * 5
            + self.stats["games"] * 8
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
            "streak": self.streak,
            "achievements": dict(self.achievements),
            **self.stats,
        }

    # ------------------------------------------------------------- geometry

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

    def monitor_index(self, cx):
        best = None
        for idx, (ml, mt, mr, mb) in enumerate(self.monitors):
            if ml <= cx <= mr:
                return idx
            distance = min(abs(cx - ml), abs(cx - mr))
            if best is None or distance < best[0]:
                best = (distance, idx)
        return best[1] if best else 0

    # ------------------------------------------------------------- effects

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
        k = self.k
        for f in self.fx:
            f["x"] += f["vx"] * k
            f["y"] += f["vy"] * k
            f["vy"] += f.get("grav", 0.05) * k
            f["life"] -= 1
        self.fx = [f for f in self.fx if f["life"] > 0]

    # ------------------------------------------------------------ behaviour

    def wake(self):
        self.last_action = self.t
        self.asleep = False

    def pet_me(self):
        self.wake()
        self.stats["pets"] += 1
        self.last_pet_at = time.perf_counter()
        self.spawn_at_head("heart", 4)

    def start_dance(self, event=None):
        self.wake()
        if self.dragging or self.wall is not None or self.on is None:
            return
        self.dance_until = self.t + 110
        self.stats["dances"] += 1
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
        snack["vy"] = min(snack["vy"] + 1.2 * self.k, 16)
        snack["y"] += snack["vy"] * self.k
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

    def toggle_sleep(self):
        if self.asleep:
            self.wake()
        elif self.on is not None or self.wall is not None:
            self.asleep = True
            self.dance_until = 0
            self.spawn_at_head("z", 2)

    def apply_topmost(self):
        self.root.attributes("-topmost", self.topmost.get())
        self.save()

    def toggle_autostart(self):
        try:
            set_autostart(self.autostart.get())
        except OSError as error:
            self.autostart.set(not self.autostart.get())
            messagebox.showerror(
                t("autostart.error_title"),
                t("autostart.error_body", error=error),
            )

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

    def open_achievements(self):
        self.wake()
        try:
            if (self.achievements_win is not None
                    and self.achievements_win.winfo_exists()):
                self.achievements_win.deiconify()
                self.achievements_win.lift()
                self.achievements_win.focus_force()
                return
        except tk.TclError:
            pass
        self.achievements_win = AchievementsWindow(self)

    def open_looks(self):
        self.wake()
        try:
            if self.looks_win is not None and self.looks_win.winfo_exists():
                self.looks_win.deiconify()
                self.looks_win.lift()
                self.looks_win.focus_force()
                return
        except tk.TclError:
            pass
        self.looks_win = LooksWindow(self)

    # ---------------------------------------------------------------- arcade

    def start_game(self, kind):
        self.wake()
        if self.game is not None:
            self.game.close()
            return
        if self.wall is not None:
            self.detach_wall(push=False)
        self.refresh_platforms(force=True)
        try:
            if kind == "fishing":
                from games.fishing import FishingGame as Game
            elif kind == "hopper":
                from games.hopper import HopperGame as Game
            else:
                from games.golf import GolfGame as Game
            self.root.withdraw()
            self.game = Game(self)
        except Exception:
            from log import log_exception

            log_exception()
            try:
                self.root.deiconify()
            except tk.TclError:
                pass
            self.game = None

    def stop_smoke_game(self):
        if self.game is not None:
            self.game.close()

    def game_finished(self, game):
        if self.game is not game:
            return
        self.game = None
        try:
            self.root.deiconify()
            self.root.lift()
            if self.topmost.get():
                self.root.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.refresh_platforms(force=True)
        self.check_achievements()

    def arcade_result(self, game, score=0, counts=None, best=None, lower=False):
        if self.smoke:
            return
        self.stats["games"] += 1
        key = f"games_{game}"
        self.stats[key] = self.stats.get(key, 0) + 1
        for name, inc in (counts or {}).items():
            if name in self.stats:
                self.stats[name] = max(0, int(self.stats[name]) + int(inc))
        if best is not None:
            best_key = f"best_{game}"
            current = int(self.stats.get(best_key, 0))
            if current <= 0 or (best < current if lower else best > current):
                self.stats[best_key] = int(best)
        self.save()

    # ------------------------------------------------------------- appearance

    def change_size(self):
        code = self.size_var.get()
        if code not in SIZES or code == self.size_code:
            return
        self.size_code = code
        sprites.set_size(code)
        sync_sprite_size()
        if self.wall is not None:
            self.detach_wall(push=False)
        self.cv.config(width=CW, height=CH)
        self.pet_sig = None
        if self.on is not None and self.on in self.plats:
            self.y = self.plats[self.on][1]
        bounds = virtual_bounds(self.monitors)
        self.x = max(float(bounds[0]), min(self.x, float(bounds[2] - W)))
        self.y = max(float(bounds[1] + H), min(self.y, float(bounds[3])))
        self.save()
        self.place()

    def change_season(self):
        self.apply_season()
        self.save()

    def apply_season(self):
        if self.season_overlay is not None:
            self.ignore.discard(self.season_overlay.hwnd)
            self.season_overlay.close()
            self.season_overlay = None
        season = resolve(self.season_var.get())
        if season is None:
            return
        try:
            self.season_overlay = SeasonOverlay(self.root, season)
        except tk.TclError:
            self.season_overlay = None
            return
        self.ignore.add(self.season_overlay.hwnd)

    # ---------------------------------------------------------------- updates

    def toggle_updates(self):
        self.save()
        if self.updates_var.get() and not self.update_checked:
            self.check_updates(False)

    def check_updates(self, manual=False):
        if self.update_checking:
            return
        self.update_checking = True
        self.update_checked = True
        threading.Thread(target=self._fetch_update, args=(manual,),
                         daemon=True).start()

    def _fetch_update(self, manual):
        try:
            version, url = update_mod.fetch_latest()
        except Exception:
            version, url = "", ""
        self.update_results.put((version, url, manual))

    def poll_updates(self):
        while True:
            try:
                version, url, manual = self.update_results.get_nowait()
            except queue.Empty:
                return
            self.finish_update(version, url, manual)

    def finish_update(self, version, url, manual):
        self.update_checking = False
        if version and update_mod.is_newer(version, VERSION):
            self.update_version = version
            self.update_url = url or update_mod.RELEASES_PAGE
            self.build_menu()
            if manual:
                messagebox.showinfo(
                    t("updates.title"),
                    t("updates.available", version=version),
                )
            else:
                self.toast_queue.append(t("updates.toast", version=version))
            self.save()
        elif manual:
            if version:
                messagebox.showinfo(t("updates.title"), t("updates.latest"))
            else:
                messagebox.showwarning(t("updates.title"), t("updates.error"))

    def open_release(self):
        update_mod.open_url(self.update_url or update_mod.RELEASES_PAGE)

    def show_whats_new(self):
        try:
            if self.news_win is not None and self.news_win.winfo_exists():
                self.news_win.deiconify()
                self.news_win.lift()
                self.news_win.focus_force()
                return
        except tk.TclError:
            pass
        self.news_win = WhatsNewWindow(self, self.update_version or VERSION)
        self.news_win.bind("<Destroy>", self.on_news_destroy, add="+")

    def on_news_destroy(self, event):
        if event.widget is self.news_win:
            self.news_win = None

    def check_achievements(self):
        unlocked = False
        for ach in ACHIEVEMENTS:
            aid = ach["id"]
            if aid in self.achievements:
                continue
            try:
                value = ach["value"](self)
            except (KeyError, TypeError, ValueError):
                continue
            if value >= ach["target"]:
                self.achievements[aid] = time.strftime("%Y-%m-%d")
                self.toast_queue.append(t(f"ach.{aid}.name"))
                unlocked = True
        if unlocked:
            self.save()
            self.spawn("confetti", 16, up=1.4, spread=40)

    def update_toast(self):
        if self.toast is not None and self.t >= self.toast["until"]:
            self.toast = None
        if self.toast is None and self.toast_queue:
            self.toast = {"text": self.toast_queue.pop(0), "until": self.t + 140}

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
        if self.game is not None:
            self.game.close()
            self.game = None
        self.alive = False
        self.save()
        if self.season_overlay is not None:
            self.season_overlay.close()
            self.season_overlay = None
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    # ------------------------------------------------------------- platforms

    def refresh_platforms(self, force=False):
        now = time.perf_counter()
        interval = 0.5 if self.asleep else 0.12
        if not force and now - self.plats_at < interval:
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
        k = self.k
        if self.on is not None:
            delta = self.plat_delta.pop(self.on, None)
            if delta:
                dx, dy = delta
                self.x += dx
                self.y += dy
                self.ride_sx -= dx
                self.ride_sy -= dy
                if abs(dx) + abs(dy) >= 1:
                    now = time.perf_counter()
                    if now - self.ride_last_at > 2.0:
                        self.stats["rides"] += 1
                        self.ride_last_at = now
                if abs(dx) > 5 or abs(dy) > 5:
                    self.spawn_wind(dx, dy)
        self.ride_vx += -self.ride_sx * 0.28 * k
        self.ride_vy += -self.ride_sy * 0.28 * k
        damping = 0.74 ** k
        self.ride_vx *= damping
        self.ride_vy *= damping
        self.ride_sx += self.ride_vx * k
        self.ride_sy += self.ride_vy * k
        self.ride_sx = max(-RIDE_MAX, min(RIDE_MAX, self.ride_sx))
        self.ride_sy = max(-RIDE_MAX, min(RIDE_MAX, self.ride_sy))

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
        if self.wall_cool > 0:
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
        self.dance_until = 0
        self.stats["walls"] += 1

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
            self.y += self.wall_dir * 2.6 * self.k
            if random.random() < 0.008:
                self.wall_idle = random.randint(15, 45)
            if random.random() < 0.012:
                self.wall_dir *= -1
        if self.y - W <= t + 1:
            self.detach_wall(push=True)
        elif self.y >= b - 1:
            self.detach_wall(push=True)

    # ------------------------------------------------------------- drawing

    def draw_pattern(self, kind, x, y, color=None, tags=()):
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
                        fill=color, outline="", tags=tags,
                    )

    def draw_fx(self, f):
        self.draw_pattern(f["kind"], f["x"], f["y"], f.get("color"), tags=("fx",))

    def draw_arms(self, ox, oy, phase, tags=()):
        up = (1, 2)
        down = (3, 4)
        left = up if phase == 0 else down
        right = down if phase == 0 else up
        for col, rows in ((0, left), (11, right)):
            for j in rows:
                self.cv.create_rectangle(
                    ox + col * S, oy + j * S,
                    ox + (col + 1) * S, oy + (j + 1) * S,
                    fill="#DA7756", outline="", tags=tags,
                )

    def draw(self, frame, dancing=False):
        cv = self.cv
        hop = -abs((self.t // 4) % 6 - 3) * 2 if dancing else 0
        ox, oy = OX, OY + hop
        arm_phase = (self.t // 5) % 2 if dancing else 0
        sig = ("ground", frame, self.look, self.look_y, self.asleep, dancing,
               hop, arm_phase, self.hat, self.glasses, S)
        if sig != self.pet_sig:
            cv.delete("pet")
            grid = pet_grid(frame, self.look, self.look_y, self.asleep)
            skip = {(0, 2), (0, 3), (11, 2), (11, 3)} if dancing else set()
            draw_grid(cv, grid, ox, oy, S, skip=skip, tags=("pet",))
            if dancing:
                self.draw_arms(ox, oy, arm_phase, tags=("pet",))
            draw_accessories(cv, self.hat, self.glasses, ox, oy, S,
                             self.look, self.look_y, tags=("pet",))
            self.pet_sig = sig
            cv.tag_lower("pet")
        cv.delete("snack")
        if self.snack is not None:
            x, y = self.snack["x"], self.snack["y"]
            cv.create_rectangle(x - 9, y - 9, x + 9, y + 9, fill="#C98A4B",
                                outline="", tags=("snack",))
            cv.create_rectangle(x - 5, y - 5, x - 2, y - 2, fill="#5A3A1E",
                                outline="", tags=("snack",))
            cv.create_rectangle(x + 2, y + 2, x + 5, y + 5, fill="#5A3A1E",
                                outline="", tags=("snack",))
        cv.delete("fx")
        for f in self.fx:
            self.draw_fx(f)
        cv.delete("alert")
        if self.t < self.alert_until:
            hx, hy = self.head_local()
            self.draw_pattern("alert", hx, hy - 16, tags=("alert",))
        self.draw_toast()

    def draw_wall(self, frame):
        cv = self.cv
        side = self.wall["side"] if self.wall else None
        sig = ("wall", frame, self.look, self.look_y, self.asleep, side,
               self.hat, self.glasses, S)
        grid = pet_grid(frame, self.look, self.look_y, self.asleep)
        rotated = rotate_grid(grid, side == "right")
        if sig != self.pet_sig:
            cv.delete("pet")
            draw_grid(cv, rotated, OX, OY + H - W, S, tags=("pet",))
            draw_accessories(cv, self.hat, self.glasses, OX, OY + H - W, S,
                             self.look, self.look_y, tags=("pet",),
                             clockwise=side == "right")
            self.pet_sig = sig
            cv.tag_lower("pet")
        cv.delete("snack")
        cv.delete("fx")
        for f in self.fx:
            self.draw_fx(f)
        cv.delete("alert")
        if self.t < self.alert_until:
            hx, hy = self.head_local()
            self.draw_pattern("alert", hx, hy - 16, tags=("alert",))
        self.draw_toast()

    def draw_toast(self):
        cv = self.cv
        cv.delete("toast")
        if self.toast is None:
            return
        round_rect(cv, 8, 6, CW - 8, 62, 14, PANEL, outline=BORDER, width=1,
                   tags=("toast",))
        cv.create_text(CW / 2, 19, text=t("toast.title"), fill=GOLD,
                       font=("Segoe UI", 8, "bold"), tags=("toast",))
        cv.create_text(CW / 2, 39, text=self.toast["text"], fill=TEXT,
                       font=("Segoe UI", 11, "bold"), tags=("toast",),
                       width=CW - 24)

    # ------------------------------------------------------------------ loop

    def tick(self):
        try:
            self._tick()
        except Exception:
            log_exception()
        if self.alive:
            try:
                self.root.after(30, self.tick)
            except tk.TclError:
                pass

    def _tick(self):
        now = time.perf_counter()
        raw = max(now - self.last_time, 0.0)
        self.last_time = now
        self.k = min(max(min(raw, 0.2) / 0.033, 0.2), 3.0)
        self.t += 1
        active = min(raw, 1.0)
        self.stats["uptime"] += active
        if self.asleep:
            self.stats["sleep"] += active
        if now >= self.next_save:
            self.save()
            self.next_save = now + SAVE_EVERY
        if self.wall_cool > 0:
            self.wall_cool -= 1
        self.update_toast()
        self.poll_updates()
        if self.game is not None:
            # The real pet waits off-screen while its drawn copy plays.
            return
        if self.t % 30 == 0:
            self.check_achievements()
        self.refresh_platforms()
        self.update_fx()
        self.update_snack()
        self.update_ride()
        self.update_look()

        body = self.body_rect()
        try:
            mx, my = self.root.winfo_pointerx(), self.root.winfo_pointery()
        except tk.TclError:
            mx = my = -9999
        over = body[0] - 8 <= mx <= body[2] + 8 and body[1] - 8 <= my <= body[3] + 4
        if over and self.asleep:
            self.wake()
        if (not self.dragging and not self.asleep
                and (self.on is not None or self.wall is not None)
                and self.t - self.last_action > self.sleep_after):
            self.asleep = True
            self.spawn_at_head("z", 2)
        if over and not self.dragging and not self.asleep:
            if self.last_mouse is not None:
                px, py = self.last_mouse
                d = abs(mx - px) + abs(my - py)
                if 0 < d < 160:
                    self.stroke += d
            if self.stroke >= 60 and now - self.last_pet_at > 0.2:
                self.stroke = 0.0
                self.pet_me()
        else:
            self.stroke = 0.0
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
                self.set_click_through(not (over or self.dragging))
                return

        if self.wall is not None:
            self.update_wall(self.plats, move=True)
            if self.wall is not None:
                frame = (self.t // 6) % 2 if self.wall_idle == 0 else 0
                self.draw_wall(frame)
                self.place()
                self.set_click_through(not (over or self.dragging))
                return

        walking = False
        dancing = self.t < self.dance_until and self.on is not None
        if not self.dragging:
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
                if self.idle > 0:
                    self.idle -= 1
                else:
                    walking = True
                    self.x += self.dir * 3 * self.k
                    self.stats["distance"] += 3 * self.k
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
                k = self.k
                self.vy += 1.2 * k
                self.y += self.vy * k
                self.x += self.vx * k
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
                        idx = self.monitor_index(self.x + W / 2)
                        ground = ("ground", idx)
                        if ground in self.plats:
                            self.y = float(self.plats[ground][1])
                            self.on = ground
                        else:
                            self.y = float(bounds[3])
                            self.on = None
                        self.vx = self.vy = 0.0

        if self.wall is not None:
            frame = (self.t // 6) % 2 if self.wall_idle == 0 else 0
            self.draw_wall(frame)
            self.place()
            self.set_click_through(not (over or self.dragging))
            return

        frame = (self.t // 6) % 2 if walking and not dancing else 0
        self.draw(frame, dancing)
        self.place()
        if not self.dragging:
            self.set_click_through(not over)

    # --------------------------------------------------------------- input

    def grab(self, e):
        self.press = (e.x_root, e.y_root)
        self.motion = (e.x_root, e.y_root, time.time())
        self.tvx = self.tvy = 0.0
        self.moved = False
        self.dragging = True
        self.dance_until = 0
        self.vx = self.vy = 0.0
        self.wake()

    def drag(self, e):
        if not self.moved:
            if abs(e.x_root - self.press[0]) < 5 and abs(e.y_root - self.press[1]) < 5:
                return
            self.moved = True
            self.dragging = True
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
        self.dragging = False
        if not self.moved:
            self.wake()
            return
        self.on = None
        self.wall = None
        self.vx, self.vy = self.tvx, self.tvy
        if abs(self.vx) + abs(self.vy) > 1.5:
            self.stats["throws"] += 1


if __name__ == "__main__":
    import sys

    if "--version" in sys.argv:
        if getattr(sys, "frozen", False):
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, VERSION, "Clawd", 0x40)
        else:
            print(VERSION)
        sys.exit(0)
    mutex = acquire_single_instance()
    if mutex is None:
        sys.exit(0)
    pet = Pet()
    if "--smoke" in sys.argv:
        pet.smoke = True
        pet.root.after(300, pet.open_stats)
        pet.root.after(700, pet.open_achievements)
        pet.root.after(1100, pet.open_looks)
        pet.root.after(1400, pet.show_whats_new)
        pet.root.after(1600, lambda: (pet.season_var.set("winter"),
                                      pet.apply_season()))
        pet.root.after(1900, pet.check_achievements)
        pet.root.after(2100, lambda: pet.start_game("fishing"))
        pet.root.after(2500, pet.stop_smoke_game)
        pet.root.after(2600, lambda: pet.start_game("hopper"))
        pet.root.after(3000, pet.stop_smoke_game)
        pet.root.after(3100, lambda: pet.start_game("golf"))
        pet.root.after(3500, pet.stop_smoke_game)
        pet.root.after(3700, pet.launch)
        pet.root.after(4500, pet.quit)
    pet.run()
