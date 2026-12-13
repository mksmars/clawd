import os
import sys
import tkinter as tk

from sprites import BODY, COL, LEGS

BG = "#0e1117"
PANEL = "#151a21"
CARD = "#171c24"
ELEVATED = "#1c222c"
HOVER = "#1e2531"
BORDER = "#232b36"
TEXT = "#eef2f8"
MUTED = "#8b95a7"
FAINT = "#5a6374"
ACCENT = "#da7756"
ACCENT_HOVER = "#e68d70"
GOLD = "#e9c46a"
LOCKED = "#3a4150"
TRACK = "#242b36"

ICONS = {
    "heart": (["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"], "#F2545B"),
    "ball": (["0011100", "0111110", "1111111", "1111111", "1111111", "0111110", "0011100"], ACCENT),
    "cookie": (["0011100", "0111110", "1110111", "1111111", "1101111", "0111110", "0011100"], "#C98A4B"),
    "moon": (["0011000", "0111000", "1110000", "1100000", "1110000", "0111000", "0011000"], "#A9D6FF"),
    "clock": (["0011100", "0111110", "1110111", "1110011", "1110111", "0111110", "0011100"], "#8FD3C7"),
    "foot": (["0011000", "0111100", "0111100", "0011100", "0011000", "0110000", "1100000"], "#B7B7C9"),
    "flag": (["0011000", "0111100", "0111100", "0011000", "0011000", "0011000", "0111000"], "#9B8CFF"),
    "trophy": (["1111111", "1111111", "0111110", "0011100", "0011100", "0011100", "0111110"], GOLD),
    "star": (["0001000", "0001000", "0111110", "0011100", "0110110", "0100010", "0000000"], GOLD),
    "wind": (["0000000", "1111000", "0000110", "0000000", "1111100", "0000000", "0011100"], "#8FD3C7"),
    "flame": (["0011000", "0111100", "0111110", "1111111", "1111111", "0111110", "0011100"], "#F08A3C"),
    "hat": (["0011100", "0011100", "1111111", "1111111", "0000000", "0000000", "0000000"], ACCENT),
    "lock": (["0011100", "0100010", "0100010", "1111111", "1101011", "1101011", "1111111"], FAINT),
}


def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def ui_scale(widget):
    try:
        return max(1.0, widget.winfo_fpixels("1i") / 96.0)
    except tk.TclError:
        return 1.0


def rounded_points(x1, y1, x2, y2, r):
    r = max(1, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    return [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2,
        x1 + r, y2, x1, y2, x1, y2 - r,
        x1, y1 + r, x1, y1, x1 + r, y1,
    ]


def round_rect(cv, x1, y1, x2, y2, r, fill, outline="", width=1, tags=()):
    return cv.create_polygon(
        rounded_points(x1, y1, x2, y2, r),
        smooth=True,
        splinesteps=24,
        fill=fill,
        outline=outline,
        width=width,
        tags=tags,
    )


def pet_grid(frame, look=0, look_y=0, asleep=False):
    rows = [list(row) for row in BODY + LEGS[frame]]
    row = 1 + look_y
    lx, rx = 3 + look, 8 + look
    if 0 <= row < len(rows):
        if asleep:
            for i in (lx, lx + 1, rx, rx + 1):
                if 0 <= i < len(rows[row]):
                    rows[row][i] = "K"
        else:
            for i in (lx, rx):
                if 0 <= i < len(rows[row]):
                    rows[row][i] = "K"
    return ["".join(row) for row in rows]


def rotate_grid(grid, clockwise):
    rows, cols = len(grid), len(grid[0])
    if clockwise:
        return ["".join(grid[rows - 1 - nc][nr] for nc in range(rows))
                for nr in range(cols)]
    return ["".join(grid[nc][cols - 1 - nr] for nc in range(rows))
            for nr in range(cols)]


def draw_grid(cv, grid, x, y, scale, tags=(), skip=(), shear=0.0):
    for j, row in enumerate(grid):
        shift = int(round(shear * (j - 3.5))) if shear else 0
        for i, ch in enumerate(row):
            if ch in COL and (i, j) not in skip:
                cv.create_rectangle(
                    x + (i + shift) * scale, y + j * scale,
                    x + (i + shift + 1) * scale, y + (j + 1) * scale,
                    fill=COL[ch], outline="", tags=tags,
                )


def draw_icon(cv, pattern, color, x, y, p, tags=()):
    for j, row in enumerate(pattern):
        for i, ch in enumerate(row):
            if ch == "1":
                cv.create_rectangle(
                    x + i * p, y + j * p,
                    x + (i + 1) * p, y + (j + 1) * p,
                    fill=color, outline="", tags=tags,
                )


def draw_check(cv, cx, cy, size, color, tags=(), width=2):
    return cv.create_line(
        cx - size, cy,
        cx - size * 0.25, cy + size * 0.7,
        cx + size, cy - size * 0.8,
        fill=color, width=width, capstyle="round", joinstyle="round",
        tags=tags,
    )


def rotate_cell(col, row, clockwise, cols=12, rows=8):
    """Map a grid cell through the same rotation used for the pet sprite."""
    if clockwise:
        return rows - 1 - row, col
    return row, cols - 1 - col


def draw_cells(cv, cells, ox, oy, s, tags=(), clockwise=None):
    """Draw (col, row, color) cells, optionally rotated around the grid."""
    for col, row, color in cells:
        if clockwise is not None:
            col, row = rotate_cell(col, row, clockwise)
        cv.create_rectangle(
            ox + col * s, oy + row * s,
            ox + (col + 1) * s, oy + (row + 1) * s,
            fill=color, outline="", tags=tags,
        )


def draw_chevron(cv, cx, cy, size, color, tags=(), width=2):
    return cv.create_line(
        cx - size * 0.35, cy - size,
        cx + size * 0.35, cy,
        cx - size * 0.35, cy + size,
        fill=color, width=width, capstyle="round", joinstyle="round",
        tags=tags,
    )


def draw_pet(cv, cx, bottom, scale, look=0, frame=0, tags=()):
    grid = pet_grid(frame, look)
    draw_grid(cv, grid, cx - 6 * scale, bottom - 8 * scale, scale, tags)


def fmt_time(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"
