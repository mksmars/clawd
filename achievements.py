"""Achievement definitions.

Each entry has an id (used as a translation key and in the state file), an
icon name from ui.ICONS, a value function reading the pet and a target.
An achievement is unlocked as soon as value(pet) >= target.
"""


def _level(pet):
    return pet.level_info()[0]


def _streak(pet):
    return pet.streak


def _dress(pet):
    return pet.stats["dress"]


def _all_games(pet):
    return min(pet.stats["games_fishing"], pet.stats["games_hopper"],
               pet.stats["games_golf"])


ACHIEVEMENTS = [
    # Petting
    {"id": "first_pet", "icon": "heart", "value": lambda p: p.stats["pets"], "target": 1},
    {"id": "pet_100", "icon": "heart", "value": lambda p: p.stats["pets"], "target": 100},
    {"id": "pet_500", "icon": "heart", "value": lambda p: p.stats["pets"], "target": 500},
    # Feeding
    {"id": "first_feed", "icon": "cookie", "value": lambda p: p.stats["feeds"], "target": 1},
    {"id": "feed_50", "icon": "cookie", "value": lambda p: p.stats["feeds"], "target": 50},
    {"id": "feed_100", "icon": "cookie", "value": lambda p: p.stats["feeds"], "target": 100},
    # Throwing
    {"id": "first_throw", "icon": "ball", "value": lambda p: p.stats["throws"], "target": 1},
    {"id": "throw_50", "icon": "ball", "value": lambda p: p.stats["throws"], "target": 50},
    {"id": "throw_200", "icon": "ball", "value": lambda p: p.stats["throws"], "target": 200},
    # Walking
    {"id": "walk_100m", "icon": "foot", "value": lambda p: p.stats["distance"], "target": 4000},
    {"id": "walk_1000m", "icon": "foot", "value": lambda p: p.stats["distance"], "target": 40000},
    # Time together
    {"id": "time_1h", "icon": "clock", "value": lambda p: p.stats["uptime"], "target": 3600},
    {"id": "time_10h", "icon": "clock", "value": lambda p: p.stats["uptime"], "target": 36000},
    {"id": "time_50h", "icon": "clock", "value": lambda p: p.stats["uptime"], "target": 180000},
    # Sleep
    {"id": "sleep_1h", "icon": "moon", "value": lambda p: p.stats["sleep"], "target": 3600},
    {"id": "sleep_10h", "icon": "moon", "value": lambda p: p.stats["sleep"], "target": 36000},
    # Level
    {"id": "level_5", "icon": "trophy", "value": _level, "target": 5},
    {"id": "level_10", "icon": "trophy", "value": _level, "target": 10},
    {"id": "level_15", "icon": "trophy", "value": _level, "target": 15},
    # Dancing
    {"id": "dance_10", "icon": "star", "value": lambda p: p.stats["dances"], "target": 10},
    {"id": "dance_50", "icon": "star", "value": lambda p: p.stats["dances"], "target": 50},
    # Walls
    {"id": "wall_1", "icon": "flag", "value": lambda p: p.stats["walls"], "target": 1},
    {"id": "wall_25", "icon": "flag", "value": lambda p: p.stats["walls"], "target": 25},
    # Window rides
    {"id": "ride_1", "icon": "wind", "value": lambda p: p.stats["rides"], "target": 1},
    {"id": "ride_25", "icon": "wind", "value": lambda p: p.stats["rides"], "target": 25},
    # Renames
    {"id": "rename_1", "icon": "star", "value": lambda p: p.stats["renames"], "target": 1},
    {"id": "rename_5", "icon": "star", "value": lambda p: p.stats["renames"], "target": 5},
    # Outfits
    {"id": "first_dress", "icon": "hat", "value": _dress, "target": 1},
    # Daily streak
    {"id": "streak_3", "icon": "flame", "value": _streak, "target": 3},
    {"id": "streak_7", "icon": "flame", "value": _streak, "target": 7},
    {"id": "streak_30", "icon": "flame", "value": _streak, "target": 30},
    # Arcade
    {"id": "first_game", "icon": "star", "value": lambda p: p.stats["games"], "target": 1},
    {"id": "games_25", "icon": "trophy", "value": lambda p: p.stats["games"], "target": 25},
    {"id": "all_games", "icon": "trophy", "value": _all_games, "target": 1},
    {"id": "fish_10", "icon": "ball", "value": lambda p: p.stats["fish_caught"], "target": 10},
    {"id": "fish_50", "icon": "ball", "value": lambda p: p.stats["fish_caught"], "target": 50},
    {"id": "cookies_25", "icon": "cookie", "value": lambda p: p.stats["cookies"], "target": 25},
    {"id": "cookies_100", "icon": "cookie", "value": lambda p: p.stats["cookies"], "target": 100},
    {"id": "hole_1", "icon": "flag", "value": lambda p: p.stats["holes"], "target": 1},
    {"id": "hole_9", "icon": "flag", "value": lambda p: p.stats["holes"], "target": 9},
]

ACHIEVEMENT_IDS = tuple(a["id"] for a in ACHIEVEMENTS)

TIMED = ("time_1h", "time_10h", "time_50h", "sleep_1h", "sleep_10h")
WALK = ("walk_100m", "walk_1000m")
PIXELS_PER_METRE = 40.0


def goal(pet, achievement):
    """Current and target values in display units: counts, metres or hours."""
    try:
        value = float(achievement["value"](pet))
    except (KeyError, TypeError, ValueError, AttributeError):
        value = 0.0
    target = float(achievement["target"])
    if achievement["id"] in WALK:
        return value / PIXELS_PER_METRE, target / PIXELS_PER_METRE
    if achievement["id"] in TIMED:
        return value / 3600.0, target / 3600.0
    return value, target


def progress(pet, achievement):
    value, target = goal(pet, achievement)
    if target <= 0:
        return 1.0
    return max(0.0, min(1.0, value / target))
