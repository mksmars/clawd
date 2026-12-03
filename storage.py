import json
import os
import sys

if getattr(sys, "frozen", False):
    FOLDER = os.path.dirname(os.path.abspath(sys.executable))
else:
    FOLDER = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(FOLDER, "clawd_state.json")

DEFAULTS = {
    "name": "clawd",
    "pets": 0,
    "throws": 0,
    "feeds": 0,
    "games": 0,
    "best": 0,
    "sleep": 0.0,
    "uptime": 0.0,
    "distance": 0.0,
    "x": 300.0,
    "y": 0.0,
}


def load_state():
    data = dict(DEFAULTS)
    try:
        with open(PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return data
    if not isinstance(raw, dict):
        return data
    for key, default in DEFAULTS.items():
        if key not in raw:
            continue
        value = raw[key]
        try:
            if isinstance(default, float):
                data[key] = float(value)
            elif isinstance(default, int):
                data[key] = int(value)
            elif isinstance(default, str):
                data[key] = str(value)
        except (TypeError, ValueError):
            pass
    return data


def save_state(data):
    merged = dict(DEFAULTS)
    for key in DEFAULTS:
        if key in data:
            merged[key] = data[key]
    tmp = PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
        os.replace(tmp, PATH)
    except OSError:
        pass
