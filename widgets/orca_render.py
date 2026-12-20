"""
Drawing for the Orca Bridge widget: a winter fjord seen in cross-section.

Above the waterline is the drop zone with one message; below it is Orca's board, one section per column.
The orca shows what is going on:
  Orca app closed  no orca, flat water
  idle             only the back and dorsal fin cruise by
  item held above  it spy-hops: the head rises and looks at what you are bringing

render(view, scale) is pure (no Tk, no I/O) and returns (image, hits). Layout units are logical
pixels; `scale` draws them at the monitor's real resolution. A larger card shows more rows and
longer addresses, the text keeps its size. When the list doesn't fit, its rows first lose their address.

The scene follows the clock: view.hour picks one of 24 looks (orca_sky.py), with the sun or the moon above the orca.
"""

import math
import os
import random
import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import List, Optional, Tuple, Union

from PIL import Image, ImageChops, ImageDraw, ImageFont

from orca_sky import Look, look, mix

WIDTH, HEIGHT = 320, 284            # default card size
MIN_W, MAX_W = 300, 800
MIN_H, MAX_H = 202, 1000
WATER_Y = 98
LIST_TOP = 103
LIST_END = 8                        # room for the resize grip below the last row
BOT_TOP = 91                        # first bot, below the message and its button
BOT_H, BOT_GAP = 25, 3
BOT_MARGIN = 124                    # they end this far from the right edge, beside the orca
MAX_BOTS = 3
HEAD_H = 18                         # heading of a section
ROW_H = 41                          # row with name and address
SLIM_H = 23, 28                     # limits of a row with only the name
RADIUS = 20
TEXT_X = 16                         # message column, it ends TEXT_MARGIN before the right edge
TEXT_MARGIN = 120
ORCA_MARGIN = 70                    # the orca lives this far from the right edge
KEY = (1, 1, 1)                     # colour the window treats as transparent
FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")

PANEL = (14, 34, 48)                # behind the window buttons
ROW_GLOW = (243, 208, 189)          # light on a row that was just added
ROW_TEXT = (240, 244, 245)
ROW_SOFT = (188, 209, 220)
BLACK = (17, 24, 30)
WHITE = (247, 245, 241)
SADDLE = (134, 147, 158)
CALL = (255, 205, 110)              # behind the label of a row that waits for the user
DOTS = {"busy": (122, 205, 245), "new": (140, 226, 160), "bad": (255, 140, 122)}       # in front of the other labels
ROBOTS = [(240, 190, 120), (150, 205, 235), (190, 215, 140), (225, 170, 205)]         # one colour per bot

Box = Tuple[float, float, float, float]


@dataclass
class Row:
    key: str
    name: str
    address: str
    icon: Optional[Image.Image] = None
    note: str = ""                  # not on the board yet: says why, instead of the address
    glow: float = 0.0               # 1 right after it was added, fades to 0
    leaving: float = 0.0            # 0..1 while a row fades out
    progress: float = 0.0           # fills its circle; 1 = done
    tag: str = ""                   # short label before the circle
    tone: str = ""                  # its look: "call" stands out, "" is plain, the others are a key of DOTS
    robot: int = -1                 # number of the bot that made it


@dataclass
class Bot:
    """A bot's place in the sky."""
    key: str
    name: str
    tag: str = ""
    tone: str = ""
    robot: int = -1                 # its number, picks the colour; -1 is no bot but the line for the rest of them


@dataclass
class Section:
    """A column of the board: a heading, and below it the rows unless it is folded."""
    key: str
    name: str
    rows: List[Row] = field(default_factory=list)
    folded: bool = False


@dataclass
class View:
    width: int = WIDTH
    height: int = HEIGHT
    label: str = ""                 # widget name
    title: str = ""
    detail: str = ""
    action: str = ""                # label of the button beside the detail, if any
    alert: bool = False
    quote: bool = False             # the detail is something a bot said: it may take two lines
    bots: List[Bot] = field(default_factory=list)
    sections: List[Section] = field(default_factory=list)
    scroll: int = 0                 # first line of the list that is shown
    held: Optional[float] = None    # 0 top .. 1 bottom: where the pointer holds the scrollbar
    online: bool = True
    hour: int = 6                   # of the day, picks the colours
    phase: float = 0.0              # wave position
    swell: float = 0.0              # 0 calm .. 1 something is happening
    spy: float = 0.0                # 0 cruising .. 1 head fully out of the water
    lean: float = 0.0               # -1 .. 1, head follows the pointer
    nod: float = 0.0                # logical px the head dips
    splash: float = -1.0            # 0..1 progress of a splash, < 0 = none
    controls: bool = False          # the pointer is here: show the buttons
    pinned: bool = False
    on_top: bool = False
    hot: str = ""                   # key of the hit under the pointer

    @property
    def orca_x(self) -> int:
        return self.width - ORCA_MARGIN

    @property
    def lift(self) -> int:
        """How much more sky there is to hold the bots. Everything from the mountains down moves by this."""
        return len(self.bots) * (BOT_H + BOT_GAP) - 2 if self.bots else 0

    @property
    def water_y(self) -> int:
        return WATER_Y + self.lift

    @property
    def list_top(self) -> int:
        return LIST_TOP + self.lift

    @property
    def scene_h(self) -> int:
        return SCENE_H + self.lift

    @property
    def buttons(self) -> bool:
        """They are where the orca's head comes up, so they wait until it is down again."""
        return self.controls and self.spy < 0.5

    @property
    def lines(self) -> List[Union[Section, Row]]:
        """The list from top to bottom: every heading, and the rows that aren't folded away."""
        return [line for section in self.sections for line in (section, *([] if section.folded else section.rows))]

    @property
    def rows(self) -> List[Row]:
        return [line for line in self.lines if isinstance(line, Row)]


