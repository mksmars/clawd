import os
import sys

from sprites import BODY, COL, LEGS

BG = "#12121b"
PANEL = "#1b1b29"
CARD = "#212131"
TEXT = "#f3f3f8"
MUTED = "#8b8ba7"
ACCENT = "#DA7756"
GOLD = "#F2C14E"


def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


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
