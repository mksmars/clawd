import json
import os
import shutil
import sys

if getattr(sys, "frozen", False):
    FOLDER = os.path.dirname(os.path.abspath(sys.executable))
else:
    FOLDER = os.path.dirname(os.path.abspath(__file__))
LOCAL = os.path.join(FOLDER, "clawd_state.json")
APPDATA = os.path.join(
    os.environ.get("APPDATA", FOLDER), "Clawd", "clawd_state.json"
)

DEFAULTS = {
    "version": 3,
    "name": "clawd",
    "pets": 0,
    "throws": 0,
    "feeds": 0,
    "holes": 0,
    "best_hole": 0,
    "golf_strokes": 0,
    "sleep": 0.0,
    "uptime": 0.0,
    "distance": 0.0,
    "x": 300.0,
    "y": 0.0,
}


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict):
        return None
    data = dict(DEFAULTS)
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


def load_state():
    for path in (LOCAL, APPDATA):
        try:
            data = _read(path)
        except (OSError, ValueError):
            continue
        if data is not None:
            return data
    return dict(DEFAULTS)


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    merged = dict(DEFAULTS)
    for key in DEFAULTS:
        if key in data:
            merged[key] = data[key]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
    if os.path.exists(path):
        try:
            shutil.copyfile(path, path + ".bak")
        except OSError:
            pass
    os.replace(tmp, path)


def save_state(data):
    for path in (LOCAL, APPDATA):
        try:
            _write(path, data)
            return
        except OSError:
            continue
