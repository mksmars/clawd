import tkinter as tk

from achievements import ACHIEVEMENTS
from cosmetics import draw_accessories
from i18n import t
from platforms import style_window
from ui import (
    ACCENT,
    BG,
    BORDER,
    CARD,
    GOLD,
    HOVER,
    ICONS,
    MUTED,
    PANEL,
    TEXT,
    TRACK,
    draw_chevron,
    draw_icon,
    draw_pet,
    fmt_time,
    resource_path,
    round_rect,
    rounded_points,
    ui_scale,
)

BASE_W, BASE_H = 560, 568
M = 24
X2 = BASE_W - M

AVATAR = (M, M, M + 88, M + 88)
TEXT_X = AVATAR[2] + 16
PANEL_BOX = (M, 136, X2, 360)
CELL_W = (X2 - M) / 3
ROW_H = (PANEL_BOX[3] - PANEL_BOX[1]) / 2
ARC_BOX = (M, 376, X2, 450)
ACH_BOX = (M, 466, X2, 542)
XP_BAR = (TEXT_X, 90, X2, 96)
ACH_BAR = (92, 514, 430, 518)

CARDS = (
    ("heart", "stats.pettings", "pets", str),
    ("ball", "stats.throws", "throws", str),
    ("cookie", "stats.feeds", "feeds", str),
    ("moon", "stats.sleep", "sleep", fmt_time),
    ("clock", "stats.uptime", "uptime", fmt_time),
    ("foot", "stats.distance", "distance", lambda v: f"{v / 40:.1f} m"),
)


