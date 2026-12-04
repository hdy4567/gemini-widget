"""Shared contract + drawing helpers for dev-widget panels.

A panel is one candidate widget. The shell (dev_widget.py) calls:
  collect()            in a worker thread, every `interval_ms`  -> data (any object)
  render(w, h, data)   on the Tk thread                         -> RGBA image (KEY = transparent)
  on_click(x, y, data) on the Tk thread                         -> True to re-collect now
"""
import os
import subprocess
import time
from functools import lru_cache
from typing import Any, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

KEY = (1, 1, 1, 255)              # colour key the Tk window treats as transparent
FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# palette shared by panels (dark card, like the Earth widget's glass pills)
BG = (16, 20, 30, 255)
CARD = (24, 30, 44, 255)
LINE = (44, 52, 70, 255)
TEXT = (232, 238, 248)
MUTED = (140, 152, 172)
DIM = (92, 102, 122)
SKY = (56, 189, 248)
GREEN = (74, 222, 128)
AMBER = (251, 191, 36)
RED = (248, 113, 113)
PINK = (244, 114, 182)


class Panel:
    key = "base"
    label = "패널"
    interval_ms = 60_000

    def __init__(self):
        self.hits: List[Tuple[Tuple[int, int, int, int], Any]] = []   # (box, payload) from last render
        self.scrolls = {}        # list name -> first visible row
        self.scroll_boxes = {}   # list name -> box (logical) that receives the mouse wheel

    def on_scroll(self, x: int, y: int, steps: int) -> bool:
        """Mouse wheel over a scrollable list. Returns True if something moved (shell re-renders)."""
        for name, (x0, y0, x1, y1) in self.scroll_boxes.items():
            if x0 <= x <= x1 and y0 <= y <= y1:
                before = self.scrolls.get(name, 0)
                self.scrolls[name] = max(0, before + steps)   # clamped on the next render
                return True
        return False

    def collect(self) -> Any:
        return None

    def render(self, w: int, h: int, data: Any) -> Image.Image:
        img, d = card(w, h)
        title(d, w, self.label)
        return finish(img)

    def on_click(self, x: int, y: int, data: Any) -> bool:
        return False

    def hit(self, x: int, y: int) -> Optional[Any]:
        for (x0, y0, x1, y1), payload in self.hits:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return payload
        return None


# ------------------------------------------------------------------ scale & style
# Panels draw in *logical* units laid out for DESIGN_W x DESIGN_H. render_panel() picks a scale so the
# real (physical) widget size is drawn natively — text stays crisp at any size instead of being stretched.
DESIGN_W, DESIGN_H = 320, 284
MIN_SCALE, MAX_SCALE = 0.6, 3.0
SCALE = 1.0          # set by render_panel() for the duration of one render (Tk thread only)
ANGULAR = True       # square corners everywhere (dev widget "직각" look); False = rounded
_PHYS: Optional[Tuple[int, int]] = None


def scale_for(w: int, h: int) -> float:
    return max(MIN_SCALE, min(MAX_SCALE, min(w / DESIGN_W, h / DESIGN_H)))


def render_panel(panel, w: int, h: int, data, error: Optional[str] = None):
    """Renders `panel` at physical size w x h. Returns (image, scale); click coords / scale = logical."""
    global SCALE, _PHYS
    s = scale_for(w, h)
    SCALE, _PHYS = s, (w, h)
    try:
        lw, lh = int(w / s), int(h / s)
        img = error_card(lw, lh, panel.label, error) if error is not None else panel.render(lw, lh, data)
    finally:
        SCALE, _PHYS = 1.0, None
    return img, s


