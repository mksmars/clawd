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


def draw_pet(cv, cx, bottom, scale, look=0, frame=0, tags=()):
    x0 = cx - 6 * scale
    y0 = bottom - 8 * scale
    for j, row in enumerate(BODY + LEGS[frame]):
        for i, ch in enumerate(row):
            if ch in COL:
                cv.create_rectangle(
                    x0 + i * scale, y0 + j * scale,
                    x0 + (i + 1) * scale, y0 + (j + 1) * scale,
                    fill=COL[ch], outline="", tags=tags,
                )
    for i in (3 + look, 8 + look):
        cv.create_rectangle(
            x0 + i * scale, y0 + scale,
            x0 + (i + 1) * scale, y0 + 2 * scale,
            fill=COL["K"], outline="", tags=tags,
        )


def fmt_time(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"