class StatsWindow(tk.Toplevel):
    def __init__(self, pet):
        super().__init__(pet.root)
        self.pet = pet
        self.title(t("window.stats_title", name=pet.name))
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
        self.geometry(f"{w}x{h}+{max((sw - w) // 2, 0)}+{max((sh - h) // 2 - 30, 0)}")
        self.cv = tk.Canvas(self, width=w, height=h, bg=BG, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.formats = {key: fmt for _, _, key, fmt in CARDS}
        self.entry = None
        self.last_name = pet.name
        self.avatar_sig = None
        self.build()
        self.cv.scale("all", 0, 0, self.k, self.k)
        self.update_idletasks()
        style_window(self, BG, TEXT)
        self.refresh()
        self.bind("<Destroy>", self.on_destroy)
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(400, self.loop)

    def _fit_scale(self):
        k = ui_scale(self)
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        return max(1.0, min(k, (sw - 60) / BASE_W, (sh - 90) / BASE_H))

    # ------------------------------------------------------------------ build

    def build(self):
        cv = self.cv
        round_rect(cv, *AVATAR, 24, CARD)

        cv.create_text(TEXT_X, 30, text=self.pet.name, fill=TEXT,
                       font=("Segoe UI", 21, "bold"), anchor="nw", tags=("name",))
        cv.create_text(TEXT_X, 66, text=t("stats.level", level=1), fill=ACCENT,
                       font=("Segoe UI", 10, "bold"), anchor="nw", tags=("level",))
        cv.create_text(X2, 68, text="", fill=MUTED, font=("Segoe UI", 9),
                       anchor="ne", tags=("xp",))

        self.rename_bg = round_rect(cv, 430, 32, X2, 60, 10, PANEL,
                                    tags=("rename_hit",))
        cv.create_text(483, 46, text=t("stats.rename"), fill=MUTED,
                       font=("Segoe UI", 9), tags=("rename_hit", "rename_tx"))
        cv.tag_bind("rename_hit", "<Button-1>", self.begin_rename)
        cv.tag_bind("rename_hit", "<Enter>", self.on_rename_enter)
        cv.tag_bind("rename_hit", "<Leave>", self.on_rename_leave)

        round_rect(cv, *XP_BAR, 3, TRACK)
        self.xp_fill = round_rect(cv, *XP_BAR, 0, ACCENT)
        cv.itemconfig(self.xp_fill, state="hidden")

        round_rect(cv, 430, 104, X2, 132, 10, CARD)
        pattern, color = ICONS["flame"]
        draw_icon(cv, pattern, color, 442, 111, 2)
        cv.create_text(462, 106, text=t("stats.streak"), fill=MUTED,
                       font=("Segoe UI", 8), anchor="nw")
        cv.create_text(462, 117, text="0", fill=TEXT,
                       font=("Segoe UI", 10, "bold"), anchor="nw",
                       tags=("streak",))

        round_rect(cv, *PANEL_BOX, 18, CARD)
        for i in (1, 2):
            x = PANEL_BOX[0] + CELL_W * i
            cv.create_line(x, PANEL_BOX[1] + 18, x, PANEL_BOX[3] - 18,
                           fill=BORDER)
        mid = PANEL_BOX[1] + ROW_H
        cv.create_line(PANEL_BOX[0] + 18, mid, PANEL_BOX[2] - 18, mid,
                       fill=BORDER)

        for idx, (icon, label, key, _) in enumerate(CARDS):
            x = PANEL_BOX[0] + int(CELL_W * (idx % 3))
            y = PANEL_BOX[1] + int(ROW_H * (idx // 3))
            pattern, color = ICONS[icon]
            draw_icon(cv, pattern, color, x + 18, y + 46, 3)
            cv.create_text(x + 52, y + 34, text=t(label), fill=MUTED,
                           font=("Segoe UI", 9), anchor="nw")
            cv.create_text(x + 52, y + 51, text="—", fill=TEXT,
                           font=("Segoe UI", 17, "bold"), anchor="nw",
                           tags=(f"v_{key}",))

        self.arc_bg = round_rect(cv, *ARC_BOX, 16, CARD)
        cv.create_text(M + 14, 384, text=t("menu.arcade"), fill=MUTED,
                       font=("Segoe UI", 8, "bold"), anchor="nw")
        arcade_cells = (
            ("stats.best_fishing", "best_fishing"),
            ("stats.best_hopper", "best_hopper"),
            ("stats.best_golf", "best_golf"),
            ("stats.games", "games"),
        )
        for idx, (label, key) in enumerate(arcade_cells):
            x = M + 16 + idx * 122
            cv.create_text(x, 400, text=t(label), fill=MUTED,
                           font=("Segoe UI", 8), anchor="nw")
            cv.create_text(x, 413, text="—", fill=TEXT,
                           font=("Segoe UI", 15, "bold"), anchor="nw",
                           tags=(f"a_{key}",))

        self.ach_bg = round_rect(cv, *ACH_BOX, 16, CARD, tags=("ach_hit",))
        round_rect(cv, 38, 480, 78, 528, 11, PANEL, tags=("ach_hit",))
        pattern, color = ICONS["trophy"]
        draw_icon(cv, pattern, color, 47, 489, 3, tags=("ach_hit",))
        cv.create_text(92, 476, text=t("menu.achievements"), fill=TEXT,
                       font=("Segoe UI", 10, "bold"), anchor="nw",
                       tags=("ach_hit",))
        cv.create_text(92, 494, text="", fill=MUTED, font=("Segoe UI", 9),
                       anchor="nw", tags=("ach_count", "ach_hit"))
        round_rect(cv, *ACH_BAR, 2, TRACK, tags=("ach_hit",))
        self.ach_fill = round_rect(cv, *ACH_BAR, 2, GOLD, tags=("ach_hit",))
        draw_chevron(cv, 518, 504, 5, MUTED, tags=("ach_hit",))
        cv.itemconfig(self.ach_fill, state="hidden")
        cv.tag_bind("ach_hit", "<Button-1>", lambda e: self.pet.open_achievements())
        cv.tag_bind("ach_hit", "<Enter>",
                    lambda e: cv.itemconfig(self.ach_bg, fill=HOVER))
        cv.tag_bind("ach_hit", "<Leave>",
                    lambda e: cv.itemconfig(self.ach_bg, fill=CARD))

    # ----------------------------------------------------------------- rename

    def on_rename_enter(self, event=None):
        self.cv.itemconfig(self.rename_bg, fill=HOVER)
        self.cv.itemconfig("rename_tx", fill=TEXT)

    def on_rename_leave(self, event=None):
        self.cv.itemconfig(self.rename_bg, fill=PANEL)
        self.cv.itemconfig("rename_tx", fill=MUTED)

    def begin_rename(self, event=None):
        if self.entry is not None:
            return
        k = self.k
        self.cv.itemconfig("name", state="hidden")
        entry = tk.Entry(
            self.cv, bg=BG, fg=TEXT, insertbackground=TEXT,
            selectbackground=ACCENT, selectforeground="#ffffff",
            relief="flat", font=("Segoe UI", 20, "bold"),
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ACCENT,
        )
        entry.insert(0, self.pet.name)
        entry.select_range(0, "end")
        entry.bind("<Return>", self.commit_rename)
        entry.bind("<KP_Enter>", self.commit_rename)
        entry.bind("<Escape>", self.cancel_rename)
        entry.bind("<FocusOut>", self.commit_rename)
        self.cv.create_window((TEXT_X - 2) * k, 26 * k, window=entry, anchor="nw",
                              width=int(402 * k), height=int(34 * k),
                              tags=("rename_entry",))
        self.entry = entry
        entry.focus_set()

    def close_entry(self):
        entry, self.entry = self.entry, None
        if entry is not None:
            entry.destroy()
        self.cv.delete("rename_entry")
        self.cv.itemconfig("name", state="normal")

    def commit_rename(self, event=None):
        if self.entry is None:
            return
        name = self.entry.get().strip()[:24]
        self.close_entry()
        if name:
            self.pet.rename(name)
        self.refresh()

    def cancel_rename(self, event=None):
        if self.entry is None:
            return
        self.close_entry()
        self.refresh()

    # ---------------------------------------------------------------- refresh

    def refresh(self):
        snap = self.pet.snapshot()
        cv = self.cv
        if self.entry is None:
            cv.itemconfig("name", text=snap["name"])
        cv.itemconfig("level", text=t("stats.level", level=snap["level"]))
        cv.itemconfig("xp", text=t("stats.xp", xp=snap["xp"], next=snap["next_xp"]))
        cv.itemconfig("streak", text=str(snap["streak"]))
        if self.avatar_sig != (self.pet.hat, self.pet.glasses):
            self.draw_avatar()
        self.set_bar(self.xp_fill, XP_BAR, snap["progress"])
        for key, fmt in self.formats.items():
            cv.itemconfig(f"v_{key}", text=fmt(snap[key]))
        for key in ("best_fishing", "best_hopper", "best_golf"):
            cv.itemconfig(f"a_{key}", text=str(snap[key]) if snap[key] else "—")
        cv.itemconfig("a_games", text=str(snap["games"]))
        unlocked = sum(1 for a in ACHIEVEMENTS if a["id"] in self.pet.achievements)
        cv.itemconfig("ach_count",
                      text=t("achievements.count", done=unlocked,
                             total=len(ACHIEVEMENTS)))
        self.set_bar(self.ach_fill, ACH_BAR, unlocked / len(ACHIEVEMENTS))
        self.title(t("window.stats_title", name=snap["name"]))

    def draw_avatar(self):
        cv = self.cv
        cv.delete("avatar")
        cx = (AVATAR[0] + AVATAR[2]) / 2
        bottom = AVATAR[3] - 12
        draw_pet(cv, cx, bottom, 4, tags=("avatar",))
        draw_accessories(cv, self.pet.hat, self.pet.glasses,
                         cx - 24, bottom - 32, 4, tags=("avatar",))
        cv.scale("avatar", 0, 0, self.k, self.k)
        self.avatar_sig = (self.pet.hat, self.pet.glasses)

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
            self.after(400, self.loop)
        except tk.TclError:
            pass

    def on_destroy(self, event):
        if event.widget is self:
            self.pet.stats_win = None
