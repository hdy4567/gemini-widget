"""
The sky of the Orca Bridge widget: one look for each hour of the day.

KEYS are hand-picked looks; the hours between two of them are mixed. look(hour) returns the colours of one hour
and where the sun or the moon stands. No drawing here, see orca_render.py.
"""

import math
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional, Tuple

Color = Tuple[int, int, int]
Stops = Tuple[Tuple[float, Color], ...]

SKY_AT = (0.0, 0.55, 1.0)           # top, behind the text, horizon
SEA_AT = (0.0, 0.10, 0.42, 1.0)     # surface .. bottom of the card

SUNRISE, SUNSET = 6, 18             # first and last hour with the sun in the picture
MOONRISE, MOONSET = 20, 4

# The "next" button goes through these only, neighbouring hours look too much alike: (first hour it stands for, picture)
SCENES = ((6, 6), (8, 12), (17, 17), (18, 18), (19, 19), (21, 23))

# hour: (sky, far ridge, near ridge, snow, sea, foam, stars)
KEYS = {
    0: (((10, 16, 38), (22, 34, 66), (46, 62, 98)), (38, 50, 82), (22, 32, 56), (120, 138, 174),
        ((26, 48, 76), (18, 36, 60), (11, 24, 42), (6, 14, 28)), (170, 192, 218), 1.0),
    4: (((20, 28, 58), (40, 50, 88), (92, 92, 128)), (60, 68, 104), (34, 42, 72), (140, 150, 184),
        ((36, 60, 88), (24, 44, 70), (14, 30, 50), (8, 18, 34)), (184, 198, 220), 0.8),
    5: (((44, 54, 96), (72, 68, 108), (214, 150, 146)), (102, 92, 128), (62, 62, 98), (196, 170, 190),
        ((86, 88, 112), (48, 64, 92), (24, 42, 66), (12, 24, 42)), (222, 206, 212), 0.3),
    6: (((146, 166, 198), (212, 184, 196), (252, 204, 172)), (160, 152, 178), (106, 112, 146), (244, 222, 220),
        ((112, 112, 124), (56, 78, 100), (24, 48, 70), (13, 32, 50)), (250, 234, 222), 0.0),
    8: (((136, 178, 212), (184, 206, 222), (240, 226, 208)), (152, 172, 196), (100, 126, 154), (246, 244, 244),
        ((70, 120, 142), (36, 82, 106), (17, 50, 72), (12, 35, 53)), (248, 246, 240), 0.0),
    12: (((112, 174, 222), (158, 204, 234), (216, 236, 244)), (144, 176, 204), (88, 126, 158), (250, 252, 254),
         ((54, 130, 156), (28, 86, 112), (14, 52, 75), (12, 37, 55)), (250, 252, 252), 0.0),
    16: (((138, 176, 208), (196, 204, 206), (250, 224, 172)), (164, 168, 182), (106, 122, 146), (252, 240, 220),
         ((96, 124, 132), (42, 78, 98), (20, 48, 70), (13, 34, 52)), (252, 244, 226), 0.0),
    17: (((164, 180, 200), (244, 214, 164), (255, 220, 130)), (176, 146, 156), (108, 98, 128), (255, 228, 196),
         ((136, 112, 108), (64, 70, 92), (27, 44, 69), (15, 29, 48)), (255, 236, 206), 0.0),
    18: (((150, 146, 192), (238, 158, 148), (255, 186, 108)), (172, 116, 136), (98, 72, 106), (255, 210, 182),
         ((158, 98, 94), (82, 62, 84), (34, 40, 67), (16, 26, 46)), (255, 224, 196), 0.0),
    19: (((46, 44, 92), (94, 56, 102), (240, 128, 96)), (112, 70, 108), (60, 46, 82), (214, 150, 158),
         ((112, 70, 88), (60, 50, 80), (28, 34, 60), (12, 20, 38)), (240, 190, 178), 0.15),
    20: (((24, 30, 66), (48, 50, 94), (126, 92, 128)), (70, 66, 106), (38, 42, 74), (156, 146, 184),
         ((52, 62, 92), (32, 46, 74), (17, 30, 52), (8, 18, 34)), (200, 196, 216), 0.6),
    22: (((13, 20, 44), (28, 40, 74), (58, 72, 110)), (44, 56, 90), (26, 36, 62), (128, 144, 180),
         ((30, 52, 82), (20, 40, 65), (12, 26, 45), (7, 16, 30)), (176, 196, 222), 1.0),
}

DARK_INK, LIGHT_INK = (14, 30, 46), (240, 244, 250)
DARK_SOFT, LIGHT_SOFT = (34, 50, 68), (196, 208, 226)
DARK_ALERT, LIGHT_ALERT = (112, 18, 24), (255, 186, 176)


@dataclass(frozen=True)
class Look:
    sky: Stops
    ridge_far: Color
    ridge_near: Color
    snow: Color
    sea: Stops
    foam: Color
    stars: float                    # 0 none .. 1 a clear night
    ink: Color                      # text on the sky
    ink_soft: Color
    alert: Color
    sun: Optional[Tuple[float, float]] = None       # (logical px from the right edge, y)
    moon: Optional[Tuple[float, float]] = None
    sun_color: Color = (255, 250, 232)
    glow: Color = (255, 250, 232)

    @property
    def dark(self) -> bool:
        return self.ink == LIGHT_INK


def mix(a, b, f: float):
    """Mixes numbers, or tuples of them at any depth."""
    if isinstance(a, tuple):
        return tuple(mix(x, y, f) for x, y in zip(a, b))
    value = a + (b - a) * f
    return round(value) if isinstance(a, int) else value


def _path(t: float, first: float, last: float, low: float, high: float) -> Tuple[float, float]:
    """A point on the arc over the orca, beside the text."""
    return first + (last - first) * t, low - (low - high) * math.sin(math.pi * t)


def next_scene(hour: int) -> int:
    """The hour of the next picture that clearly differs from the one of `hour`."""
    now = bisect_right([first for first, _ in SCENES], hour % 24) - 1           # -1, the night, before the first one
    return SCENES[(now + 1) % len(SCENES)][1]


@lru_cache(maxsize=24)
def look(hour: int) -> Look:
    hour %= 24
    hours = sorted(KEYS) + [24]
    start = max(h for h in hours if h <= hour)
    end = min(h for h in hours if h > hour)
    sky, far, near, snow, sea, foam, stars = mix(KEYS[start], KEYS[end % 24], (hour - start) / (end - start))
    dark = sum(sky[1]) < 330
    body = {}
    if SUNRISE <= hour <= SUNSET:
        t = (hour - SUNRISE) / (SUNSET - SUNRISE)
        low = abs(2 * t - 1) ** 2                       # 1 at the horizon, 0 at noon
        body = {"sun": _path(t, 24, 138, 74, 19), "sun_color": mix((255, 252, 238), (255, 240, 200), low),
                "glow": mix((255, 255, 246), (255, 218, 144), low)}
    elif hour >= MOONRISE or hour <= MOONSET:
        t = (hour - MOONRISE) % 24 / ((MOONSET - MOONRISE) % 24)
        body = {"moon": _path(t, 22, 106, 42, 19)}
    return Look(tuple(zip(SKY_AT, sky)), far, near, snow, tuple(zip(SEA_AT, sea)), foam, float(stars),
                LIGHT_INK if dark else DARK_INK, LIGHT_SOFT if dark else DARK_SOFT,
                LIGHT_ALERT if dark else DARK_ALERT, **body)
