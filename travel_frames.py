"""
Travel-app style photo frames for the Photo Widget: travel card, boarding pass,
glass bar, film date imprint, passport stamp and 3-cut photo strip.

Only the capture date is shown (no place, title or weather). The date comes from
stamp_frames.photo_date: EXIF for local photos, and the Google Photos createTime
that photos_client stamps onto downloaded files as their modified time.

Outputs are RGBA images where TRANSPARENT_KEY pixels become see-through on the
desktop (Tk colorkey), so cut-outs use hard edges.
"""

import os
from datetime import datetime
from functools import lru_cache
from typing import List, Optional, Sequence

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageStat

from stamp_frames import TRANSPARENT_KEY, _font, photo_date, protect_key_color

TRAVEL_SHAPES = ("travel_card", "boarding", "glass", "film_date", "passport", "strip")

_WEEKDAY_KO = "월화수목금토일"
_WEEKDAY_EN = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
_MONTH_EN = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


# ------------------------------------------------------------------ helpers
def _k(w: int, h: int) -> float:
    return min(w, h) / 232.0


def _px(base: float, k: float, minimum: int = 1) -> int:
    return max(minimum, round(base * k))


def _fit(img: Image.Image, w: int, h: int) -> Image.Image:
    return ImageOps.fit(img.convert("RGBA"), (w, h), Image.Resampling.LANCZOS)


def _round_cut(img: Image.Image, radius: int, holes=()) -> Image.Image:
    # Resampling/blending can recreate the exact key colour from near-black pixels,
    # so protect the finished artwork right before the intentional cut-outs.
    img = protect_key_color(img)
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    for box in holes:
        d.ellipse(box, fill=0)
    out = Image.new("RGBA", (w, h), TRANSPARENT_KEY)
    out.paste(img, (0, 0), mask)
    return out


def _bottom_scrim(img: Image.Image, start: float = 0.5, strength: int = 210) -> Image.Image:
    w, h = img.size
    col = Image.new("L", (1, h))
    for y in range(h):
        t = max(0.0, min(1.0, (y / h - start) / (1 - start)))
        col.putpixel((0, y), int(t ** 1.6 * strength))
    out = img.copy()
    out.paste(Image.new("RGBA", (w, h), (8, 12, 20, 255)), (0, 0), col.resize((w, h)))
    return out


def _parse(date: str) -> Optional[datetime]:
    try:
        return datetime.strptime(date, "%Y.%m.%d")
    except (TypeError, ValueError):
        return None


@lru_cache(maxsize=512)
def _cached_date(path: str, mtime: float) -> str:
    return photo_date(path)


def _date_of(path: str) -> str:
    try:
        return _cached_date(path, os.path.getmtime(path))
    except OSError:
        return photo_date(path)


def trip_day(path: Optional[str], all_paths: Sequence[str]) -> int:
    """1-based day of the trip: days since the earliest photo in the current set."""
    cur = _parse(_date_of(path)) if path else None
    days = [d for d in (_parse(_date_of(p)) for p in all_paths) if d]
    if not cur or not days:
        return 1
    return (cur - min(days)).days + 1


def _load(path: str) -> Optional[Image.Image]:
    try:
        with Image.open(path) as im:
            return protect_key_color(ImageOps.exif_transpose(im))
    except Exception:
        return None


