"""Cosmetic items: hats and glasses drawn in the pet's pixel grid."""

from ui import draw_cells

HATS = (
    {
        "id": "beanie",
        "req": "first_pet",
        "y": -4,
        "colors": {"R": "#C94C5E", "P": "#F2E6D0"},
        "rows": (
            ".....PP.....",
            "....RRRR....",
            "...RRRRRR...",
            "..RRRRRRRR..",
        ),
    },
    {
        "id": "cap",
        "req": "pet_100",
        "y": -4,
        "colors": {"B": "#4F9EA8", "D": "#3C7C85"},
        "rows": (
            "....BBBB....",
            "...BBBBBB...",
            "..BBBBBBBB..",
            "..DDDDDDDD..",
        ),
    },
    {
        "id": "top_hat",
        "req": "level_10",
        "y": -5,
        "colors": {"H": "#1C1C24", "G": "#E9C46A"},
        "rows": (
            "....HHHH....",
            "....HHHH....",
            "....GGGG....",
            "..HHHHHHHH..",
            "..HHHHHHHH..",
        ),
    },
    {
        "id": "crown",
        "req": "time_10h",
        "y": -3,
        "colors": {"G": "#E9C46A", "W": "#F2545B"},
        "rows": (
            ".G..G..G..G.",
            ".GG.GG.GG.GG",
            "..GGGWWGGG..",
        ),
    },
    {
        "id": "headphones",
        "req": "games_25",
        "y": -3,
        "colors": {"B": "#2A303B", "C": "#4F9EA8"},
        "rows": (
            "BBBBBBBBBBBB",
            "BBBBBBBBBBBB",
            "BB........BB",
            "CC........CC",
            "CC........CC",
        ),
    },
)

GLASSES = (
    {
        "id": "round",
        "req": "level_5",
        "style": "ring",
        "frame": "#C9D1DA",
    },
    {
        "id": "shades",
        "req": "dance_10",
        "style": "fill",
        "frame": "#141419",
        "glint": "#8A93A6",
    },
    {
        "id": "monocle",
        "req": "rename_1",
        "style": "monocle",
        "frame": "#E9C46A",
    },
)


def by_id(items, item_id):
    for item in items:
        if item["id"] == item_id:
            return item
    return None


def hat_cells(item):
    cells = []
    for j, row in enumerate(item["rows"]):
        for i, ch in enumerate(row):
            color = item["colors"].get(ch)
            if color:
                cells.append((i, item["y"] + j, color))
    return cells


def glasses_cells(item, eye_row, lx, rx):
    frame = item["frame"]
    style = item["style"]
    lenses = (rx,) if style == "monocle" else (lx, rx)
    cells = []
    for ex in lenses:
        if style == "fill":
            for dy in (-1, 0):
                for dx in (-1, 0, 1):
                    if eye_row + dy >= 0:
                        cells.append((ex + dx, eye_row + dy, frame))
            if item.get("glint"):
                cells.append((ex - 1, max(0, eye_row - 1), item["glint"]))
        elif style == "monocle":
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if (dx or dy) and eye_row + dy >= 0:
                        cells.append((ex + dx, eye_row + dy, frame))
            for dy in (2, 3, 4):
                cells.append((ex + 1, eye_row + dy, frame))
        else:
            for dy in (-1, 0, 1):
                row = eye_row + dy
                if row < 0:
                    continue
                for dx in (-1, 0, 1):
                    if dx or dy:
                        cells.append((ex + dx, row, frame))
    if len(lenses) > 1 and style == "fill":
        bridge_row = eye_row - 1
        for col in range(lenses[0] + 2, lenses[1] - 1):
            if bridge_row >= 0:
                cells.append((col, bridge_row, frame))
    return cells


def draw_accessories(cv, hat_id, glasses_id, ox, oy, s, look=0, look_y=0,
                     tags=("pet",), clockwise=None):
    hat = by_id(HATS, hat_id)
    if hat:
        draw_cells(cv, hat_cells(hat), ox, oy, s, tags=tags,
                   clockwise=clockwise)
    glasses = by_id(GLASSES, glasses_id)
    if glasses:
        eye_row = 1 + look_y
        cells = glasses_cells(glasses, eye_row, 3 + look, 8 + look)
        draw_cells(cv, cells, ox, oy, s, tags=tags, clockwise=clockwise)
