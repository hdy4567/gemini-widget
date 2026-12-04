"""Boarding-pass stub designs for the Earth widget card.

Each style paints the stub area (below the satellite photo) plus the flight
(Skyscanner) button. The whole stub stays clickable; the button is the visual cue.
Picked from the 🎨 menu in earth_widget.py and stored as settings["stub_style"].
"""
import os
import random
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, Dict, Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import earth_render as er

DEFAULT_STYLE = "default"

# (key, menu label) in menu order
STUB_STYLES = [
    ("default", "🎫 기본 (절취 탭)"),
    ("neobrutal", "🟪 네오브루탈 파스텔"),
    ("retro70s", "🟧 70s 레트로 스트라이프"),
    ("kraft", "📦 크라프트지 · 잉크 도장"),
    ("sunset", "🌅 그레인 선셋"),
    ("coupon", "🎟 쿠폰 스캘럽"),
    ("aurora", "🌌 오로라 · 딥 네이비"),
]
STYLE_KEYS = [k for k, _ in STUB_STYLES]


@dataclass
class Stub:
    img: Image.Image
    w: int
    h: int
    k: float
    pad: int
    top: int            # y of the perforation (= photo height)
    stub_h: int
    notch_r: int
    home_code: str
    dest_code: str
    country: str
    km: float
    hover: bool

    @property
    def cy(self) -> int:
        return self.top + self.stub_h // 2

    def px(self, v, lo=1):
        return er._px(v, self.k, lo)

    @property
    def near_home(self) -> bool:
        return self.km < 10


# ------------------------------------------------------------------ helpers
@lru_cache(maxsize=64)
def _font(name: str, size: int, var: Optional[str] = None):
    try:
        f = ImageFont.truetype(os.path.join(er._FONT_DIR, name), size)
    except OSError:
        return ImageFont.load_default()
    if var:
        try:
            f.set_variation_by_name(var)
        except Exception:
            pass
    return f


def _plane(s: Stub, size: int):
    return er.font("seguisym.ttf", s.px(size, size - 2))


def _dashes(d, x0, x1, y, color, on=2, off=2):
    x = x0
    while x < x1:
        d.line((x, y, min(x + on, x1), y), fill=color, width=1)
        x += on + off


def _perforation(s: Stub, d, color):
    dash = s.px(5, 3)
    _dashes(d, s.notch_r + 4, s.w - s.notch_r - 4, s.top, color, dash, dash)


def _vperf(d, x, y0, y1, color):
    for y in range(y0, y1, 6):
        d.line((x, y, x, min(y + 3, y1)), fill=color, width=1)


def _noise(img, box, amount, seed=1):
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box
    px = img.load()
    for y in range(y0, y1):
        for x in range(x0, x1):
            n = rnd.randint(-amount, amount)
            r, g, b, a = px[x, y]
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)), a)


def _hgrad(img, box, stops):
    x0, y0, x1, y1 = box
    d = ImageDraw.Draw(img)
    n = len(stops) - 1
    for x in range(x0, x1):
        t = (x - x0) / max(1, x1 - x0 - 1)
        i = min(n - 1, int(t * n))
        lt = t * n - i
        a, b = stops[i], stops[i + 1]
        d.line((x, y0, x, y1), fill=tuple(int(a[j] + (b[j] - a[j]) * lt) for j in range(3)) + (255,))


