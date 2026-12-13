"""Wardrobe window for hats and glasses."""

import tkinter as tk

from cosmetics import GLASSES, HATS, draw_accessories
from i18n import t
from platforms import style_window
from ui import (
    ACCENT,
    BG,
    BORDER,
    CARD,
    FAINT,
    GOLD,
    HOVER,
    ICONS,
    MUTED,
    TEXT,
    draw_check,
    draw_icon,
    draw_pet,
    resource_path,
    round_rect,
    ui_scale,
)

BASE_W, BASE_H = 560, 456
M = 24
X2 = BASE_W - M

CARD_W = 94
GAP = 10
CARD_H = 128
HAT_TOP = 98
GLASS_TOP = 264
PREVIEW_BOTTOM = 84
PREVIEW_SCALE = 4

ITEMS = (("hat", HATS, HAT_TOP), ("glasses", GLASSES, GLASS_TOP))


class LooksWindow(tk.Toplevel):
    def __init__(self, pet):
        super().__init__(pet.root)
        self.pet = pet
        self.title(t("window.looks_title", name=pet.name))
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
        self.cards = []
        self.hovered = None
        self.signature = None
        self.build()
        self.cv.scale("all", 0, 0, self.k, self.k)
        self.update_idletasks()
        style_window(self, BG, TEXT)
        self.render()
        self.cv.bind("<Motion>", self.on_motion)
        self.cv.bind("<Leave>", self.on_leave)
        self.cv.bind("<Button-1>", self.on_click)
        self.bind("<Destroy>", self.on_destroy)
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(600, self.loop)

    def _fit_scale(self):
        k = ui_scale(self)
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        return max(1.0, min(k, (sw - 60) / BASE_W, (sh - 90) / BASE_H))

    # ------------------------------------------------------------------ build

    def build(self):
        cv = self.cv
        cv.create_text(M, 26, text=t("menu.looks"), fill=TEXT,
                       font=("Segoe UI", 20, "bold"), anchor="nw")
        cv.create_text(X2, 30, text="", fill=GOLD, font=("Segoe UI", 12, "bold"),
                       anchor="ne", tags=("count",))
        cv.create_text(M, 78, text=t("looks.hats"), fill=TEXT,
                       font=("Segoe UI", 10, "bold"), anchor="nw")
        cv.create_text(M, 244, text=t("looks.glasses"), fill=TEXT,
                       font=("Segoe UI", 10, "bold"), anchor="nw")
        cv.create_text(M, 428, text=t("looks.hint"), fill=MUTED,
                       font=("Segoe UI", 9), anchor="nw",
                       width=int(440 * self.k), tags=("hint",))

    # ----------------------------------------------------------------- render

    def locked(self, item):
        return item["req"] not in self.pet.achievements

    def unlocked_count(self):
        return sum(1 for _, items, _ in ITEMS for item in items
                   if not self.locked(item))

    def render(self):
        sig = (frozenset(self.pet.achievements), self.pet.hat, self.pet.glasses)
        if sig == self.signature:
            return
        self.signature = sig
        self.cards = []
        self.hovered = None
        cv = self.cv
        cv.delete("card")
        cv.itemconfig("count", text=t("achievements.count",
                                      done=self.unlocked_count(),
                                      total=len(HATS) + len(GLASSES)))
        for kind, items, top in ITEMS:
            current = self.pet.hat if kind == "hat" else self.pet.glasses
            options = [None] + [item["id"] for item in items]
            for index, item_id in enumerate(options):
                x = M + index * (CARD_W + GAP)
                self.draw_card(kind, item_id, current, x, top)

    def draw_card(self, kind, item_id, current, x, y):
        cv = self.cv
        item = self.find(kind, item_id)
        is_locked = bool(item and self.locked(item))
        selected = (item_id or "") == (current or "")
        rect = (x, y, x + CARD_W, y + CARD_H)
        bg = round_rect(cv, *rect, 12, CARD, outline=ACCENT if selected else BORDER,
                        width=2 if selected else 1, tags=("card",))
        ox, oy = x + CARD_W / 2 - 24, y + PREVIEW_BOTTOM - 32
        if kind == "hat":
            hat = item_id if item_id and not is_locked else ""
            glasses = self.worn("glasses")
        else:
            hat = self.worn("hat")
            glasses = item_id if item_id and not is_locked else ""
        draw_pet(cv, x + CARD_W / 2, y + PREVIEW_BOTTOM, PREVIEW_SCALE)
        self.draw_worn(ox, oy, hat, glasses)
        name = t("looks.none") if item_id is None else t(f"look.{item_id}")
        cv.create_text(x + CARD_W / 2, y + 90, text=name,
                       fill=MUTED if is_locked else TEXT,
                       font=("Segoe UI", 9, "bold"), anchor="n", tags=("card",))
        if is_locked:
            pattern, color = ICONS["lock"]
            draw_icon(cv, pattern, color, x + CARD_W - 19, y + 9, 2,
                      tags=("card",))
            cv.create_text(x + CARD_W / 2, y + 106, text=t("looks.locked"),
                           fill=FAINT, font=("Segoe UI", 8), anchor="n",
                           tags=("card",))
        elif selected:
            draw_check(cv, x + CARD_W - 14, y + 14, 4, GOLD, tags=("card",))
        self.cards.append({
            "kind": kind,
            "id": item_id,
            "rect": rect,
            "locked": is_locked,
            "req": item["req"] if item else "",
            "bg": bg,
        })

    def draw_worn(self, ox, oy, hat, glasses):
        draw_accessories(self.cv, hat, glasses, ox, oy, PREVIEW_SCALE,
                         tags=("card",))

    def worn(self, kind):
        item_id = self.pet.hat if kind == "hat" else self.pet.glasses
        item = self.find(kind, item_id or None)
        if item is None or self.locked(item):
            return ""
        return item_id

    @staticmethod
    def find(kind, item_id):
        if item_id is None:
            return None
        for item in (HATS if kind == "hat" else GLASSES):
            if item["id"] == item_id:
                return item
        return None

    # ------------------------------------------------------------------ input

    def hit(self, event):
        bx, by = event.x / self.k, event.y / self.k
        for card in self.cards:
            x1, y1, x2, y2 = card["rect"]
            if x1 <= bx <= x2 and y1 <= by <= y2:
                return card
        return None

    def on_motion(self, event):
        card = self.hit(event)
        if card is self.hovered:
            return
        if self.hovered is not None:
            self.cv.itemconfig(self.hovered["bg"], fill=CARD)
        self.hovered = card
        if card is not None:
            self.cv.itemconfig(card["bg"], fill=HOVER)
            if card["locked"]:
                name = t(f"ach.{card['req']}.name")
                self.cv.itemconfig("hint", text=t("looks.unlock_at", name=name),
                                   fill=GOLD)
            else:
                self.cv.itemconfig("hint", text=t("looks.hint"), fill=MUTED)
        self.cv.config(cursor="hand2" if card is not None else "")

    def on_leave(self, event=None):
        if self.hovered is not None:
            self.cv.itemconfig(self.hovered["bg"], fill=CARD)
            self.hovered = None
        self.cv.itemconfig("hint", text=t("looks.hint"), fill=MUTED)
        self.cv.config(cursor="")

    def on_click(self, event):
        card = self.hit(event)
        if card is None or card["locked"]:
            return
        self.select(card["kind"], card["id"])

    def select(self, kind, item_id):
        current = self.pet.hat if kind == "hat" else self.pet.glasses
        new = item_id or ""
        if new == current:
            return
        if kind == "hat":
            self.pet.hat = new
        else:
            self.pet.glasses = new
        if new:
            self.pet.stats["dress"] += 1
        self.pet.pet_sig = None
        self.pet.save()
        self.pet.check_achievements()
        self.render()
        if self.hovered is not None:
            self.cv.itemconfig(self.hovered["bg"], fill=HOVER)
        self.on_leave()

    # ---------------------------------------------------------------- refresh

    def loop(self):
        try:
            if not self.winfo_exists():
                return
            self.title(t("window.looks_title", name=self.pet.name))
            self.render()
            self.after(600, self.loop)
        except tk.TclError:
            pass

    def on_destroy(self, event):
        if event.widget is self:
            self.pet.looks_win = None