# ------------------------------------------------------------------ ① travel card
def render_travel_card(img, w, h, dt: Optional[datetime], day: int):
    k = _k(w, h)
    pad = _px(16, k, 12)
    base = _bottom_scrim(_fit(img, w, h))
    d = ImageDraw.Draw(base)
    if dt:
        d.text((pad, h - pad - _px(18, k, 14)), f"{dt.month}월 {dt.day}일",
               font=_font("malgunbd.ttf", _px(22, k, 16)), fill=(255, 255, 255), anchor="ls")
        d.text((pad, h - pad), f"{dt.year} · {_WEEKDAY_KO[dt.weekday()]}요일",
               font=_font("malgun.ttf", _px(11, k, 9)), fill=(225, 230, 238), anchor="ls")
    chip = f"DAY {day}"
    f = _font("malgunbd.ttf", _px(10, k, 9))
    tw = d.textlength(chip, font=f)
    ch = _px(22, k, 18)
    d.rounded_rectangle((pad, pad, pad + tw + ch * 0.8, pad + ch), radius=ch // 2, fill=(255, 255, 255))
    d.text((pad + (tw + ch * 0.8) / 2, pad + ch / 2), chip, font=f, fill=(20, 24, 32), anchor="mm")
    return _round_cut(base, _px(22, k, 14))


# ------------------------------------------------------------------ ② boarding pass
def render_boarding(img, w, h, dt: Optional[datetime], day: int):
    k = _k(w, h)
    stub = _px(62, k, 48)
    side = _px(18, k, 12)
    ph = h - stub
    base = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    base.paste(_fit(img, w, ph), (0, 0))
    d = ImageDraw.Draw(base)

    dash, gap = _px(4, k, 3), _px(5, k, 3)
    for x in range(_px(14, k, 10), w - _px(14, k, 10), dash + gap):
        d.line((x, ph, x + dash, ph), fill=(200, 205, 214), width=1)

    ink, mute, accent = (22, 28, 40), (130, 138, 150), (37, 99, 235)
    small = _font("bahnschrift.ttf", _px(8, k, 7))
    big = _font("bahnschrift.ttf", _px(24, k, 17))
    label_y = ph + _px(12, k, 9)
    value_y = ph + _px(31, k, 24)
    left_val = f"{dt.month:02d}.{dt.day:02d}" if dt else "--.--"
    right_val = f"{day:02d}"
    d.text((side, label_y), "DATE", font=small, fill=mute, anchor="lm")
    d.text((side, value_y), left_val, font=big, fill=ink, anchor="lm")
    d.text((w - side, label_y), "DAY", font=small, fill=mute, anchor="rm")
    d.text((w - side, value_y), right_val, font=big, fill=ink, anchor="rm")

    lx0 = side + d.textlength(left_val, font=big) + _px(12, k, 8)
    lx1 = w - side - d.textlength(right_val, font=big) - _px(12, k, 8)
    for x in range(int(lx0), int(lx1), _px(6, k, 4)):
        d.line((x, value_y, x + _px(3, k, 2), value_y), fill=(170, 178, 190), width=1)
    d.text(((lx0 + lx1) / 2, value_y - 1), "✈", font=_font("seguisym.ttf", _px(16, k, 12)), fill=accent, anchor="mm")

    foot_y = h - _px(11, k, 8)
    if dt:
        d.text((side, foot_y), f"{dt.year} · {_WEEKDAY_EN[dt.weekday()]}", font=small, fill=mute, anchor="lm")
    d.text((w - side, foot_y), "BOARDING PASS", font=small, fill=mute, anchor="rm")

    r = _px(9, k, 6)
    holes = [(-r, ph - r, r, ph + r), (w - 1 - r, ph - r, w - 1 + r, ph + r)]
    return _round_cut(base, _px(16, k, 10), holes)


# ------------------------------------------------------------------ ③ glass date pill
def render_glass(img, w, h, dt: Optional[datetime]):
    k = _k(w, h)
    base = _fit(img, w, h)
    m = _px(12, k, 8)
    bh = _px(30, k, 22)
    text = f"{dt.year}.{dt.month:02d}.{dt.day:02d} · {_WEEKDAY_KO[dt.weekday()]}요일" if dt else ""
    if not text:
        return _round_cut(base, _px(22, k, 14))
    f = _font("malgunbd.ttf", _px(11, k, 9))
    tw = ImageDraw.Draw(base).textlength(text, font=f)
    box = (m, h - m - bh, int(m + tw + _px(28, k, 20)), h - m)

    region = base.crop(box).filter(ImageFilter.GaussianBlur(_px(14, k, 8)))
    region = Image.blend(region, Image.new("RGBA", region.size, (255, 255, 255, 255)), 0.32)
    mask = Image.new("L", region.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, region.width - 1, region.height - 1), radius=bh // 2, fill=255)
    base.paste(region, box[:2], mask)

    d = ImageDraw.Draw(base)
    d.rounded_rectangle(box, radius=bh // 2, outline=(255, 255, 255, 255), width=1)
    light = ImageStat.Stat(region.convert("L")).mean[0] > 150
    d.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, font=f,
           fill=(20, 24, 32) if light else (255, 255, 255), anchor="mm")
    return _round_cut(base, _px(22, k, 14))


# ------------------------------------------------------------------ ④ film date imprint
def render_film_date(img, w, h, dt: Optional[datetime]):
    k = _k(w, h)
    rgb = _fit(img, w, h).convert("RGB")
    warm = Image.merge("RGB", [c.point(lambda v, f=f: min(255, int(v * f))) for c, f in zip(rgb.split(), (1.05, 1.0, 0.93))])
    vig = Image.new("L", (w, h), 0)
    ImageDraw.Draw(vig).ellipse((-w * 0.25, -h * 0.25, w * 1.25, h * 1.25), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(_px(40, k, 20)))
    warm = Image.composite(warm, Image.blend(warm, Image.new("RGB", (w, h), (10, 8, 6)), 0.45), vig)
    warm = Image.blend(warm, Image.effect_noise((w, h), 22).convert("RGB"), 0.05).convert("RGBA")
    if dt:
        stamp = f"'{dt.year % 100:02d} {dt.month:02d} {dt.day:02d}"
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((w - _px(16, k, 10), h - _px(14, k, 9)), stamp,
                                   font=_font("consolab.ttf", _px(15, k, 11)), fill=(255, 140, 40, 255), anchor="rs")
        glow = layer.filter(ImageFilter.GaussianBlur(2.2 * k))
        warm.alpha_composite(glow)
        warm.alpha_composite(glow)
        warm.alpha_composite(layer)
    return _round_cut(warm, _px(18, k, 12))


# ------------------------------------------------------------------ ⑤ passport stamp
def render_passport(img, w, h, dt: Optional[datetime]):
    k = _k(w, h)
    base = _fit(img, w, h)
    sw, sh = _px(100, k, 76), _px(58, k, 44)
    m = _px(10, k, 8)
    layer = Image.new("RGBA", (sw + 2 * m, sh + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    col = (176, 30, 60, 235)
    d.rounded_rectangle((m, m, m + sw, m + sh), radius=_px(10, k, 7), outline=col, width=_px(3, k, 2))
    inset = _px(5, k, 3)
    d.rounded_rectangle((m + inset, m + inset, m + sw - inset, m + sh - inset), radius=_px(7, k, 5), outline=col, width=1)
    cx = m + sw / 2
    d.text((cx, m + sh * 0.25), "ARRIVED", font=_font("bahnschrift.ttf", _px(9, k, 7)), fill=col, anchor="mm")
    if dt:
        d.text((cx, m + sh * 0.53), f"{dt.day:02d} {_MONTH_EN[dt.month - 1]}",
               font=_font("bahnschrift.ttf", _px(17, k, 12)), fill=col, anchor="mm")
        d.text((cx, m + sh * 0.80), str(dt.year), font=_font("bahnschrift.ttf", _px(9, k, 7)), fill=col, anchor="mm")
    alpha = layer.getchannel("A")
    speck = Image.effect_noise(layer.size, 70).point(lambda v: 255 if v > 60 else 0).convert("L")
    layer.putalpha(Image.composite(alpha, alpha.point(lambda v: v // 3), speck))
    layer = layer.rotate(-12, resample=Image.Resampling.BICUBIC, expand=True)
    base.alpha_composite(layer, (w - layer.width - _px(4, k, 2), h - layer.height - _px(2, k, 1)))
    return _round_cut(base, _px(20, k, 12))


# ------------------------------------------------------------------ ⑥ 3-cut strip
def render_strip(imgs: List[Image.Image], w, h, dt: Optional[datetime]):
    k = _k(w, h)
    pad, gap, foot = _px(9, k, 6), _px(6, k, 4), _px(22, k, 16)
    bg = Image.new("RGBA", (w, h), (24, 24, 28, 255))
    cw = (w - 2 * pad - 2 * gap) // 3
    ch = h - 2 * pad - foot
    r = _px(8, k, 5)
    for i, im in enumerate(imgs[:3]):
        cell = _fit(im, cw, ch)
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=r, fill=255)
        bg.paste(cell, (pad + i * (cw + gap), pad), mask)
    d = ImageDraw.Draw(bg)
    cy = h - pad - foot / 2 + 2
    if dt:
        d.text((pad + 2, cy), f"{dt.year}.{dt.month:02d}", font=_font("bahnschrift.ttf", _px(10, k, 8)),
               fill=(230, 230, 236), anchor="lm")
    d.text((w - pad - 2, cy), "● ● ●", font=_font("seguisym.ttf", _px(7, k, 6)), fill=(120, 120, 130), anchor="rm")
    return _round_cut(bg, _px(16, k, 10))


# ------------------------------------------------------------------ entry point
def render(shape: str, img: Image.Image, w: int, h: int, path: Optional[str] = None,
           index: int = 1, all_paths: Sequence[str] = ()) -> Image.Image:
    img = protect_key_color(img)
    dt = _parse(_date_of(path)) if path else _parse(photo_date(None))
    if shape == "travel_card":
        return render_travel_card(img, w, h, dt, trip_day(path, all_paths))
    if shape == "boarding":
        return render_boarding(img, w, h, dt, trip_day(path, all_paths))
    if shape == "glass":
        return render_glass(img, w, h, dt)
    if shape == "film_date":
        return render_film_date(img, w, h, dt)
    if shape == "passport":
        return render_passport(img, w, h, dt)
    if shape == "strip":
        imgs = [img]
        if all_paths and path in all_paths:
            i = list(all_paths).index(path)
            for j in (1, 2):
                nxt = _load(all_paths[(i + j) % len(all_paths)])
                if nxt is not None:
                    imgs.append(nxt)
        while len(imgs) < 3:
            imgs.append(img)
        return render_strip(imgs, w, h, dt)
    raise ValueError(f"unknown travel shape: {shape}")