def _route(s: Stub, d, *, right_x, paper, ink, sub, line, plane, meta, code_font, line_on=2, line_off=2):
    """'SEL ····✈···· GR' with '출발' / country under the codes and distance·time in the middle."""
    f_tiny = er.font("malgun.ttf", s.px(8, 7))
    f_meta = er.font("malgunbd.ttf", s.px(8, 7))
    code_cy = s.cy - s.px(2, 1)
    sub_cy = s.cy + s.px(13, 10)
    left_x = s.pad
    d.text((left_x, code_cy), s.home_code, font=code_font, fill=ink, anchor="lm")
    d.text((left_x, sub_cy), "출발", font=f_tiny, fill=sub, anchor="lm")
    lx0 = left_x + d.textlength(s.home_code, font=code_font) + s.px(10, 6)
    if s.near_home:
        d.text((lx0, code_cy), "현재 위치", font=er.font("malgunbd.ttf", s.px(10, 8)), fill=meta, anchor="lm")
        return
    d.text((right_x, code_cy), s.dest_code, font=code_font, fill=ink, anchor="rm")
    country = er._fit_text(d, s.country, f_tiny, s.px(48, 36)) if s.country else ""
    if country:
        d.text((right_x, sub_cy), country, font=f_tiny, fill=sub, anchor="rm")
    lx0 = max(lx0, left_x + d.textlength("출발", font=f_tiny) + s.px(10, 6))
    right_w = max(d.textlength(s.dest_code, font=code_font), d.textlength(country, font=f_tiny) if country else 0)
    lx1 = right_x - right_w - s.px(10, 6)
    _dashes(d, lx0, lx1, code_cy, line, line_on, line_off)
    mid = (lx0 + lx1) / 2
    pf = _plane(s, 11)
    pw = d.textlength("✈", font=pf) + 8
    d.rectangle((mid - pw / 2, code_cy - 8, mid + pw / 2, code_cy + 6), fill=paper)
    d.text((mid, code_cy), "✈", font=pf, fill=plane, anchor="mm")
    d.text((mid, sub_cy), er._fit_text(d, er.format_flight(s.km), f_meta, max(20, lx1 - lx0)),
           font=f_meta, fill=meta, anchor="mm")


# ------------------------------------------------------------------ styles
def _default(s: Stub, d):
    """Warm-stone stub + navy tear-off tab (option C)."""
    stone = (214, 210, 200, 255)
    d.rectangle((0, s.top, s.w, s.h), fill=stone)
    _perforation(s, d, (166, 162, 152, 255))
    tab_w = s.px(44, 36)
    tx0 = s.w - tab_w
    d.rectangle((tx0, s.top + 1, s.w, s.h), fill=(44, 60, 94, 255) if s.hover else (28, 41, 68, 255))
    _vperf(d, tx0, s.top + 3, s.h - 3, (166, 162, 152, 255))
    d.text((tx0 + tab_w / 2 - s.px(2, 1), s.cy), "✈", font=_plane(s, 12), fill=(125, 211, 252), anchor="mm")
    _route(s, d, right_x=tx0 - s.px(12, 8), paper=stone, ink=(28, 35, 48), sub=(110, 106, 98),
           line=(150, 146, 136, 255), plane=(3, 105, 161), meta=(3, 105, 161),
           code_font=er.font("bahnschrift.ttf", s.px(20, 15)))


def _neobrutal(s: Stub, d):
    paper = (214, 200, 255, 255)
    d.rectangle((0, s.top, s.w, s.h), fill=paper)
    _perforation(s, d, (40, 30, 70, 255))
    bw, bh = s.px(38, 30), s.px(24, 20)
    bx1 = s.w - s.pad
    bx0 = bx1 - bw
    by0, by1 = s.cy - bh // 2, s.cy + bh // 2
    sh = 1 if s.hover else 3   # pressed-in look on hover
    d.rounded_rectangle((bx0 + 3, by0 + 3, bx1 + 3, by1 + 3), radius=8, fill=(0, 0, 0))
    ox = 3 - sh
    d.rounded_rectangle((bx0 + ox, by0 + ox, bx1 + ox, by1 + ox), radius=8,
                        fill=(120, 230, 175) if s.hover else (150, 240, 190), outline=(0, 0, 0), width=2)
    d.text(((bx0 + bx1) / 2 + ox, s.cy + ox), "✈", font=_plane(s, 13), fill=(0, 0, 0), anchor="mm")
    _route(s, d, right_x=bx0 - s.px(12, 8), paper=paper, ink=(20, 16, 40), sub=(70, 60, 110),
           line=(20, 16, 40), plane=(20, 16, 40), meta=(60, 40, 120), line_on=3, line_off=3,
           code_font=_font("ariblk.ttf", s.px(15, 12)))


def _retro70s(s: Stub, d):
    paper = (246, 232, 200, 255)
    d.rectangle((0, s.top, s.w, s.h), fill=paper)
    _perforation(s, d, (170, 120, 70, 255))
    tab_w = s.px(46, 38)
    tx0 = s.w - tab_w
    bands = [(236, 120, 40), (200, 70, 30), (240, 180, 50)]
    if s.hover:
        bands = [(248, 140, 60), (220, 90, 46), (250, 196, 70)]
    bw = tab_w / 3
    for i, c in enumerate(bands):
        d.rectangle((int(tx0 + i * bw), s.top + 1, int(tx0 + (i + 1) * bw) + 1, s.h), fill=c + (255,))
    d.text((tx0 + tab_w / 2, s.cy), "✈", font=_plane(s, 14), fill=(255, 255, 255), anchor="mm")
    _route(s, d, right_x=tx0 - s.px(12, 8), paper=paper, ink=(92, 46, 20), sub=(150, 100, 60),
           line=(180, 120, 70), plane=(220, 100, 30), meta=(170, 80, 30), line_on=3, line_off=3,
           code_font=_font("cambriab.ttf", s.px(18, 14)))


