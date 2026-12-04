import tkinter as tk

from ui import (
    ACCENT,
    BG,
    CARD,
    GOLD,
    MUTED,
    PANEL,
    TEXT,
    draw_pet,
    fmt_time,
    resource_path,
    round_rect,
    rounded_points,
)

ICONS = {
    "heart": (["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"], "#F2545B"),
    "ball": (["0011100", "0111110", "1111111", "1111111", "1111111", "0111110", "0011100"], ACCENT),
    "cookie": (["0011100", "0111110", "1110111", "1111111", "1101111", "0111110", "0011100"], "#C98A4B"),
    "moon": (["0011000", "0111000", "1110000", "1100000", "1110000", "0111000", "0011000"], "#A9D6FF"),
    "clock": (["0011100", "0111110", "1110111", "1110011", "1110111", "0111110", "0011100"], "#8FD3C7"),
    "foot": (["0011000", "0111100", "0111100", "0011100", "0011000", "0110000", "1100000"], "#B7B7C9"),
    "flag": (["0011000", "0111100", "0111100", "0011000", "0011000", "0011000", "0111000"], "#9B8CFF"),
    "trophy": (["1111111", "1111111", "0111110", "0011100", "0011100", "0011100", "0111110"], GOLD),
}


def draw_icon(cv, pattern, color, x, y, p):
    for j, row in enumerate(pattern):
        for i, ch in enumerate(row):
            if ch == "1":
                cv.create_rectangle(
                    x + i * p, y + j * p,
                    x + (i + 1) * p, y + (j + 1) * p,
                    fill=color, outline="",
                )


class StatsWindow(tk.Toplevel):
    def __init__(self, pet):
        super().__init__(pet.root)
        self.pet = pet
        self.title("Stats — " + pet.name)
        self.configure(bg=BG)
        self.resizable(False, False)
        self.attributes("-topmost", True)
        try:
            self.iconbitmap(resource_path("clawd.ico"))
        except tk.TclError:
            pass
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"600x650+{(sw - 600) // 2}+{max((sh - 650) // 2 - 40, 0)}")
        self.cv = tk.Canvas(self, width=600, height=650, bg=BG, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.formats = {}
        self.build()
        self.refresh()
        self.bind("<Destroy>", self.on_destroy)
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(400, self.loop)

    def build(self):
        cv = self.cv
        round_rect(cv, 20, 20, 580, 142, 18, CARD)
        round_rect(cv, 34, 36, 106, 108, 16, PANEL)
        draw_pet(cv, 70, 98, 4)

        cv.create_text(126, 40, text=self.pet.name, fill=TEXT,
                       font=("Segoe UI", 22, "bold"), anchor="nw", tags=("name",))
        cv.create_text(126, 74, text="Level 1", fill=MUTED,
                       font=("Segoe UI", 10), anchor="nw", tags=("level",))
        round_rect(cv, 126, 98, 426, 110, 6, "#2b2b3d")
        self.xp_item = round_rect(cv, 126, 98, 126, 110, 6, ACCENT)
        cv.create_text(126, 116, text="0 XP", fill=MUTED,
                       font=("Segoe UI", 9), anchor="nw", tags=("xp",))

        cv.create_text(22, 152, text="Pet name", fill=MUTED,
                       font=("Segoe UI", 9), anchor="nw")
        self.entry = tk.Entry(
            cv, bg="#262636", fg=TEXT, insertbackground=TEXT, relief="flat",
            font=("Segoe UI", 12), highlightthickness=1,
            highlightbackground="#34344a", highlightcolor=ACCENT,
        )
        self.entry.insert(0, self.pet.name)
        self.entry.bind("<Return>", self.apply_name)
        cv.create_window(22, 172, window=self.entry, width=360, height=30, anchor="nw")

        round_rect(cv, 398, 170, 578, 204, 12, ACCENT, tags=("rename_bg",))
        cv.create_text(488, 187, text="Change name", fill="#ffffff",
                       font=("Segoe UI", 10, "bold"), tags=("rename_tx",))
        cv.tag_bind("rename_bg", "<Button-1>", self.apply_name)
        cv.tag_bind("rename_tx", "<Button-1>", self.apply_name)
        cv.tag_bind("rename_bg", "<Enter>",
                    lambda e: cv.itemconfig("rename_bg", fill="#E08A6B"))
        cv.tag_bind("rename_bg", "<Leave>",
                    lambda e: cv.itemconfig("rename_bg", fill=ACCENT))

        cards = [
            ("heart", "Pettings", "pets", str),
            ("ball", "Throws", "throws", str),
            ("cookie", "Feedings", "feeds", str),
            ("moon", "Sleep time", "sleep", fmt_time),
            ("clock", "Time together", "uptime", fmt_time),
            ("foot", "Distance", "distance", lambda v: f"{v / 40:.1f} m"),
            ("flag", "Holes played", "holes", str),
            ("trophy", "Best hole", "best_hole",
             lambda v: "—" if not v else f"{v} shot" + ("s" if v != 1 else "")),
        ]
        for idx, (icon, label, key, fmt) in enumerate(cards):
            x = 20 + (idx % 2) * 288
            y = 226 + (idx // 2) * 102
            round_rect(cv, x, y, x + 272, y + 86, 14, CARD)
            pattern, color = ICONS[icon]
            draw_icon(cv, pattern, color, x + 16, y + 32, 3)
            cv.create_text(x + 52, y + 18, text=label, fill=MUTED,
                           font=("Segoe UI", 9), anchor="nw")
            cv.create_text(x + 52, y + 38, text="—", fill=TEXT,
                           font=("Segoe UI", 17, "bold"), anchor="nw",
                           tags=(f"v_{key}",))
            self.formats[key] = fmt

    def refresh(self):
        snap = self.pet.snapshot()
        cv = self.cv
        cv.itemconfig("name", text=snap["name"])
        cv.itemconfig("level", text=f"Level {snap['level']}")
        cv.itemconfig("xp", text=f"{snap['xp']} / {snap['next_xp']} XP")
        width = max(0, min(300, int(300 * snap["progress"])))
        if width >= 2:
            cv.coords(self.xp_item, *rounded_points(126, 98, 126 + width, 110, 6))
            cv.itemconfig(self.xp_item, state="normal")
        else:
            cv.itemconfig(self.xp_item, state="hidden")
        for key, fmt in self.formats.items():
            cv.itemconfig(f"v_{key}", text=fmt(snap[key]))
        if self.focus_get() is not self.entry and self.entry.get() != snap["name"]:
            self.entry.delete(0, "end")
            self.entry.insert(0, snap["name"])
        self.title("Stats — " + snap["name"])

    def apply_name(self, event=None):
        name = self.entry.get().strip()
        if not name:
            return
        self.pet.rename(name[:20])
        self.entry.delete(0, "end")
        self.entry.insert(0, self.pet.name)
        self.refresh()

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
