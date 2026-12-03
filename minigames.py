import random
import time
import tkinter as tk

from ui import ACCENT, BG, CARD, GOLD, MUTED, PANEL, TEXT, draw_pet, resource_path, round_rect


class GameWindow:
    def __init__(self, pet):
        self.pet = pet
        self.win = tk.Toplevel(pet.root)
        self.win.title("Mini-games")
        self.win.configure(bg=BG)
        self.win.resizable(False, False)
        self.win.attributes("-topmost", True)
        try:
            self.win.iconbitmap(resource_path("clawd.ico"))
        except tk.TclError:
            pass
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        self.win.geometry(f"640x460+{(sw - 640) // 2}+{max((sh - 460) // 2 - 60, 0)}")
        self.cv = tk.Canvas(self.win, width=640, height=460, bg=BG, highlightthickness=0)
        self.cv.pack()
        self.cv.bind("<Button-1>", self.on_click)
        self.cv.bind("<Motion>", self.on_motion)
        self.win.bind("<space>", self.on_space)
        self.win.bind("<Escape>", lambda e: self.menu())
        self.win.focus_force()
        self.job = None
        self.mode = "menu"
        self.last_game = "catch"
        self.menu()

    def focus(self):
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()

    def cancel(self):
        if self.job is not None:
            try:
                self.win.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None

    def draw_bg(self):
        cv = self.cv
        cv.delete("all")
        for x in range(0, 640, 64):
            cv.create_line(x, 0, x, 460, fill="#191924")
        for y in range(0, 460, 64):
            cv.create_line(0, y, 640, y, fill="#191924")

    def card(self, x1, y1, x2, y2, tag, title, desc):
        cv = self.cv
        round_rect(cv, x1, y1, x2, y2, 16, CARD, tags=(tag,))
        cv.create_text(x1 + 24, y1 + 20, text=title, fill=TEXT,
                       font=("Segoe UI", 16, "bold"), anchor="nw", tags=(tag,))
        cv.create_text(x1 + 24, y1 + 52, text=desc, fill=MUTED,
                       font=("Segoe UI", 10), anchor="nw",
                       width=x2 - x1 - 80, tags=(tag,))
        cv.create_text(x2 - 24, y1 + 22, text="▶", fill=ACCENT,
                       font=("Segoe UI", 16), anchor="ne", tags=(tag,))

    def menu(self):
        self.cancel()
        self.mode = "menu"
        self.cv.config(cursor="")
        self.draw_bg()
        cv = self.cv
        cv.create_text(320, 52, text="Mini-games", fill=TEXT,
                       font=("Segoe UI", 26, "bold"))
        cv.create_text(320, 86, text=f"Best: {self.pet.stats['best']}", fill=GOLD,
                       font=("Segoe UI", 11))
        self.card(60, 116, 580, 232, "catch", "Catch the cookies",
                  "Move the mouse — the pet runs after the cursor and catches falling cookies. 30 seconds.")
        self.card(60, 250, 580, 366, "jump", "Jumping",
                  "Click or press space to jump. Dodge the obstacles and set a record.")
        round_rect(cv, 250, 396, 390, 436, 12, CARD, tags=("close",))
        cv.create_text(320, 416, text="Close", fill=MUTED,
                       font=("Segoe UI", 11), tags=("close",))

    def on_click(self, event):
        tags = self.cv.gettags("current")
        if self.mode == "menu":
            if "catch" in tags:
                self.start_catch()
            elif "jump" in tags:
                self.start_jump()
            elif "close" in tags:
                self.close()
        elif self.mode == "over":
            if "again" in tags:
                if self.last_game == "catch":
                    self.start_catch()
                else:
                    self.start_jump()
            elif "menu" in tags:
                self.menu()
        elif self.mode == "jump":
            self.jump()

    def on_motion(self, event):
        if self.mode == "catch":
            self.pet_x = max(40, min(600, event.x))
        elif self.mode in ("menu", "over"):
            tags = self.cv.gettags("current")
            self.cv.config(cursor="hand2" if tags else "")

    def on_space(self, event):
        if self.mode == "jump":
            self.jump()

    def start_catch(self):
        self.cancel()
        self.mode = "catch"
        self.last_game = "catch"
        self.cv.config(cursor="")
        self.score = 0
        self.items = []
        self.pet_x = 320
        self.time_left = 30.0
        self.spawn_cd = 0.0
        self.last = time.perf_counter()
        self.win.focus_force()
        self.step_catch()

    def step_catch(self):
        if self.mode != "catch":
            return
        now = time.perf_counter()
        dt = min(now - self.last, 0.05)
        self.last = now
        self.time_left -= dt
        if self.time_left <= 0:
            self.finish(self.score)
            return
        self.spawn_cd -= dt
        if self.spawn_cd <= 0:
            self.spawn_cd = random.uniform(0.32, 0.5)
            self.items.append({
                "x": random.randint(40, 600),
                "y": 46.0,
                "vy": random.uniform(140, 220),
            })
        ground = 402
        alive = []
        for item in self.items:
            item["y"] += item["vy"] * dt
            if abs(item["x"] - self.pet_x) <= 36 and ground - 42 <= item["y"] <= ground - 8:
                self.score += 10
                continue
            if item["y"] < ground:
                alive.append(item)
        self.items = alive
        self.draw_catch()
        self.job = self.win.after(16, self.step_catch)

    def draw_catch(self):
        cv = self.cv
        self.draw_bg()
        ground = 402
        cv.create_line(0, ground, 640, ground, fill="#2c2c40", width=2)
        look = 0
        if self.items:
            nearest = min(self.items, key=lambda item: abs(item["x"] - self.pet_x))
            if nearest["x"] > self.pet_x + 12:
                look = 1
            elif nearest["x"] < self.pet_x - 12:
                look = -1
        for item in self.items:
            x, y = item["x"], item["y"]
            cv.create_rectangle(x - 6, y - 6, x + 6, y + 6, fill="#C98A4B", outline="")
            cv.create_rectangle(x - 3, y - 3, x - 1, y - 1, fill="#5A3A1E", outline="")
            cv.create_rectangle(x + 2, y + 2, x + 4, y + 4, fill="#5A3A1E", outline="")
        frame = (int(time.perf_counter() * 6)) % 2
        draw_pet(cv, self.pet_x, ground, 4, look=look, frame=frame)
        cv.create_text(24, 22, text=f"Score {self.score}", fill=TEXT,
                       font=("Segoe UI", 16, "bold"), anchor="nw")
        cv.create_text(616, 22, text=f"{max(self.time_left, 0):.1f}", fill=MUTED,
                       font=("Segoe UI", 16, "bold"), anchor="ne")

    def start_jump(self):
        self.cancel()
        self.mode = "jump"
        self.last_game = "jump"
        self.cv.config(cursor="")
        self.score = 0
        self.ground = 392
        self.py = self.ground
        self.vy = 0.0
        self.obstacles = []
        self.spawn_cd = 0.9
        self.last = time.perf_counter()
        self.win.focus_force()
        self.step_jump()

    def jump(self):
        if self.mode == "jump" and self.py >= self.ground - 1:
            self.vy = -560.0

    def step_jump(self):
        if self.mode != "jump":
            return
        now = time.perf_counter()
        dt = min(now - self.last, 0.05)
        self.last = now
        self.vy += 1500 * dt
        self.py += self.vy * dt
        if self.py >= self.ground:
            self.py = self.ground
            self.vy = 0.0
        self.spawn_cd -= dt
        if self.spawn_cd <= 0:
            self.spawn_cd = random.uniform(1.1, 1.7)
            self.obstacles.append({
                "x": 660.0,
                "w": random.choice((22, 28)),
                "h": random.choice((30, 42)),
            })
        speed = 220 + min(self.score * 3, 160)
        alive = []
        for ob in self.obstacles:
            ob["x"] -= speed * dt
            if ob["x"] + ob["w"] < 86:
                if not ob.get("done"):
                    ob["done"] = True
                    self.score += 10
            elif (ob["x"] < 134 and ob["x"] + ob["w"] > 86
                  and self.py > self.ground - ob["h"] + 2):
                self.finish(self.score)
                return
            if ob["x"] + ob["w"] > -40:
                alive.append(ob)
        self.obstacles = alive
        self.draw_jump()
        self.job = self.win.after(16, self.step_jump)

    def draw_jump(self):
        cv = self.cv
        self.draw_bg()
        ground = self.ground
        cv.create_line(0, ground, 640, ground, fill="#2c2c40", width=2)
        for ob in self.obstacles:
            x, w, h = ob["x"], ob["w"], ob["h"]
            cv.create_rectangle(x, ground - h, x + w, ground, fill="#3E7C59", outline="")
            cv.create_rectangle(x, ground - h, x + w, ground - h + 6, fill="#4E9870", outline="")
        frame = (int(time.perf_counter() * 6)) % 2 if self.py >= ground - 1 else 0
        draw_pet(cv, 110, self.py, 4, frame=frame)
        cv.create_text(24, 22, text=f"Score {self.score}", fill=TEXT,
                       font=("Segoe UI", 16, "bold"), anchor="nw")
        cv.create_text(616, 22, text="click / space", fill=MUTED,
                       font=("Segoe UI", 10), anchor="ne")

    def finish(self, score):
        self.cancel()
        self.mode = "over"
        self.pet.record_game(score)
        self.show_over(score)

    def show_over(self, score):
        cv = self.cv
        self.draw_bg()
        label = "Caught" if self.last_game == "catch" else "Passed"
        round_rect(cv, 150, 90, 490, 370, 20, CARD)
        cv.create_text(320, 140, text=label, fill=MUTED, font=("Segoe UI", 12))
        cv.create_text(320, 180, text=str(score), fill=TEXT, font=("Segoe UI", 40, "bold"))
        cv.create_text(320, 232, text=f"Best: {self.pet.stats['best']}", fill=GOLD,
                       font=("Segoe UI", 11))
        round_rect(cv, 175, 276, 305, 322, 12, ACCENT, tags=("again",))
        cv.create_text(240, 299, text="Play again", fill="#ffffff",
                       font=("Segoe UI", 11, "bold"), tags=("again",))
        round_rect(cv, 335, 276, 465, 322, 12, PANEL, tags=("menu",))
        cv.create_text(400, 299, text="Menu", fill=TEXT,
                       font=("Segoe UI", 11), tags=("menu",))

    def close(self):
        self.cancel()
        self.pet.game_win = None
        self.win.destroy()
