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


# ------------------------------------------------------------------ fonts & text
@lru_cache(maxsize=128)
def font(name: str, size: int, var: Optional[str] = None):
    try:
        f = ImageFont.truetype(os.path.join(FONT_DIR, name), size)
    except OSError:
        return ImageFont.load_default()
    if var:
        try:
            f.set_variation_by_name(var)
        except Exception:
            pass
    return f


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
    # RGB canvas + "RGBA" draw mode = translucent fills blend onto the card (PIL only blends RGB images)
    img = Image.new("RGB", (w, h), bg[:3])
    return img, ImageDraw.Draw(img, "RGBA")


def protect(img):
    """Nudge any pixel that equals the colour key so artwork never turns see-through."""
    return img.convert("RGB").point(lambda v: 2 if v == 1 else v).convert("RGBA")


def finish(img, radius=18):
    w, h = img.size
    img = protect(img)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    out = Image.new("RGBA", (w, h), KEY)
    out.paste(img, (0, 0), mask)
    return out


def title(d, w, text, sub="", accent=SKY, y=16):
    """Small header used by every panel: accent dot + title (+ right-aligned subtitle)."""
    d.ellipse((14, y - 3, 20, y + 3), fill=accent)
    d.text((26, y), text, font=ko(11, True), fill=TEXT, anchor="lm")
    if sub:
        d.text((w - 14, y), fit(d, sub, ko(9), w - 140), font=ko(9), fill=MUTED, anchor="rm")


def error_card(w, h, label, message):
    img, d = card(w, h)
    title(d, w, label, accent=RED)
    d.text((w / 2, h / 2 - 8), "데이터를 못 가져왔어요", font=ko(12, True), fill=TEXT, anchor="mm")
    d.text((w / 2, h / 2 + 14), fit(d, message, ko(9), w - 40), font=ko(9), fill=MUTED, anchor="mm")
    return finish(img)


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
