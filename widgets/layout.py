"""
First-run placement shared by all widgets.

default_layout.json (committed) holds a snapshot of the widgets' arrangement.
On a computer with no saved position yet, the widgets are placed as one group:
the gaps between them stay exactly as in the snapshot, and the group as a whole
sits at the same relative spot of the screen (e.g. upper right), whatever the
resolution. Once a widget is moved, its own saved x/y wins.

The snapshot follows the widgets: every time one saves its position, sync() updates it.
"""

import json
import os

import app_paths
import logger

LAYOUT_FILE = os.path.join(app_paths.APP_DIR, "default_layout.json")

# key -> (settings file, default size when the settings hold none)
WIDGETS = {
    "gemini": ("settings.json", (320, 240)),
    "earth": ("earth_settings.json", (320, 284)),
    "dev": ("dev_settings.json", (320, 284)),
    "photo": ("photo_settings.json", (320, 240)),
    "orca": ("orca_settings.json", (320, 284)),
}


def load() -> dict:
    try:
        with open(LAYOUT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def default_size(key: str, fallback: tuple) -> tuple:
    item = load().get("widgets", {}).get(key)
    return (item["width"], item["height"]) if item else fallback


def compute(data: dict, key: str, screen_w: int, screen_h: int):
    """(x, y) of widget `key` on a screen_w x screen_h screen, or None if not in the snapshot."""
    items = data.get("widgets", {})
    if key not in items:
        return None

    def axis(pos, size, base_screen, screen):
        start = min(i[pos] for i in items.values())
        length = max(i[pos] + i[size] for i in items.values()) - start
        base_free = base_screen - length
        ratio = max(0.0, min(1.0, start / base_free)) if base_free > 0 else 0.0
        origin = round(max(0, screen - length) * ratio)
        value = origin + items[key][pos] - start
        return max(0, min(value, screen - items[key][size]))  # group larger than the screen

    base_w, base_h = data["screen"]
    return axis("x", "width", base_w, screen_w), axis("y", "height", base_h, screen_h)


def default_position(key: str, screen_w: int, screen_h: int, fallback: tuple) -> tuple:
    return compute(load(), key, screen_w, screen_h) or fallback


def snapshot(screen_w: int, screen_h: int) -> dict:
    """Current arrangement from the widgets' saved settings. A widget that has never
    saved a position (new computer) counts as standing at its default one, so moving
    one widget doesn't drop the others from the layout."""
    old = load()
    widgets = {}
    for key, (name, size) in WIDGETS.items():
        try:
            with open(app_paths.data_file(name), "r", encoding="utf-8") as f:
                s = json.load(f)
        except (OSError, ValueError):
            s = {}
        w, h = default_size(key, size)
        x, y = s.get("x"), s.get("y")
        if x is None or y is None:
            pos = compute(old, key, screen_w, screen_h)
            if pos is None:
                continue
            x, y = pos
        widgets[key] = {"x": x, "y": y, "width": s.get("width", w),
                        "height": s.get("height", h)}
    return {"screen": [screen_w, screen_h], "widgets": widgets}


def sync(screen_w: int, screen_h: int) -> None:
    """Called whenever a widget saves its settings: keeps default_layout.json equal to
    the current arrangement. Commit and push the file to share it."""
    data = snapshot(screen_w, screen_h)
    if not data["widgets"] or data == load():
        return
    tmp = f"{LAYOUT_FILE}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        os.replace(tmp, LAYOUT_FILE)  # widgets are separate processes: never expose a half-written file
    except OSError as e:
        logger.warn(f"Failed to update {LAYOUT_FILE}: {e}")