def _kraft(s: Stub, d):
    d.rectangle((0, s.top, s.w, s.h), fill=(196, 160, 116, 255))
    _noise(s.img, (0, s.top, s.w, s.h), 14, seed=5)
    d = ImageDraw.Draw(s.img)
    _perforation(s, d, (120, 90, 60, 255))
    ink = (60, 36, 20)
    f_code = _font("courbd.ttf", s.px(16, 12))
    sub_cy = s.cy + s.px(12, 9)
    if s.near_home:
        d.text((s.pad, s.cy - 4), f"{s.home_code} · 현재 위치", font=er.font("malgunbd.ttf", s.px(12, 9)),
               fill=ink, anchor="lm")
    else:
        d.text((s.pad, s.cy - 4), f"{s.home_code} — {s.dest_code}", font=f_code, fill=ink, anchor="lm")
        line = er.format_flight(s.km) + (f" · {s.country}" if s.country else "")
        d.text((s.pad, sub_cy), er._fit_text(d, line, er.font("malgun.ttf", s.px(8, 7)), s.w - s.pad * 2 - 50),
               font=er.font("malgun.ttf", s.px(8, 7)), fill=(90, 60, 36), anchor="lm")
    size = s.px(40, 32)
    stamp = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    red = (210, 40, 40, 245) if s.hover else (186, 36, 36, 225)
    sd.ellipse((2, 2, size - 3, size - 3), outline=red, width=2)
    sd.text((size / 2, size / 2), "✈", font=_plane(s, 15), fill=red, anchor="mm")
    stamp = stamp.rotate(-4 if s.hover else -14, resample=Image.Resampling.BICUBIC, expand=True)
    s.img.alpha_composite(stamp, (int(s.w - s.pad - size / 2 - stamp.width / 2 - 2),
                                  int(s.cy - stamp.height / 2)))


def _sunset(s: Stub, d):
    _hgrad(s.img, (0, s.top, s.w, s.h), [(255, 110, 90), (255, 170, 110), (190, 100, 200)])
    _noise(s.img, (0, s.top, s.w, s.h), 16, seed=9)
    d = ImageDraw.Draw(s.img)
    r = s.px(15, 12)
    bcx = s.w - s.pad - r
    if s.hover:
        d.ellipse((bcx - r - 2, s.cy - r - 2, bcx + r + 2, s.cy + r + 2), fill=(255, 255, 255, 120))
    d.ellipse((bcx - r, s.cy - r, bcx + r, s.cy + r), fill=(255, 255, 255))
    d.text((bcx, s.cy), "✈", font=_plane(s, 13), fill=(230, 90, 120), anchor="mm")
    _route_on_gradient(s, d, right_x=bcx - r - s.px(10, 6))


def _route_on_gradient(s: Stub, d, right_x):
    """Same as _route but without a paper patch behind the plane (gradient background)."""
    f_tiny = er.font("malgun.ttf", s.px(8, 7))
    f_meta = er.font("malgunbd.ttf", s.px(8, 7))
    f_code = _font("bahnschrift.ttf", s.px(20, 15), "Bold")
    code_cy, sub_cy = s.cy - s.px(2, 1), s.cy + s.px(13, 10)
    white, soft = (255, 255, 255), (255, 236, 226)
    d.text((s.pad, code_cy), s.home_code, font=f_code, fill=white, anchor="lm")
    d.text((s.pad, sub_cy), "출발", font=f_tiny, fill=soft, anchor="lm")
    lx0 = s.pad + d.textlength(s.home_code, font=f_code) + s.px(10, 6)
    if s.near_home:
        d.text((lx0, code_cy), "현재 위치", font=er.font("malgunbd.ttf", s.px(10, 8)), fill=white, anchor="lm")
        return
    d.text((right_x, code_cy), s.dest_code, font=f_code, fill=white, anchor="rm")
    country = er._fit_text(d, s.country, f_tiny, s.px(48, 36)) if s.country else ""
    if country:
        d.text((right_x, sub_cy), country, font=f_tiny, fill=soft, anchor="rm")
    right_w = max(d.textlength(s.dest_code, font=f_code), d.textlength(country, font=f_tiny) if country else 0)
    lx1 = right_x - right_w - s.px(10, 6)
    mid = (lx0 + lx1) / 2
    _dashes(d, lx0, mid - 9, code_cy, white)
    _dashes(d, mid + 9, lx1, code_cy, white)
    d.text((mid, code_cy), "✈", font=_plane(s, 12), fill=white, anchor="mm")
    d.text((mid, sub_cy), er._fit_text(d, er.format_flight(s.km), f_meta, max(20, lx1 - lx0)),
           font=f_meta, fill=white, anchor="mm")


