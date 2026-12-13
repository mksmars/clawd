import tkinter as tk

from achievements import ACHIEVEMENTS, TIMED, WALK, goal, progress
from i18n import t
from platforms import style_window
from ui import (
    ACCENT,
    BG,
    CARD,
    FAINT,
    GOLD,
    ICONS,
    MUTED,
    PANEL,
    TEXT,
    TRACK,
    draw_check,
    draw_icon,
    resource_path,
    round_rect,
    rounded_points,
    ui_scale,
)

BASE_W, BASE_H = 560, 656
M = 24
X2 = BASE_W - M

ROW_H = 64
ROW_STEP = 72
LIST_TOP = 128
VISIBLE = 7
LIST_BOTTOM = LIST_TOP + VISIBLE * ROW_STEP

BAR = (M, 68, X2, 73)
TRACK_COL = (546, LIST_TOP, 549, LIST_BOTTOM)

FILTERS = (
    ("all", "achievements.filter_all"),
    ("unlocked", "achievements.filter_unlocked"),
    ("locked", "achievements.filter_locked"),
)


class AchievementsWindow(tk.Toplevel):
    def __init__(self, pet):
        super().__init__(pet.root)
        self.pet = pet
        self.title(t("window.achievements_title", name=pet.name))
        self.configure(bg=BG)
        self.resizable(False, False)
        self.attributes("-topmost", True)
        try:
            self.iconbitmap(resource_path("clawd.ico"))
        except tk.TclError:
            pass

        self.k = self._fit_scale()
        w, h = int(BASE_W * self.k), int(BASE_H * self.k)
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{max((sw - w) // 2, 0)}+{max((sh - h) // 2 - 20, 0)}")
        self.cv = tk.Canvas(self, width=w, height=h, bg=BG, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.filter = "all"
        self.row_start = 0
        self.tabs = {}
        self.build()
        self.cv.scale("all", 0, 0, self.k, self.k)
        self.update_idletasks()
        style_window(self, BG, TEXT)
        self.paint_tabs()
        self.refresh()
        self.bind("<Destroy>", self.on_destroy)
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<MouseWheel>", self.on_wheel)
        self.bind("<Prior>", lambda e: self.scroll_by(-VISIBLE))
        self.bind("<Next>", lambda e: self.scroll_by(VISIBLE))
        self.after(500, self.loop)

    def _fit_scale(self):
        k = ui_scale(self)
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        return max(1.0, min(k, (sw - 60) / BASE_W, (sh - 90) / BASE_H))

    # ------------------------------------------------------------------ build

    def build(self):
        cv = self.cv
        cv.create_text(M, 26, text=t("menu.achievements"), fill=TEXT,
                       font=("Segoe UI", 20, "bold"), anchor="nw")
        cv.create_text(X2, 30, text="", fill=GOLD,
                       font=("Segoe UI", 12, "bold"), anchor="ne",
                       tags=("count",))
        round_rect(cv, *BAR, 3, TRACK)
        self.overall_fill = round_rect(cv, *BAR, 3, GOLD)
        cv.itemconfig(self.overall_fill, state="hidden")

        x = M
        for key, label in FILTERS:
            item = cv.create_text(x, 92, text=t(label), fill=MUTED,
                                  font=("Segoe UI", 10, "bold"), anchor="nw",
                                  tags=("tab_hit", f"tab_{key}"))
            box = cv.bbox(item)
            line = cv.create_line(box[0], 114, box[2], 114, fill=ACCENT,
                                  width=2, tags=("tabline", f"tabline_{key}"))
            cv.tag_bind(f"tab_{key}", "<Button-1>",
                        lambda e, key=key: self.set_filter(key))
            cv.tag_bind(f"tab_{key}", "<Enter>",
                        lambda e, key=key: self.tab_hover(key, True))
            cv.tag_bind(f"tab_{key}", "<Leave>",
                        lambda e, key=key: self.tab_hover(key, False))
            self.tabs[key] = item
            x = box[2] + 26

    def paint_tabs(self):
        for key, item in self.tabs.items():
            active = key == self.filter
            self.cv.itemconfig(item, fill=TEXT if active else MUTED)
            self.cv.itemconfig(f"tabline_{key}",
                               state="normal" if active else "hidden")

    def tab_hover(self, key, on):
        if key == self.filter:
            return
        self.cv.itemconfig(self.tabs[key], fill=TEXT if on else MUTED)

    def set_filter(self, key):
        if key == self.filter:
            return
        self.filter = key
        self.row_start = 0
        self.paint_tabs()
        self.render()

    # ----------------------------------------------------------------- scroll

    def filtered(self):
        if self.filter == "unlocked":
            return [a for a in ACHIEVEMENTS if a["id"] in self.pet.achievements]
        if self.filter == "locked":
            return [a for a in ACHIEVEMENTS if a["id"] not in self.pet.achievements]
        return list(ACHIEVEMENTS)

    def max_start(self, count):
        return max(0, count - VISIBLE)

    def scroll_by(self, step):
        count = len(self.filtered())
        start = max(0, min(self.row_start + step, self.max_start(count)))
        if start != self.row_start:
            self.row_start = start
            self.render()

    def on_wheel(self, event):
        self.scroll_by(-1 if event.delta > 0 else 1)

    def render(self):
        cv = self.cv
        cv.delete("row")
        cv.delete("scroll")
        items = self.filtered()
        self.row_start = max(0, min(self.row_start, self.max_start(len(items))))
        if not items:
            cv.create_text(BASE_W / 2, LIST_TOP + 90,
                           text=t("achievements.empty"), fill=MUTED,
                           font=("Segoe UI", 10), tags=("row",))
        y = LIST_TOP
        for ach in items[self.row_start:self.row_start + VISIBLE]:
            self.draw_row(ach, y)
            y += ROW_STEP
        cv.scale("row", 0, 0, self.k, self.k)
        self.draw_scrollbar(len(items))
        cv.scale("scroll", 0, 0, self.k, self.k)

    def draw_scrollbar(self, count):
        if count <= VISIBLE:
            return
        cv = self.cv
        x1, y1, x2, y2 = TRACK_COL
        length = y2 - y1
        round_rect(cv, x1, y1, x2, y2, 1.5, TRACK, tags=("scroll",))
        thumb = max(26, length * VISIBLE / count)
        span = self.max_start(count)
        top = y1 + (length - thumb) * (self.row_start / span if span else 0)
        round_rect(cv, x1, top, x2, top + thumb, 1.5, FAINT, tags=("scroll",))

    def draw_row(self, ach, y):
        cv = self.cv
        aid = ach["id"]
        unlocked = aid in self.pet.achievements
        round_rect(cv, M, y, X2, y + ROW_H, 14, CARD, tags=("row",))
        round_rect(cv, 38, y + 12, 78, y + 52, 11, PANEL, tags=("row",))
        pattern, color = ICONS[ach["icon"]]
        draw_icon(cv, pattern, color if unlocked else FAINT, 47, y + 21, 3,
                  tags=("row",))
        cv.create_text(92, y + 13, text=t(f"ach.{aid}.name"), fill=TEXT,
                       font=("Segoe UI", 10, "bold"), anchor="nw", tags=("row",))
        cv.create_text(92, y + 31, text=t(f"ach.{aid}.desc"), fill=MUTED,
                       font=("Segoe UI", 9), anchor="nw", width=int(224 * self.k),
                       tags=("row",))
        if unlocked:
            draw_check(cv, 432, y + 32, 5, GOLD, tags=("row",))
            cv.create_text(524, y + 32, text=self.pet.achievements[aid],
                           fill=MUTED, font=("Segoe UI", 9), anchor="e",
                           tags=("row",))
        else:
            frac = progress(self.pet, ach)
            cv.create_text(524, y + 22, text=self.goal_text(ach), fill=MUTED,
                           font=("Segoe UI", 9), anchor="e", tags=("row",))
            round_rect(cv, 356, y + 44, 524, y + 48, 2, TRACK, tags=("row",))
            if frac > 0.01:
                round_rect(cv, 356, y + 44, 356 + 168 * frac, y + 48, 2,
                           ACCENT, tags=("row",))

    def goal_text(self, ach):
        value, target = goal(self.pet, ach)
        if ach["id"] in WALK:
            return f"{value:.0f} / {target:.0f} m"
        if ach["id"] in TIMED:
            return f"{value:.1f} / {target:.0f} h"
        return f"{int(value)} / {int(target)}"

    # ---------------------------------------------------------------- refresh

    def refresh(self):
        unlocked = sum(1 for a in ACHIEVEMENTS if a["id"] in self.pet.achievements)
        self.cv.itemconfig("count", text=t("achievements.count", done=unlocked,
                                           total=len(ACHIEVEMENTS)))
        self.set_bar(self.overall_fill, BAR, unlocked / len(ACHIEVEMENTS))
        self.render()
        self.title(t("window.achievements_title", name=self.pet.name))

    def set_bar(self, item, rect, frac):
        k = self.k
        x1, y1, x2, y2 = rect
        frac = max(0.0, min(1.0, frac))
        if frac <= 0.005:
            self.cv.itemconfig(item, state="hidden")
            return
        self.cv.coords(item, *rounded_points(
            x1 * k, y1 * k, (x1 + (x2 - x1) * frac) * k, y2 * k, 3 * k))
        self.cv.itemconfig(item, state="normal")

    def loop(self):
        try:
            if not self.winfo_exists():
                return
            self.refresh()
            self.after(500, self.loop)
        except tk.TclError:
            pass

    def on_destroy(self, event):
        if event.widget is self:
            self.pet.achievements_win = None