class ScaledDraw:
    """ImageDraw wrapper: takes logical coordinates, draws at SCALE. textlength() answers in logical units."""

    def __init__(self, img, s):
        self._d = ImageDraw.Draw(img, "RGBA")   # "RGBA" mode blends translucent fills (canvas is RGB)
        self.s = s

    def _xy(self, xy):
        s = self.s
        if xy and isinstance(xy[0], (list, tuple)):
            return [(p[0] * s, p[1] * s) for p in xy]
        return [v * s for v in xy]

    def _w(self, width):
        return max(1, round(width * self.s)) if width else 0

    def text(self, xy, text, font=None, fill=None, anchor=None, **kw):
        self._d.text(self._xy(xy), text, font=font, fill=fill, anchor=anchor, **kw)

    def textlength(self, text, font=None):
        return self._d.textlength(text, font=font) / self.s

    def rectangle(self, xy, fill=None, outline=None, width=1):
        self._d.rectangle(self._xy(xy), fill=fill, outline=outline, width=self._w(width))

    def rounded_rectangle(self, xy, radius=0, fill=None, outline=None, width=1):
        if ANGULAR or radius <= 0:
            return self.rectangle(xy, fill=fill, outline=outline, width=width)
        self._d.rounded_rectangle(self._xy(xy), radius=radius * self.s, fill=fill, outline=outline,
                                  width=self._w(width))

    def ellipse(self, xy, fill=None, outline=None, width=1):
        self._d.ellipse(self._xy(xy), fill=fill, outline=outline, width=self._w(width))

    def arc(self, xy, start, end, fill=None, width=1):
        self._d.arc(self._xy(xy), start, end, fill=fill, width=self._w(width))

    def pieslice(self, xy, start, end, fill=None, outline=None, width=1):
        self._d.pieslice(self._xy(xy), start, end, fill=fill, outline=outline, width=self._w(width))

    def line(self, xy, fill=None, width=1):
        self._d.line(self._xy(xy), fill=fill, width=self._w(width))

    def polygon(self, xy, fill=None, outline=None):
        self._d.polygon(self._xy(xy), fill=fill, outline=outline)


# ------------------------------------------------------------------ fonts & text
@lru_cache(maxsize=256)
def _font(name: str, px: int, var: Optional[str]):
    try:
        f = ImageFont.truetype(os.path.join(FONT_DIR, name), px)
    except OSError:
        return ImageFont.load_default()
    if var:
        try:
            f.set_variation_by_name(var)
        except Exception:
            pass
    return f


def font(name: str, size: float, var: Optional[str] = None):
    """`size` is logical; the font is loaded at size * SCALE so text renders natively."""
    return _font(name, max(6, round(size * SCALE)), var)


def ko(size, bold=False):
    return font("malgunbd.ttf" if bold else "malgun.ttf", size)


def mono(size, bold=False):
    return font("consolab.ttf" if bold else "consola.ttf", size)


def num(size, weight="SemiBold"):
    return font("bahnschrift.ttf", size, weight)


def sym(size):
    return font("seguisym.ttf", size)


def fit(d, text, fnt, max_w):
    text = str(text)
    if d.textlength(text, font=fnt) <= max_w:
        return text
    while text and d.textlength(text + "…", font=fnt) > max_w:
        text = text[:-1]
    return text + "…"


# ------------------------------------------------------------------ card
def card(w, h, bg=BG):
    """Logical w x h card. The image itself is physical (render_panel's size, or w*SCALE x h*SCALE)."""
    size = _PHYS or (round(w * SCALE), round(h * SCALE))
    # RGB canvas + "RGBA" draw mode = translucent fills blend onto the card (PIL only blends RGB images)
    img = Image.new("RGB", size, bg[:3])
    return img, ScaledDraw(img, SCALE)


def protect(img):
    """Nudge any pixel that equals the colour key so artwork never turns see-through."""
    return img.convert("RGB").point(lambda v: 2 if v == 1 else v).convert("RGBA")


FRAME = (58, 68, 92)


def finish(img, radius=18):
    w, h = img.size
    img = protect(img)
    if ANGULAR:                       # square card with a 1px hairline frame
        ImageDraw.Draw(img).rectangle((0, 0, w - 1, h - 1), outline=FRAME)
        return img
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius * SCALE, fill=255)
    out = Image.new("RGBA", (w, h), KEY)
    out.paste(img, (0, 0), mask)
    return out


def paste(img, src, box):
    """Pastes a picture (e.g. an avatar) into logical `box` of a card image, square or round per style."""
    x0, y0, x1, y1 = box
    s = SCALE
    size = (max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s)))
    pic = src.convert("RGB").resize(size, Image.Resampling.LANCZOS)
    mask = Image.new("L", size, 255)
    if not ANGULAR:
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size[0] - 1, size[1] - 1), fill=255)
    img.paste(pic, (round(x0 * s), round(y0 * s)), mask)


def paste_icon(img, icon_rgba, box, color=None):
    """Pastes an RGBA icon (alpha = shape) into logical `box`, optionally recoloured. Crisp at any SCALE."""
    x0, y0, x1, y1 = box
    s = SCALE
    size = (max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s)))
    icon = icon_rgba.resize(size, Image.Resampling.LANCZOS)
    alpha = icon.getchannel("A")
    fill = Image.new("RGB", size, color) if color else icon.convert("RGB")
    img.paste(fill, (round(x0 * s), round(y0 * s)), alpha)


