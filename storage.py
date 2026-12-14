import json
import math
import os
import shutil
import sys

from log import appdata_folder

if getattr(sys, "frozen", False):
    FOLDER = os.path.dirname(os.path.abspath(sys.executable))
else:
    FOLDER = os.path.dirname(os.path.abspath(__file__))

LOCAL = os.path.join(FOLDER, "clawd_state.json")
APPDATA = os.path.join(appdata_folder(), "clawd_state.json")

DEFAULTS = {
    "version": 5,
    "name": "clawd",
    "language": "en",
    "topmost": True,
    "size": "m",
    "season": "off",
    "hat": "",
    "glasses": "",
    "updates": True,
    "last_version": "",
    "streak": 0,
    "streak_day": "",
    "pets": 0,
    "throws": 0,
    "feeds": 0,
    "dances": 0,
    "walls": 0,
    "rides": 0,
    "renames": 0,
    "dress": 0,
    "sleep": 0.0,
    "uptime": 0.0,
    "distance": 0.0,
    "x": 300.0,
    "y": 0.0,
    "achievements": {},
    "games": 0,
    "games_fishing": 0,
    "games_hopper": 0,
    "games_golf": 0,
    "best_fishing": 0,
    "best_hopper": 0,
    "best_golf": 0,
    "fish_caught": 0,
    "cookies": 0,
    "holes": 0,
}


def _convert(default, value):
    if isinstance(default, bool):
        return bool(value)
    if isinstance(default, float):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return default
        return number if math.isfinite(number) else default
    if isinstance(default, int):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default
    if isinstance(default, str):
        return value if isinstance(value, str) else default
    if isinstance(default, dict):
        if not isinstance(value, dict):
            return dict(default)
        return {str(k): str(v) for k, v in value.items()}
    return default


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict):
        return None
    data = dict(DEFAULTS)
    for key, default in DEFAULTS.items():
        if key in raw:
            data[key] = _convert(default, raw[key])
    name = str(data.get("name", "")).strip()
    data["name"] = name[:24] if name else DEFAULTS["name"]
    if data["language"] not in ("en", "ru"):
        data["language"] = DEFAULTS["language"]
    if data["size"] not in ("s", "m", "l"):
        data["size"] = DEFAULTS["size"]
    if data["season"] not in ("off", "auto", "winter", "spring", "summer", "autumn"):
        data["season"] = DEFAULTS["season"]
    return data


def load_state():
    """Try the live file, its backup, then the APPDATA copies."""
    for path in (LOCAL, LOCAL + ".bak", APPDATA, APPDATA + ".bak"):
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
    """Write both the portable copy and the APPDATA mirror (best effort)."""
    saved = False
    for path in (LOCAL, APPDATA):
        try:
            _write(path, data)
            saved = True
        except OSError:
            continue
    return saved