def _coupon(s: Stub, d):
    paper = (255, 236, 214, 255)
    red = (180, 50, 40)
    d.rectangle((0, s.top, s.w, s.h), fill=paper)
    bw, bh = s.px(38, 30), s.px(26, 22)
    bx1 = s.w - s.pad + 2
    bx0 = bx1 - bw
    by0, by1 = s.cy - bh // 2 - 1, s.cy + bh // 2 - 1
    if s.hover:
        d.rounded_rectangle((bx0, by0, bx1, by1), radius=4, fill=red)
        fg = paper
    else:
        d.rounded_rectangle((bx0, by0, bx1, by1), radius=4, outline=red, width=1)
        fg = red
    _dashes(d, bx0 + 4, bx1 - 4, by0 + 4, fg, 2, 2)
    d.text(((bx0 + bx1) / 2, s.cy + 2), "✈", font=_plane(s, 13), fill=fg, anchor="mm")
    _route(s, d, right_x=bx0 - s.px(12, 8), paper=paper, ink=red, sub=(190, 120, 90),
           line=(220, 150, 120), plane=red, meta=(170, 70, 50),
           code_font=_font("bahnschrift.ttf", s.px(19, 15), "Bold"))


def _coupon_mask(s: Stub, md):
    step, r = s.px(10, 8), s.px(4, 3)
    for x in range(-2, s.w + step, step):
        md.ellipse((x - r, s.h - r, x + r, s.h + r), fill=0)


def _aurora(s: Stub, d):
    paper = (16, 20, 40, 255)
    d.rectangle((0, s.top, s.w, s.h), fill=paper)
    _perforation(s, d, (60, 70, 110, 255))
    tab_w = s.px(44, 36)
    tx0 = s.w - tab_w
    blob = Image.new("RGBA", (tab_w, s.stub_h), (60, 40, 140, 255))
    bd = ImageDraw.Draw(blob)
    bd.ellipse((-10, -10, 30, 30), fill=(40, 220, 200, 255))
    bd.ellipse((14, 14, 60, 60), fill=(230, 100, 240, 255) if s.hover else (200, 80, 220, 255))
    blob = blob.filter(ImageFilter.GaussianBlur(9))
    s.img.paste(blob, (tx0, s.top))
    d = ImageDraw.Draw(s.img)
    d.text((tx0 + tab_w / 2, s.cy), "✈", font=_plane(s, 14), fill=(255, 255, 255), anchor="mm")
    _route(s, d, right_x=tx0 - s.px(12, 8), paper=paper, ink=(240, 244, 255), sub=(140, 150, 190),
           line=(70, 80, 130), plane=(120, 230, 210), meta=(150, 200, 230),
           code_font=_font("bahnschrift.ttf", s.px(20, 15), "SemiBold"))


_STYLES: Dict[str, Callable] = {
    "default": _default,
    "neobrutal": _neobrutal,
    "retro70s": _retro70s,
    "kraft": _kraft,
    "sunset": _sunset,
    "coupon": _coupon,
    "aurora": _aurora,
}
_MASKS: Dict[str, Callable] = {"coupon": _coupon_mask}


def draw(style: str, s: Stub) -> Optional[Callable]:
    """Paints the stub onto s.img. Returns an optional extra mask painter fn(mask_draw)."""
    fn = _STYLES.get(style, _default)
    fn(s, ImageDraw.Draw(s.img))
    extra = _MASKS.get(style)
    return (lambda md: extra(s, md)) if extra else None