ASSET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


@lru_cache(maxsize=8)
def asset(name: str):
    """Loads widgets/assets/<name> once (RGBA), or None if missing."""
    try:
        return Image.open(os.path.join(ASSET_DIR, name)).convert("RGBA")
    except OSError:
        return None


def dot(d, cx, cy, r, fill):
    """Status dot — a square in the angular look."""
    if ANGULAR:
        d.rectangle((cx - r, cy - r, cx + r, cy + r), fill=fill)
    else:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)


def title(d, w, text, sub="", accent=SKY, y=16):
    """Small header used by every panel: accent mark + title (+ right-aligned subtitle)."""
    if ANGULAR:
        d.rectangle((0, y - 8, 4, y + 8), fill=accent)       # left accent bar
        d.line((14, y + 14, w - 14, y + 14), fill=LINE)       # rule under the header
    else:
        dot(d, 17, y, 3, accent)
    d.text((14 if ANGULAR else 26, y), text, font=ko(11, True), fill=TEXT, anchor="lm")
    if sub:
        d.text((w - 14, y), fit(d, sub, ko(9), w - 140), font=ko(9), fill=MUTED, anchor="rm")


def error_card(w, h, label, message):
    img, d = card(w, h)
    title(d, w, label, accent=RED)
    d.text((w / 2, h / 2 - 8), "데이터를 못 가져왔어요", font=ko(12, True), fill=TEXT, anchor="mm")
    d.text((w / 2, h / 2 + 14), fit(d, message, ko(9), w - 40), font=ko(9), fill=MUTED, anchor="mm")
    return finish(img)


def list_window(panel, name, total, capacity, box):
    """Visible slice [start, end) of a scrollable list; registers `box` for the mouse wheel."""
    capacity = max(1, int(capacity))
    start = max(0, min(panel.scrolls.get(name, 0), max(0, total - capacity)))
    panel.scrolls[name] = start
    if total > capacity:
        panel.scroll_boxes[name] = box
    else:
        panel.scroll_boxes.pop(name, None)
    return start, min(total, start + capacity)


def scrollbar(d, x, y0, y1, start, capacity, total, color=MUTED):
    """Thin square scrollbar; drawn only when the list overflows."""
    if total <= capacity:
        return
    d.rectangle((x, y0, x + 2, y1), fill=LINE)
    thumb = max(10, (y1 - y0) * capacity / total)
    ty = y0 + (y1 - y0 - thumb) * start / max(1, total - capacity)
    d.rectangle((x, ty, x + 2, ty + thumb), fill=color)


def more_hint(d, x, y, start, end, total, anchor="rm"):
    """'↕ 3–9 / 16' style hint for an overflowing list."""
    if total > end - start:
        d.text((x, y), f"↕ {start + 1}–{end} / {total}", font=ko(8), fill=DIM, anchor=anchor)


def spark(d, box, values, color, vmax=None, fill_alpha=60):
    """Line sparkline with a soft area fill."""
    x0, y0, x1, y1 = box
    vals = list(values)
    if len(vals) < 2:
        return
    top = vmax if vmax else max(max(vals), 1e-6)
    step = (x1 - x0) / (len(vals) - 1)
    pts = [(x0 + i * step, y1 - (min(v, top) / top) * (y1 - y0)) for i, v in enumerate(vals)]
    d.polygon(pts + [(x1, y1), (x0, y1)], fill=color[:3] + (fill_alpha,))
    d.line(pts, fill=color[:3] + (255,), width=2)


def bar(d, box, frac, color, track=LINE, radius=3):
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=radius, fill=track)
    frac = max(0.0, min(1.0, frac))
    if frac > 0:
        d.rounded_rectangle((x0, y0, x0 + max(radius * 2, (x1 - x0) * frac), y1), radius=radius, fill=color)


# ------------------------------------------------------------------ processes
def run(args, cwd=None, timeout=15) -> str:
    """Runs a CLI without flashing a console window (we start under pythonw)."""
    out = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                         errors="replace", timeout=timeout, creationflags=NO_WINDOW)
    if out.returncode != 0:
        raise RuntimeError((out.stderr or out.stdout).strip().splitlines()[-1] if (out.stderr or out.stdout).strip()
                           else f"{args[0]} exit {out.returncode}")
    return out.stdout


def ago(ts: float) -> str:
    s = int(time.time() - ts)
    if s < 60:
        return f"{s}초 전"
    if s < 3600:
        return f"{s // 60}분 전"
    return f"{s // 3600}시간 전"
