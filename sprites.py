from platforms import dpi_scale

SCALE = dpi_scale()
KEY = "#ff00ff"
COL = {"O": "#DA7756", "K": "#000000"}

BASE = 7
SIZES = {"s": 0.8, "m": 1.0, "l": 1.25}
DEFAULT_SIZE = "m"

S = W = H = CW = CH = OX = OY = 0

BODY = [
    "..OOOOOOOO..",
    "..OOOOOOOO..",
    "OOOOOOOOOOOO",
    "OOOOOOOOOOOO",
    "..OOOOOOOO..",
    "..OOOOOOOO..",
]

LEGS = [
    ["..O.O..O.O..",
     "..O.O..O.O.."],
    ["...OO..OO...",
     "...OO..OO..."],
]

PATTERNS = {
    "heart": (["01010", "11111", "11111", "01110", "00100"], "#F2545B", 2),
    "z": (["111", "001", "010", "100", "111"], "#A9D6FF", 3),
    "wind": (["111"], "#8FB6D9", 2),
    "alert": (["010", "010", "010", "000", "010"], "#F2C14E", 2),
    "dust": (["11", "11"], "#9A9AAE", 2),
    "confetti": (["1"], "#FFFFFF", 3),
}


def set_size(code=DEFAULT_SIZE):
    """Resize the sprite but keep the window at its largest footprint.

    The canvas is always laid out for the largest pet, so switching size
    never has to rebuild the window or move it on screen.
    """
    global S, W, H, CW, CH, OX, OY
    factor = SIZES.get(code, SIZES[DEFAULT_SIZE])
    big = max(4, int(round(BASE * SCALE * SIZES["l"])))
    S = max(4, int(round(BASE * SCALE * factor)))
    W, H = 12 * S, 8 * S
    CW, CH = 12 * big + 160, 8 * big + 190
    OX, OY = (CW - W) // 2, CH - H


set_size()
