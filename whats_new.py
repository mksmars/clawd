"""A small window that shows the changelog entry for one version."""

import re
import tkinter as tk

from i18n import t
from platforms import style_window
from ui import (
    ACCENT,
    BG,
    FAINT,
    GOLD,
    MUTED,
    TEXT,
    resource_path,
    round_rect,
    ui_scale,
)
from updates import RELEASES_PAGE, open_url


def changelog_section(version):
    """Return the raw markdown body of one changelog entry, or None."""
    try:
        with open(resource_path("CHANGELOG.md"), "r", encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    pattern = re.compile(
        r"^##\s*\[" + re.escape(version) + r"\][^\n]*\n(.*?)(?=^##\s|\Z)",
        re.S | re.M,
    )
    match = pattern.search(text)
    if not match:
        return None
    return match.group(1).strip()


class WhatsNewWindow(tk.Toplevel):
    def __init__(self, pet, version):
        super().__init__(pet.root)
        self.pet = pet
        self.title(t("updates.news_title", version=version))
        self.configure(bg=BG)
        self.resizable(False, False)
        self.attributes("-topmost", True)
        try:
            self.iconbitmap(resource_path("clawd.ico"))
        except tk.TclError:
            pass

        k = ui_scale(self)
        self.k = k
        w, h = int(520 * k), int(430 * k)
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{max((sw - w) // 2, 0)}+{max((sh - h) // 2 - 30, 0)}")

        body = tk.Frame(self, bg=BG)
        body.grid(row=0, column=0, sticky="nsew", padx=int(20 * k),
                  pady=(int(16 * k), int(8 * k)))
        text = tk.Text(
            body, bg=BG, fg=TEXT, bd=0, highlightthickness=0, wrap="word",
            font=("Segoe UI", 10), padx=2, pady=2, cursor="arrow",
            insertbackground=BG, selectbackground=ACCENT,
            selectforeground="#ffffff", height=1,
        )
        bar = tk.Canvas(body, width=int(6 * k), bg=BG, highlightthickness=0)
        bar.pack(side="right", fill="y", padx=(int(6 * k), 0))
        text.pack(side="left", fill="both", expand=True)
        self.text = text
        self.bar = bar
        text.tag_configure("head", foreground=GOLD,
                           font=("Segoe UI", 10, "bold"),
                           spacing1=int(10 * k), spacing3=int(4 * k))
        text.tag_configure("item", lmargin1=int(6 * k), lmargin2=int(20 * k),
                           spacing3=int(4 * k))
        text.tag_configure("sub", lmargin1=int(26 * k), lmargin2=int(38 * k),
                           foreground=MUTED, spacing3=int(3 * k))
        text.tag_configure("body", spacing3=int(3 * k))
        notes = changelog_section(version)
        if notes is None:
            text.insert("end", t("updates.news_missing"), "body")
        else:
            self.fill(text, notes)
        text.config(state="disabled")
        text.yview_moveto(0)
        text.configure(yscrollcommand=self.on_scroll)
        bar.bind("<Configure>", lambda e: self.on_scroll(*text.yview()))
        bar.bind("<Button-1>", self.scroll_jump)
        bar.bind("<B1-Motion>", self.scroll_jump)
        bar.bind("<MouseWheel>", self.on_wheel)
        text.bind("<MouseWheel>", self.on_wheel)
        text.bind("<Prior>", self.page_up)
        text.bind("<Next>", self.page_down)
        self.bind("<Prior>", self.page_up)
        self.bind("<Next>", self.page_down)
        self.bind("<MouseWheel>", self.on_wheel)

        link = tk.Label(self, text=t("updates.open_page"), bg=BG, fg=ACCENT,
                        cursor="hand2", font=("Segoe UI", 9, "bold"),
                        borderwidth=0, highlightthickness=0)
        link.grid(row=1, column=0, sticky="w", padx=int(22 * k),
                  pady=(0, int(14 * k)))
        link.bind("<Button-1>", lambda e: open_url(RELEASES_PAGE))

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.update_idletasks()
        style_window(self, BG, TEXT)
        self.bind("<Escape>", lambda e: self.destroy())

    def on_scroll(self, first, last):
        bar = self.bar
        bar.delete("all")
        first, last = float(first), float(last)
        if last - first >= 0.999:
            return
        height = bar.winfo_height()
        if height <= 1:
            return
        width = max(2, int(6 * self.k))
        round_rect(bar, 0, max(0.0, first * height), width,
                   min(float(height), last * height), width / 2, FAINT)

    def scroll_jump(self, event):
        height = self.bar.winfo_height()
        if height > 1:
            self.text.yview_moveto(max(0.0, min(1.0, event.y / height)))
        return "break"

    def on_wheel(self, event):
        self.text.yview_scroll(-1 if event.delta > 0 else 1, "units")
        return "break"

    def page_up(self, event):
        self.text.yview_scroll(-1, "pages")
        return "break"

    def page_down(self, event):
        self.text.yview_scroll(1, "pages")
        return "break"

    @staticmethod
    def fill(text, raw):
        for line in raw.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            clean = stripped.replace("**", "").replace("`", "")
            if stripped.startswith("### "):
                text.insert("end", clean[4:].upper() + "\n", "head")
            elif line.startswith("  - "):
                text.insert("end", "◦  " + clean[2:] + "\n", "sub")
            elif stripped.startswith("- "):
                text.insert("end", "•  " + clean[2:] + "\n", "item")
            else:
                text.insert("end", clean + "\n", "body")