# ------------------------------------------------------------------ list layout
def _room(view: View) -> int:
    return view.height - view.list_top - LIST_END


def row_height(view: View) -> int:
    """Rows show name and address if all of them fit that way, otherwise only the name."""
    count, room = len(view.rows), max(0, _room(view) - HEAD_H * len(view.sections))
    if count * ROW_H <= room:
        return ROW_H
    return max(SLIM_H[0], min(SLIM_H[1], room // count))


def _line_heights(view: View) -> List[int]:
    row = row_height(view)
    return [row if isinstance(line, Row) else HEAD_H for line in view.lines]


def last_scroll(view: View) -> int:
    """The scroll position that shows the end of the list; 0 if all of it fits."""
    heights, start = _line_heights(view), 0
    while sum(heights[start:]) > _room(view):
        start += 1
    return start


def bar_span(view: View) -> Optional[Tuple[float, float, float]]:
    """(top of the scrollbar's handle, its length, how far it can travel), or None if the whole list fits."""
    last = last_scroll(view)
    if not last:
        return None
    track = _room(view) - 20                             # stops above the resize grip
    length = max(26.0, track * _room(view) / sum(_line_heights(view)))
    at = min(1.0, view.scroll / last) if view.held is None else view.held
    return view.list_top + (track - length) * at, length, track - length


def scroll_to(view: View, key: str) -> int:
    """The scroll position closest to the current one that shows the row or heading `key`."""
    heights = _line_heights(view)
    index = next((i for i, line in enumerate(view.lines) if line.key == key), None)
    if index is None:
        return view.scroll
    start = min(view.scroll, index)
    while sum(heights[start:index + 1]) > _room(view):
        start += 1
    return start


# ------------------------------------------------------------------ fonts & text
@lru_cache(maxsize=64)
def _font(name: str, px: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(os.path.join(FONT_DIR, name), px)
    except OSError:
        return ImageFont.load_default()


class _Face:
    """Malgun Gothic, except for backslashes: it draws those as a won sign, so Segoe UI fills in."""

    def __init__(self, size: float, s: float, bold: bool = False):
        px = max(6, round(size * s))
        self.ko = _font("malgunbd.ttf" if bold else "malgun.ttf", px)
        self.latin = _font("segoeuib.ttf" if bold else "segoeui.ttf", px)

    def _runs(self, text: str):
        return [(run, self.latin if run == "\\" else self.ko) for run in re.split(r"(\\)", text) if run]

    def width(self, text: str) -> float:
        return sum(font.getlength(run) for run, font in self._runs(text))

    def draw(self, d, x: float, y: float, text: str, fill, anchor: str = "l"):
        """Draws vertically centred on y, from x (anchor "l") or around it ("m")."""
        if anchor == "m":
            x -= self.width(text) / 2
        for run, font in self._runs(text):
            d.text((x, y), run, font=font, fill=fill, anchor="lm")
            x += font.getlength(run)


def fit(text: str, width_of, width: float) -> str:
    """Cuts the end of `text` so it fits `width` pixels. `width_of` measures a string."""
    if width_of(text) <= width:
        return text
    while text and width_of(text + "…") > width:
        text = text[:-1]
    return text.rstrip() + "…"


def fit_address(text: str, width_of, width: float) -> str:
    """Shortens a path by dropping whole folders from its middle; a web address loses its end."""
    if width_of(text) <= width or "\\" not in text:
        return fit(text, width_of, width)
    head, *rest = text.split("\\")
    for start in range(1, len(rest)):
        short = "\\".join([head, "…", *rest[start:]])
        if width_of(short) <= width:
            return short
    return fit(rest[-1], width_of, width)


def two_lines(text: str, width_of, width: float) -> List[str]:
    """Breaks a sentence between two words; what the second line has no room for is cut off."""
    words, first = text.split(" "), ""
    while words and width_of(f"{first} {words[0]}".strip()) <= width:
        first = f"{first} {words.pop(0)}".strip()
    if not first or not words:
        return [fit(text, width_of, width)]
    return [first, fit(" ".join(words), width_of, width)]


def short_address(address: str) -> str:
    """Drops the parts of an address that say nothing: the URL scheme and the home folder."""
    for prefix in ("https://www.", "http://www.", "https://", "http://"):
        if address.lower().startswith(prefix):
            return address[len(prefix):].rstrip("/")
    home = os.path.expanduser("~")
    if address.lower().startswith(home.lower() + os.sep):
        return "~" + address[len(home):]
    return address


# ------------------------------------------------------------------ shapes
def _spline(points, steps: int = 10) -> List[Tuple[float, float]]:
    """Closed Catmull-Rom curve through `points`."""
    n, out = len(points), []
    for i in range(n):
        p0, p1, p2, p3 = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        for j in range(steps):
            t = j / steps
            out.append(tuple(
                0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


SS = 4                              # sprites are drawn this much larger, then reduced


class _Sprite:
    def __init__(self, width: float, height: float, s: float):
        self.s = s * SS
        self.size = (max(1, round(width * s)), max(1, round(height * s)))
        self.image = Image.new("RGBA", (self.size[0] * SS, self.size[1] * SS), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)

    def shape(self, points, fill, smooth: bool = True):
        pts = _spline(points) if smooth else points
        self.draw.polygon([(x * self.s, y * self.s) for x, y in pts], fill=fill)

    def oval(self, cx, cy, rx, ry, angle, fill):
        a = math.radians(angle)
        self.shape([(cx + rx * math.cos(t) * math.cos(a) - ry * math.sin(t) * math.sin(a),
                     cy + rx * math.cos(t) * math.sin(a) + ry * math.sin(t) * math.cos(a))
                    for t in (i * math.tau / 28 for i in range(28))], fill, smooth=False)

    def done(self) -> Image.Image:
        # reduce premultiplied, or the transparent surroundings darken the edges
        return self.image.convert("RGBa").resize(self.size, Image.Resampling.LANCZOS).convert("RGBA")


SPY_W, SPY_H = 72, 118              # head sprite; its nose is at (SPY_NOSE_X, 5)
SPY_NOSE_X = 31


@lru_cache(maxsize=4)
def _spyhop(s: float) -> Image.Image:
    """Head and chest standing upright in the water, belly towards the message on the left."""
    sp = _Sprite(SPY_W, SPY_H, s)
    back = [(31, 5), (39, 7), (48, 15), (55.5, 29), (60.5, 50), (63.5, 76), (65, 126)]
    belly = [(3, 126), (5, 78), (9.5, 52), (15.5, 31), (21, 15), (25.5, 7)]
    sp.shape(back + [(x + 2, y + 1) for x, y in belly], BLACK)      # inset, or black shows along the white edge
    sp.shape([(27, 7), (26.5, 14), (27.5, 22), (29.5, 30), (25.5, 38), (24.5, 54), (22, 78), (20, 126)]
             + belly, WHITE)
    sp.oval(42.5, 43, 4.6, 11.5, -13, WHITE)            # eye patch
    sp.oval(34, 34.5, 1.5, 1.8, 0, (92, 108, 120))      # eye, just off black so it reads as wet
    sp.shape([(9, 84), (20, 80), (27, 92), (24, 112), (12, 122), (4, 112)], BLACK)      # flipper
    return sp.done()


CRUISE_W, CRUISE_H = 128, 62        # back sprite; the waterline crosses it at CRUISE_LINE
CRUISE_LINE = 50


@lru_cache(maxsize=4)
def _cruise(s: float) -> Image.Image:
    """Back and tall dorsal fin gliding to the left."""
    sp = _Sprite(CRUISE_W, CRUISE_H, s)
    sp.shape([(2, 60), (10, 49), (24, 42), (42, 38), (62, 37), (84, 40), (106, 47), (126, 60), (64, 66)], BLACK)
    sp.shape([(50, 40), (56, 29), (61.5, 15), (67, 4), (71, 1.5), (72, 8), (71.5, 20), (74, 31), (81, 42)], BLACK)
    sp.shape([(80, 41), (90, 42.5), (101, 47.5), (99, 50), (88, 47.5), (80, 44)], SADDLE)
    sp.oval(20, 49.5, 7, 2.5, -12, WHITE)
    return sp.done()


# ------------------------------------------------------------------ backdrop
def _pixels(w: int, h: int, s: float) -> Tuple[int, int]:
    return round(w * s), round(h * s)


def _ramp(stops, t: float) -> Tuple[int, int, int]:
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0)
            return tuple(round(a + (b - a) * f) for a, b in zip(c0, c1))
    return stops[-1][1]


def _gradient(size: Tuple[int, int], stops) -> Image.Image:
    strip = Image.new("RGB", (1, size[1]))
    strip.putdata([_ramp(stops, y / max(1, size[1] - 1)) for y in range(size[1])])
    return strip.resize(size)


def _ridge(points, color, w: int, s: float, snow: float, white) -> Image.Image:
    """Mountain silhouette standing on the waterline, with snow on the peaks above `snow`."""
    base, k = WATER_Y + 8, s * 2
    points = [(x * w / WIDTH, y) for x, y in points]
    size = _pixels(w, base, s)
    layer = Image.new("RGBA", (size[0] * 2, size[1] * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(x * k, y * k) for x, y in points] + [(w * k + 2, base * k), (0, base * k)], fill=color)
    for (x0, y0), (x1, y1), (x2, y2) in zip(points, points[1:], points[2:]):
        if y1 < y0 and y1 < y2 and y1 < snow:
            lx = x1 + (x0 - x1) * min(1, (snow - y1) / (y0 - y1))
            rx = x1 + (x2 - x1) * min(1, (snow - y1) / (y2 - y1))
            d.polygon([(x * k, y * k) for x, y in (
                (x1, y1), (rx, snow), (x1 + (rx - x1) * .35, snow - 2.5), (x1, snow + 1.5),
                (x1 - (x1 - lx) * .45, snow - 2), (lx, snow))], fill=white)
    return layer.resize(size, Image.Resampling.LANCZOS)


FAR = [(0, 88), (26, 80), (52, 86), (84, 76), (112, 85), (150, 79), (186, 87), (220, 74), (252, 83), (286, 72),
       (320, 82)]
NEAR = [(0, 92), (40, 95), (96, 96), (168, 97), (204, 93), (228, 86), (246, 91), (272, 80), (294, 88), (320, 78)]


def _aloft(y: float, lift: int) -> float:
    """Height of the sun or moon in a sky that is `lift` taller: high up they stay there, low ones stay low."""
    return y + lift * max(0.0, min(1.0, (y - 19) / 55))


@lru_cache(maxsize=2)
def _sky(w: int, h: int, s: float, hour: int, lift: int = 0) -> Image.Image:
    size, now = _pixels(w, h, s), look(hour)
    horizon = round((WATER_Y + lift + 4) * s)             # just below the deepest wave trough
    img = Image.new("RGB", size)
    (_, top), (middle, behind), (_, low) = now.sky        # `behind` the text a taller sky keeps its colours
    same = (WATER_Y + 4) / (WATER_Y + lift + 4)
    stops = [(0, top), (middle * same, behind), (middle * same + (1 - same) * 0.8, behind), (1, low)] if lift else now.sky
    img.paste(_gradient((size[0], horizon), stops), (0, 0))
    if now.stars:
        _draw_stars(img, w, s, now.stars, lift)
    if now.sun:
        _draw_sun(img, w, s, now, lift)
    if now.moon:
        mask = _crescent(s)
        x, y = w - now.moon[0] - MOON_R, _aloft(now.moon[1], lift) - MOON_R
        img.paste(MOON, (round(x * s), round(y * s)), mask)
    for layer in (_ridge(FAR, now.ridge_far, w, s, 79, now.snow), _ridge(NEAR, now.ridge_near, w, s, 84, now.snow)):
        img.paste(layer, (0, round(lift * s)), layer)
    img.paste(_sea(w, h, s, hour, lift).crop((0, horizon, *size)), (0, horizon))
    return img


@lru_cache(maxsize=2)
def _sea(w: int, h: int, s: float, hour: int, lift: int = 0) -> Image.Image:
    size, now, water = _pixels(w, h, s), look(hour), WATER_Y + lift
    top = round((water - 8) * s)
    img = Image.new("RGB", size)
    reach = min(1.0, SEA_DEPTH / (h - water + 8))         # a taller card is deeper, its surface is not thicker
    img.paste(_gradient((size[0], size[1] - top), [(t * reach, color) for t, color in now.sea]), (0, top))
    if now.sun and now.sun[1] > LOW_SUN:
        _draw_glitter(img, w - now.sun[0], water, s, now.glow, (now.sun[1] - LOW_SUN) / 18)
    return img


SEA_DEPTH = 225                     # down to the darkest water
SUN_R, MOON_R = 11, 9
MOON = (244, 240, 222)
LOW_SUN = 56                        # from here down the sun lights a path on the water
_RNG = random.Random(4)
STARS = [(_RNG.random(), _RNG.uniform(4, 72), _RNG.choice((0.45, 0.6, 0.9)), _RNG.uniform(0.3, 0.85))
         for _ in range(52)]        # (x as a share of the width, y, radius, brightness)


def _draw_stars(img: Image.Image, w: int, s: float, strength: float, lift: int):
    sky = Image.new("L", (img.size[0] * 2, round((WATER_Y + lift) * s) * 2), 0)
    d, k = ImageDraw.Draw(sky), s * 2
    for x, y, r, light in STARS:
        x, y = x * w, y * (1 + lift / WATER_Y)
        if x > w - TEXT_MARGIN or not 8 < y < (79 if lift else 64):       # none between the letters
            d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=round(255 * light * strength))
    sky = sky.reduce(2)
    img.paste((226, 234, 250), (0, 0, *sky.size), sky)


def _draw_sun(img: Image.Image, w: int, s: float, now: Look, lift: int):
    cx, cy = (w - now.sun[0]) * s, _aloft(now.sun[1], lift) * s
    for radius, strength in ((62, 0.55), (28, 0.5)):      # halo
        size = round(radius * 2 * s)
        halo = ImageChops.invert(Image.radial_gradient("L")).resize((size, size), Image.Resampling.BILINEAR)
        # the gradient reaches 0 only in the corners of its tile: start at the middle of the sides instead
        halo = halo.point([round(max(0, a - 75) / 180 * 255 * strength) for a in range(256)])
        img.paste(now.glow, (round(cx - size / 2), round(cy - size / 2)), halo)
    size = round(SUN_R * 2 * s)
    img.paste(now.sun_color, (round(cx - size / 2), round(cy - size / 2)), _round_mask(size, size, size // 2))


def _draw_glitter(img: Image.Image, x: float, water: float, s: float, color, strength: float):
    rng = random.Random(2)
    for i in range(9):
        half, shift = 15 - i * 1.3 + rng.uniform(-3, 3), rng.uniform(-2, 2)
        width, height = round(half * 2 * s), max(1, round(0.8 * s))
        line = _round_mask(width, height, height // 2).point(
            [round(a * max(0, 0.8 - i * 0.08) * min(1, strength)) for a in range(256)])
        img.paste(color, (round((x + shift - half) * s), round((water + 1.5 + i * 1.7) * s)), line)


@lru_cache(maxsize=2)
def _crescent(s: float) -> Image.Image:
    size, k = round(MOON_R * 2 * s), s * SS
    mask = Image.new("L", (size * SS, size * SS), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((0, 0, size * SS - 1, size * SS - 1), fill=255)
    d.ellipse((-4.5 * k, -2 * k, (2 * MOON_R - 4.5) * k, (2 * MOON_R - 2) * k), fill=0)
    return mask.reduce(SS)


def _wave(x: float, phase: float, swell: float) -> float:
    """Height of the water surface at x, seen from the waterline."""
    height = 1.1 + 1.9 * swell
    return height * (math.sin(x / 27 + phase) * 0.62 + math.sin(x / 11.5 - phase * 1.7) * 0.38)


# ------------------------------------------------------------------ interface layer
def _stamp(layer: Image.Image, mask: Image.Image, x: int, y: int, fill):
    """Composites the colour `fill` (RGB or RGBA) through `mask`, top left corner at pixel (x, y)."""
    if len(fill) > 3 and fill[3] < 255:
        mask = mask.point([a * fill[3] // 255 for a in range(256)])
    tile = Image.new("RGBA", mask.size, fill[:3])
    tile.putalpha(mask)
    layer.alpha_composite(tile, (x, y))


@lru_cache(maxsize=64)
def _round_mask(w: int, h: int, radius: int) -> Image.Image:
    mask = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), radius=radius * SS, fill=255)
    return mask.reduce(SS)


def _pill(layer: Image.Image, box: Box, s: float, fill, radius: float):
    x0, y0, x1, y1 = (round(v * s) for v in box)
    if x1 > x0 and y1 > y0:
        _stamp(layer, _round_mask(x1 - x0, y1 - y0, round(radius * s)), x0, y0, fill)


MARK = 18                           # logical size of the tile that holds a checkbox mark


@lru_cache(maxsize=16)
def _mark(kind: str, s: float) -> Image.Image:
    size, k = round(MARK * s), s * SS
    mask = Image.new("L", (size * SS, size * SS), 0)
    d = ImageDraw.Draw(mask)
    c, r = MARK / 2, 7
    box = [(c - r) * k, (c - r) * k, (c + r) * k, (c + r) * k]
    if kind == "ring":
        d.ellipse(box, outline=255, width=round(1.2 * k))
    elif kind.startswith("pie"):                         # "pie 0.5": half of the inside of the ring
        box = [(c - r + 2.6) * k, (c - r + 2.6) * k, (c + r - 2.6) * k, (c + r - 2.6) * k]
        d.pieslice(box, -90, -90 + 360 * float(kind[3:]), fill=255)
    elif kind == "disc":
        d.ellipse(box, fill=255)
    else:
        d.line([((c - 3.2) * k, (c + .2) * k), ((c - .8) * k, (c + 2.7) * k), ((c + 3.6) * k, (c - 2.6) * k)],
               fill=255, width=round(1.7 * k), joint="curve")
    return mask.reduce(SS)


def _draw_message(layer, d, view: View, s: float, hits):
    now = look(view.hour)
    soft = now.alert if view.alert else now.ink_soft
    room = (view.width - TEXT_MARGIN - TEXT_X) * s
    _Face(9, s, True).draw(d, TEXT_X * s, 18 * s, view.label, now.ink_soft)
    size = 13.5
    title = _Face(size, s, True)
    while title.width(view.title) > room and size > 11:
        size -= 0.5
        title = _Face(size, s, True)
    title.draw(d, TEXT_X * s, 37 * s, fit(view.title, title.width, room), now.alert if view.alert else now.ink)
    small = _Face(9.5, s)
    lines = two_lines(view.detail, small.width, room) if view.quote else [fit_address(view.detail, small.width, room)]
    for i, line in enumerate(lines):
        small.draw(d, TEXT_X * s, (55 + 15 * i) * s, line, soft)
    if view.action:
        label = _Face(9.5, s, True)
        box = (TEXT_X, 66, TEXT_X + label.width(view.action) / s + 18, 86)
        text = PANEL if now.dark else WHITE
        _pill(layer, box, s, mix(now.ink, text, 0.15) if view.hot == "action" else now.ink, 10)
        label.draw(d, (box[0] + box[2]) / 2 * s, 75.6 * s, view.action, text, "m")
        hits.append((box, "action"))


def _draw_head(layer, d, section: Section, y: float, view: View, s: float, hits):
    hot, middle, x = view.hot == f"head:{section.key}", (y + HEAD_H / 2) * s, TEXT_X * s
    bold, plain = _Face(9.5, s, True), _Face(9.5, s)
    bold.draw(d, x, middle, section.name, ROW_TEXT)
    x += bold.width(section.name) + 6 * s
    count = str(len(section.rows)) if section.rows or view.online else ""      # closed Orca: unknown, not 0
    plain.draw(d, x, middle, count, ROW_TEXT)
    if section.rows:
        x += plain.width(count) + 10 * s
        d.text((x, middle + 0.5 * s), CHEVRON[section.folded], font=_font("segmdl2.ttf", round(7.5 * s)),
               fill=ROW_TEXT if hot else ROW_SOFT, anchor="mm")
        hits.append(((10, y, view.width - 30, y + HEAD_H), f"head:{section.key}"))


CHEVRON = "\uE70D", "\uE76C"        # down: the rows are below it; right: folded


def _draw_name(d, name: str, x: float, y: float, room: float, s: float, size: float, alpha: int):
    """A name like "project · workspace" has its second part in a quieter font; both stay recognisable."""
    bold, plain = _Face(size, s, True), _Face(size, s)
    main, dot, more = name.partition(" · ")
    rest = plain.width(dot + more)
    main = fit(main, bold.width, max(room - rest, room * 0.6) if more else room)
    bold.draw(d, x, y, main, ROW_TEXT + (alpha,))
    if more:
        used = bold.width(main)
        plain.draw(d, x + used, y, fit(dot + more, plain.width, room - used), ROW_SOFT + (alpha,))


def _draw_tag(layer, d, row: Union[Row, Bot], right: float, y: float, s: float, strength: float) -> float:
    """Label that ends at `right`; returns the width it takes from the name, all in pixels."""
    alpha, call = (round(255 * strength),), row.tone == "call"
    face = _Face(8.5, s, call)
    width = face.width(row.tag)
    if call:
        _pill(layer, ((right - width) / s - 12, y / s - 8, right / s, y / s + 8), s, CALL + alpha, 8)
        face.draw(d, right - width - 6 * s, y, row.tag, PANEL + alpha)
        return width + 20 * s
    face.draw(d, right - width, y, row.tag, (ROW_TEXT if row.tone else ROW_SOFT) + alpha)
    if not row.tone:
        return width + 8 * s
    size = round(6 * s)
    _stamp(layer, _round_mask(size, size, size // 2), round(right - width - 10 * s), round(y - size / 2),
           DOTS[row.tone] + alpha)
    return width + 18 * s


@lru_cache(maxsize=32)
def _robot(number: int, px: int) -> Image.Image:
    """Head of a bot, `px` pixels wide and high."""
    k, color = px * SS / 24, ROBOTS[number % len(ROBOTS)] + (255,)
    img = Image.new("RGBA", (px * SS, px * SS), color[:3] + (0,))
    d = ImageDraw.Draw(img)
    d.line((12 * k, 2.6 * k, 12 * k, 7 * k), fill=color, width=round(1.6 * k))                      # antenna
    d.ellipse((10.2 * k, 1 * k, 13.8 * k, 4.6 * k), fill=color)
    d.rounded_rectangle((3 * k, 6.5 * k, 21 * k, 21 * k), 5.5 * k, fill=color)
    for x in (8.4, 15.6):
        d.ellipse(((x - 1.7) * k, 11 * k, (x + 1.7) * k, 14.8 * k), fill=PANEL)
    d.rounded_rectangle((9 * k, 17 * k, 15 * k, 18.4 * k), 0.6 * k, fill=PANEL)
    return img.reduce(SS)


BOT_PANEL = PANEL + (222,)          # dark enough for light text at every hour


def _draw_bots(layer, d, view: View, s: float, hits):
    y, right = BOT_TOP, view.width - BOT_MARGIN
    for bot in view.bots:
        box, middle, hot = (10, y, right, y + BOT_H), (y + BOT_H / 2) * s, view.hot == f"bot:{bot.key}"
        _pill(layer, box, s, BOT_PANEL, 8)
        if hot:
            _pill(layer, box, s, (255, 255, 255, 26), 8)
        size, room = 18, (right - 10) * s
        if bot.robot >= 0:
            layer.alpha_composite(_robot(bot.robot, round(size * s)), (round(17 * s), round(middle - size / 2 * s)))
        if bot.tag:
            room -= _draw_tag(layer, d, bot, (right - 10) * s, middle, s, 1.0)
        x, face = (17 + size + 6) * s, _Face(10, s, bot.robot >= 0)
        face.draw(d, x, middle, fit(bot.name, face.width, room - x), ROW_TEXT)
        hits.append((box, f"bot:{bot.key}"))
        y += BOT_H + BOT_GAP


def _draw_row(layer, d, row: Row, y: float, height: int, view: View, s: float, hits):
    w, slim = view.width, height < ROW_H
    box = (10, y, w - 10, y + height - (3 if slim else 4))
    middle = (box[1] + box[3]) / 2
    hot = view.hot in (f"row:{row.key}", f"done:{row.key}")
    strength = (1.0 - row.leaving) * (0.7 if row.progress == 1 and not hot else 1.0)
    _pill(layer, box, s, (255, 255, 255, round((20 + 18 * hot) * strength)), 8 if slim else 10)
    if row.glow > 0:                                     # caught some light
        _pill(layer, box, s, ROW_GLOW + (round(64 * row.glow),), 8 if slim else 10)
    edge = 16 if slim else 22
    if row.icon is not None:
        size, icon = round(edge * s), row.icon
        if icon.size != (size, size):
            icon = icon.resize((size, size), Image.Resampling.LANCZOS)
        if row.note or strength < 1:
            icon = icon.copy()
            icon.putalpha(icon.getchannel("A").point(lambda a: round(a * (0.45 if row.note else strength))))
        layer.alpha_composite(icon, (round(19 * s), round((middle - edge / 2) * s)))
    if row.robot >= 0 and row.leaving == 0:
        size = round(edge * 0.64 * s)
        layer.alpha_composite(_robot(row.robot, size),
                              (round((19 + edge + 2) * s) - size, round((middle + edge / 2 + 1.5) * s) - size))
    x, small = (19 + edge + (7 if slim else 9)) * s, _Face(9, s)
    alpha, room = round(255 * strength * (0.62 if row.note else 1)), (w - 48) * s - x
    if row.tag:
        room -= _draw_tag(layer, d, row, (w - 46) * s, middle * s, s, strength)
    if slim:
        if row.note:
            room -= small.width(row.note) + 8 * s
            small.draw(d, (w - 20) * s - small.width(row.note), middle * s, row.note, ROW_SOFT + (alpha,))
        _draw_name(d, row.name, x, middle * s, room, s, 10, alpha)
    else:
        _draw_name(d, row.name, x, (y + 12) * s, room, s, 10.5, alpha)
        small.draw(d, x, (y + 26.5) * s, fit_address(row.note or short_address(row.address), small.width, room),
                   ROW_SOFT + (alpha,))
    hits.append((box, f"row:{row.key}"))
    if not row.note:
        _draw_circle(layer, row, w - 28, middle, hot, strength, view, s)
        hits.append(((w - 42, y, w - 10, box[3]), f"done:{row.key}"))


def _draw_circle(layer, row: Row, x: float, y: float, hot: bool, strength: float, view: View, s: float):
    """Shows how far the card is, and under the pointer what a click makes of it: done, or to do again."""
    at = round((x - MARK / 2) * s), round((y - MARK / 2) * s)
    pointed = view.hot == f"done:{row.key}"
    if pointed != (row.progress == 1):
        _stamp(layer, _mark("disc", s), *at, ROW_TEXT + (round(255 * strength),))
        _stamp(layer, _mark("check", s), *at, look(view.hour).sea[2][1] + (round(255 * strength),))
        return
    color = ROW_SOFT + (round((230 if hot else 130) * strength),)
    _stamp(layer, _mark("ring", s), *at, color)
    if 0 < row.progress < 1:
        _stamp(layer, _mark(f"pie {row.progress:.2f}", s), *at, color)


def _draw_list(layer, d, view: View, s: float, hits):
    heights, y = _line_heights(view), view.list_top
    for line, height in list(zip(view.lines, heights))[view.scroll:]:
        if y + height > view.list_top + _room(view):
            break
        if isinstance(line, Row):
            _draw_row(layer, d, line, y, height, view, s, hits)
        else:
            _draw_head(layer, d, line, y, view, s, hits)
        y += height
    _draw_bar(layer, view, s, hits)


BUBBLES = [(0.8, 1.0), (-1.2, 0.7), (0.2, 1.5), (-0.7, 0.8), (1.2, 1.2), (-0.3, 0.7)]       # (sideways, radius)


def _draw_bar(layer, view: View, s: float, hits):
    """Scrollbar in the right margin: a handle of foam on a trail of rising bubbles."""
    span = bar_span(view)
    if span is None:
        return
    (top, length, travel), foam = span, look(view.hour).foam
    x, end, hot = view.width - 5.5, view.list_top + length + travel, view.hot == "bar"
    y, i = end - 3, 0
    while y > view.list_top:
        side, r = BUBBLES[i % len(BUBBLES)]
        if not top - 3 < y < top + length + 3:
            _pill(layer, (x + side - r, y - r, x + side + r, y + r), s, foam + (220 if hot else 140,), r)
        y, i = y - 8, i + 1
    half = 2.6 if hot else 1.7
    _pill(layer, (x - half, top, x + half, top + length), s, foam + (245 if hot else 175,), half)
    hits.append(((view.width - 10, view.list_top, view.width, end), "bar"))


CONTROLS = [("pin", "\uE7F4"), ("next", "\uE893"), ("top", "\uE718"), ("close", "\uE711")]


def _draw_controls(layer, d, view: View, s: float, hits):
    w, h = view.width, view.height
    x0 = w - 12 - 26 * len(CONTROLS)
    _pill(layer, (x0, 10, w - 12, 34), s, PANEL + (238,), 12)
    for i, (key, glyph) in enumerate(CONTROLS):
        box = (x0 + i * 26, 10, x0 + (i + 1) * 26, 34)
        on = (key == "pin" and view.pinned) or (key == "top" and view.on_top)
        color = (142, 211, 240) if on else WHITE if view.hot == key else (176, 190, 200)
        d.text(((box[0] + box[2]) / 2 * s, 22.4 * s), glyph, font=_font("segmdl2.ttf", round(11 * s)), fill=color,
               anchor="mm")
        hits.append((box, key))
    if not view.pinned:                                  # pinning locks the size too
        _stamp(layer, _grip(s), round((w - RADIUS) * s), round((h - RADIUS) * s),
               ROW_SOFT + (255 if view.hot == "grip" else 150,))
        hits += [((w - 10, h - 28, w, h), "grip"), ((w - 28, h - 11, w, h), "grip")]      # margins, never over a row


@lru_cache(maxsize=4)
def _grip(s: float) -> Image.Image:
    """Short arc that follows the card's lower right corner."""
    size, k = round(RADIUS * s), s * SS
    mask = Image.new("L", (size * SS, size * SS), 0)
    r = RADIUS - 5
    ImageDraw.Draw(mask).arc([-r * k, -r * k, r * k, r * k], 22, 68, fill=255, width=round(2 * k))
    return mask.reduce(SS)


def _interface(view: View, s: float):
    layer = Image.new("RGBA", _pixels(view.width, view.height, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    hits: List[Tuple[Box, str]] = []
    _draw_message(layer, d, view, s, hits)
    _draw_bots(layer, d, view, s, hits)
    _draw_list(layer, d, view, s, hits)
    if view.buttons:
        _draw_controls(layer, d, view, s, hits)
    return layer, hits


# ------------------------------------------------------------------ scene
def nose_position(view: View) -> Tuple[float, float]:
    """Logical position of the nose, where a dropped item bounces."""
    return view.orca_x - 5 + view.lean * 7, view.water_y - 74 * view.spy + view.nod


def _draw_orca(img: Image.Image, view: View, s: float):
    if view.spy < 0.98:                                  # back and fin, diving as the head comes up
        sprite = _cruise(s)
        y = view.water_y - CRUISE_LINE + 58 * min(1.0, view.spy * 1.7) + math.sin(view.phase * 0.8) * 1.2 * view.swell
        img.paste(sprite, (round((view.orca_x - 66) * s), round(y * s)), sprite)
    if view.spy > 0.02:
        sprite = _spyhop(s)
        if abs(view.lean) > 0.02:
            sprite = sprite.rotate(-view.lean * 7, Image.Resampling.BICUBIC, center=(34 * s, SPY_H * s))
        y = view.water_y - 79 * view.spy + view.nod + 6 * (1 - view.spy)
        img.paste(sprite, (round((view.orca_x - SPY_NOSE_X - 5) * s), round(y * s)), sprite)


def _draw_water(img: Image.Image, view: View, s: float):
    """Lays the sea over the lower part of the scene; just under the surface it stays a little see-through."""
    w, water = img.size[0], view.water_y
    top, depth = round((water - 8) * s), img.size[1] - round((water - 8) * s)
    k = 2
    surface = [(x, ((water + _wave(x / k / s, view.phase, view.swell)) * s - top) * k) for x in range(0, w * k + 8, 8)]
    edge = Image.new("L", (w * k, depth * k), 0)
    ImageDraw.Draw(edge).polygon(surface + [(w * k + 8, depth * k), (0, depth * k)], fill=255)
    mask = Image.composite(_clarity(w, depth), Image.new("L", (w, depth), 0),
                           edge.resize((w, depth), Image.Resampling.BILINEAR))
    img.paste(_sea(view.width, view.height, s, view.hour, view.lift).crop((0, top, w, top + depth)), (0, top), mask)
    crest = Image.new("L", (w * k, depth * k), 0)
    ImageDraw.Draw(crest).line(surface, fill=200, width=max(2, round(1.5 * s * k)), joint="curve")
    img.paste(look(view.hour).foam, (0, top, w, top + depth), crest.resize((w, depth), Image.Resampling.BILINEAR))


@lru_cache(maxsize=2)
def _clarity(w: int, depth: int) -> Image.Image:
    """How much the sea covers: a little see-through at the surface, solid at the bottom of the scene."""
    column = Image.new("L", (1, depth))
    column.putdata([min(255, round(205 + 50 * y / (depth - 1))) for y in range(depth)])
    return column.resize((w, depth))


def _scatter(count: int):
    """Drops thrown up beside the head: (side, speed outwards, speed upwards, radius)."""
    rng = random.Random(11)
    return [(side, rng.uniform(1, 36), rng.uniform(62, 150), rng.choice((0.6, 0.8, 1.1, 1.6)))
            for side in (-1, 1) for _ in range(count)]


DROPS = _scatter(9)


def _draw_splash(img: Image.Image, view: View, s: float):
    if not 0 <= view.splash < 1:
        return
    p, k, foam = view.splash, s * 3, look(view.hour).foam
    cx, line = 70, 48
    w, h = _pixels(cx * 2, line + 14, s)
    layer = Image.new("RGBA", (w * 3, h * 3), foam + (0,))
    d = ImageDraw.Draw(layer)
    for delay in (0.0, 0.22):                            # rings spreading on the surface, in front of the body
        q = (p - delay) / (1 - delay)
        if q > 0:
            rx, ry = 32 + 36 * q, 2.5 + 5 * q
            d.arc([(cx - rx) * k, (line - ry) * k, (cx + rx) * k, (line + ry) * k], -12, 192,
                  fill=foam + (round(210 * (1 - q)),), width=max(1, round(1.2 * k)))
    for side, out, up, size in DROPS:
        x = cx + side * (31 + out * p)
        y = line - up * p + 150 * p * p
        r = size * (1 - 0.3 * p)
        if y < line:
            d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k],
                      fill=foam + (round(255 * min(1, 3 * (1 - p))),))
    layer = layer.resize((w, h), Image.Resampling.LANCZOS)
    img.paste(layer, (round((view.orca_x + 1 - cx) * s), round((view.water_y - line) * s)), layer)


@lru_cache(maxsize=2)
def _card_mask(w: int, h: int, s: float) -> Image.Image:
    size = _pixels(w, h, s)
    mask = Image.new("1", size, 0)                       # the colour key has no half-transparency
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=RADIUS * s, fill=1)
    return mask


SCENE_H = WATER_Y + 36              # only this upper part of the card moves; the list below stands still


class Painter:
    """Draws frames. It keeps the text between them, so an animation only redraws the water and the orca."""

    def __init__(self):
        self._key = None
        self._layer: Optional[Image.Image] = None
        self._hits: List[Tuple[Box, str]] = []

    def _refresh_text(self, view: View, s: float) -> bool:
        """Redraws text, rows and buttons if any of them changed."""
        key = (s, view.width, view.height, view.hour, view.label, view.title, view.detail, view.action, view.alert,
               view.quote, tuple((bot.key, bot.name, bot.tag, bot.tone, bot.robot) for bot in view.bots),
               view.scroll, view.held, view.online, view.buttons, view.pinned, view.on_top, view.hot,
               tuple((section.key, section.name, section.folded, len(section.rows)) for section in view.sections),
               tuple((r.key, r.name, r.address, r.note, r.progress, round(r.glow, 2), round(r.leaving, 2), id(r.icon),
                      r.tag, r.tone, r.robot) for r in view.rows))
        if key == self._key:
            return False
        self._layer, self._hits = _interface(view, s)
        self._key = key
        return True

    def _compose(self, view: View, s: float, height: int) -> Image.Image:
        """The upper `height` pixels of the card."""
        w, scene_h = round(view.width * s), round(view.scene_h * s)
        sky = _sky(view.width, view.height, s, view.hour, view.lift)
        scene = sky.crop((0, 0, w, scene_h))
        if view.online:
            _draw_orca(scene, view, s)
        _draw_water(scene, view, s)
        _draw_splash(scene, view, s)
        if height > scene_h:
            whole = sky.copy()
            whole.paste(scene, (0, 0))
            scene = whole
        box = (0, 0, w, height)
        layer = self._layer.crop(box)
        scene.paste(layer, (0, 0), layer)
        scene = scene.point([2 if v == 1 else v for v in range(256)] * 3)  # nothing inside may equal the key
        out = Image.new("RGB", scene.size, KEY)
        out.paste(scene, (0, 0), _card_mask(view.width, view.height, s).crop(box))
        return out

    def render(self, view: View, s: float = 1.0):
        """(whole card, hits)"""
        self._refresh_text(view, s)
        return self._compose(view, s, round(view.height * s)), self._hits

    def update(self, view: View, s: float = 1.0):
        """Like render, but returns only the moving upper part of the card when nothing else has changed."""
        changed = self._refresh_text(view, s)
        return self._compose(view, s, round((view.height if changed else view.scene_h) * s)), self._hits


def render(view: View, s: float = 1.0):
    return Painter().render(view, s)


def hit(hits, x: float, y: float) -> str:
    """Key of the topmost hit at logical (x, y), or ''."""
    for (x0, y0, x1, y1), key in reversed(hits):
        if x0 <= x < x1 and y0 <= y < y1:
            return key
    return ""
