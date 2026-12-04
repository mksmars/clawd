S = 7
KEY = "#ff00ff"
COL = {"O": "#DA7756", "K": "#000000"}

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

W, H = 12 * S, 8 * S
CW, CH = W + 160, H + 190
OX, OY = (CW - W) // 2, CH - H

PATTERNS = {
    "heart": (["01010", "11111", "11111", "01110", "00100"], "#F2545B", 2),
    "z": (["111", "001", "010", "100", "111"], "#A9D6FF", 3),
    "wind": (["111"], "#8FB6D9", 2),
    "alert": (["010", "010", "010", "000", "010"], "#F2C14E", 2),
    "dust": (["11", "11"], "#9A9AAE", 2),
    "confetti": (["1"], "#FFFFFF", 3),
}
