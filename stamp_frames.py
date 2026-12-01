"""
Postage-stamp style photo frames for the Photo Widget.

Every renderer returns an RGBA image where pixels equal to TRANSPARENT_KEY are
see-through on the desktop (Tk -transparentcolor). Because colorkey transparency
is all-or-nothing, all cut-outs (perforations, rounded corners) use hard edges.
"""

import math
import os
import time
from typing import Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat

TRANSPARENT_KEY = (1, 1, 1, 255)
STAMP_SHAPES = ("stamp", "postmark", "airmail")

_FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
_font_cache = {}


def _font(name: str, size: int):
    key = (name, size)
    if key not in _font_cache:
        try:
            _font_cache[key] = ImageFont.truetype(os.path.join(_FONT_DIR, name), size)
        except OSError:
            _font_cache[key] = ImageFont.load_default()
    return _font_cache[key]


def protect_key_color(img: Image.Image) -> Image.Image:
    """Nudges pure (1,1,1) photo pixels so they don't punch holes in the widget."""
    rgb = img.convert("RGB").point(lambda v: 2 if v == 1 else v)
    return rgb.convert("RGBA")


def fit_photo(img: Image.Image, size) -> Image.Image:
    """Crop-and-resize a photo to `size`, then re-protect the key colour.
    LANCZOS resampling can average near-black pixels into exactly (1,1,1),
    which would show the desktop through dark areas, so protection must run
    after the resize, not only before it."""
    fitted = ImageOps.fit(img.convert("RGBA"), size, Image.Resampling.LANCZOS)
    return protect_key_color(fitted)


def photo_date(path: Optional[str]) -> str:
    """EXIF DateTimeOriginal (or file mtime) formatted as YYYY.MM.DD."""
    if path:
        try:
            with Image.open(path) as im:
                exif = im.getexif()
                raw = exif.get_ifd(0x8769).get(36867) or exif.get(306)
                if raw:
                    return str(raw)[:10].replace(":", ".")
        except Exception:
            pass
        try:
            return time.strftime("%Y.%m.%d", time.localtime(os.path.getmtime(path)))
        except OSError:
            pass
    return time.strftime("%Y.%m.%d")


def _palette(photo: Image.Image):
    """Returns (paper, ink) colors tuned to the photo: warm beige paper with a
    hint of the photo's average tone, and a deep ink taken from its darker hues."""
    small = photo.convert("RGB").resize((48, 48))
    pixels = getattr(small, "get_flattened_data", small.getdata)()
    avg = [sum(c) / len(c) for c in zip(*pixels)]
    paper = tuple(int(b * 0.88 + a * 0.12) for b, a in zip((247, 242, 231), avg))

    quant = small.quantize(colors=6).convert("RGB")
    counts = sorted(quant.getcolors(48 * 48), reverse=True)

    def lum(c):
        return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]

    candidates = [c for _, c in counts if 35 < lum(c) < 150] or [tuple(int(v) for v in avg)]
    base = min(candidates, key=lum)
    scale = 70 / max(1.0, lum(base))
    ink = tuple(max(2, min(120, int(v * scale))) for v in base)
    return paper, ink


def _paper(w: int, h: int, color) -> Image.Image:
    """Off-white paper with a faint grain."""
    paper = Image.new("RGB", (w, h), color)
    noise = Image.effect_noise((w, h), 18).convert("RGB")
    return Image.blend(paper, noise, 0.035).convert("RGBA")


def _perforate(draw: ImageDraw.ImageDraw, w: int, h: int, fill=TRANSPARENT_KEY):
    """Evenly spaced perforations with a hole on each corner, symmetric on every edge."""
    s = min(w, h)
    target = max(14.0, s * 0.065)
    r = max(4, round(target * 0.32))
    for length, horizontal in ((w, True), (h, False)):
        n = max(2, round((length - 1) / target))
        step = (length - 1) / n
        for i in range(n + 1):
            p = i * step
            if horizontal:
                for y in (0, h - 1):
                    draw.ellipse((p - r, y - r, p + r, y + r), fill=fill)
            else:
                for x in (0, w - 1):
                    draw.ellipse((x - r, p - r, x + r, p + r), fill=fill)


def render_stamp(img: Image.Image, w: int, h: int, date: str = "", value: str = "430",
                 hole_fill=TRANSPARENT_KEY) -> Image.Image:
    s = min(w, h)
    pad = max(12, int(s * 0.06))
    caption_h = max(4, int(s * 0.018))
    paper_c, ink = (248, 247, 244), (55, 58, 66)

    bg = _paper(w, h, paper_c)
    box = (pad, pad, w - pad, h - pad - caption_h)
    photo = fit_photo(img, (box[2] - box[0], box[3] - box[1]))
    bg.paste(photo, box[:2])

    d = ImageDraw.Draw(bg)
    rule = tuple(int(c * 0.78) for c in paper_c)
    d.rectangle((box[0] - 1, box[1] - 1, box[2], box[3]), outline=rule, width=1)

    perf_r = max(4, round(max(14.0, s * 0.065) * 0.32))
    cap_y = (box[3] + h - 1 - perf_r) // 2
    text_px = max(11, round(11 * (s / 232.0)))
    if date:
        d.text((box[0], cap_y), date, font=_font("georgiai.ttf", text_px), fill=ink, anchor="lm")
    if value:
        d.text((box[2], cap_y), value, font=_font("georgiab.ttf", text_px), fill=ink, anchor="rm")

    _perforate(d, w, h, fill=hole_fill)
    return bg


def render_postmark(img: Image.Image, w: int, h: int, date: str = "", value: str = "430") -> Image.Image:
    """Postmarked stamp with its own layout (not shared with the plain stamp).
    At the default 320x240 size: 13px top/left/right, 19px bottom, 11px captions
    sitting inside the bottom margin (no extra strip)."""
    s = min(w, h)
    k = s / 232.0  # 232 = short side of the default 320x240 widget's drawable area
    pad = max(12, round(13 * k))
    bottom = max(19, round(19 * k))
    text_px = max(11, round(11 * k))
    paper_c, ink = _palette(img)

    bg = _paper(w, h, paper_c)
    box = (pad, pad, w - pad, h - bottom)
    photo = fit_photo(img, (box[2] - box[0], box[3] - box[1]))
    bg.paste(photo, box[:2])

    d = ImageDraw.Draw(bg)
    rule = tuple(int(c * 0.78) for c in paper_c)
    d.rectangle((box[0] - 1, box[1] - 1, box[2], box[3]), outline=rule, width=1)

    perf_r = max(4, round(max(14.0, s * 0.065) * 0.32))
    cap_y = (box[3] + h - 1 - perf_r) // 2 + 1
    if date:
        d.text((box[0], cap_y), date, font=_font("georgiai.ttf", text_px), fill=ink, anchor="lm")
    if value:
        d.text((box[2], cap_y), value, font=_font("georgiab.ttf", text_px), fill=ink, anchor="rm")

    bg = _postmark(bg, int(box[0] + s * 0.17), int(box[1] + s * 0.15), int(s * 0.16), date, ink)
    _perforate(ImageDraw.Draw(bg), w, h)
    return bg


def _postmark(bg: Image.Image, cx: int, cy: int, r: int, date: str, ink) -> Image.Image:
    """Circular date cancellation + wavy lines, inked with medium (+50%) contrast.
    Automatically switches to white ink when the postmark region is dark."""
    x0, y0 = max(0, cx - r), max(0, cy - r)
    x1, y1 = min(bg.width, int(cx + r * 2.6)), min(bg.height, cy + r)
    if x1 > x0 and y1 > y0:
        avg_luma = ImageStat.Stat(bg.crop((x0, y0, x1, y1)).convert("L")).mean[0]
        if avg_luma < 55:
            ink = (245, 244, 240)

    layer = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    col = ink + (217,)  # ~80% average opacity after 15% speckle at 0.6x
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=3)
    d.ellipse((cx - r * 0.7, cy - r * 0.7, cx + r * 0.7, cy + r * 0.7), outline=col, width=2)

    short = date[2:] if len(date) == 10 else date  # 2026.11.30 -> 26.11.30
    d.text((cx, cy), short, font=_font("consolab.ttf", max(10, round(r * 0.38))), fill=col, anchor="mm")

    f = _font("consolab.ttf", max(8, round(r * 0.25)))
    label = "PHOTO POST"
    span = 120
    tile = max(16, int(r * 0.5))
    for i, ch in enumerate(label):
        ang = math.radians(-90 - span / 2 + span * i / (len(label) - 1))
        tx, ty = cx + r * 0.85 * math.cos(ang), cy + r * 0.85 * math.sin(ang)
        glyph = Image.new("RGBA", (tile, tile), (0, 0, 0, 0))
        ImageDraw.Draw(glyph).text((tile / 2, tile / 2), ch, font=f, fill=col, anchor="mm")
        glyph = glyph.rotate(-math.degrees(ang) - 90, resample=Image.Resampling.BICUBIC)
        layer.alpha_composite(glyph, (int(tx - tile / 2), int(ty - tile / 2)))

    for k in range(4):
        yy = cy - r * 0.45 + k * r * 0.3
        pts = [(x, yy + math.sin((x - cx) / (r * 0.28)) * r * 0.08)
               for x in range(int(cx + r + 4), int(cx + r * 3.2), 2)]
        d.line(pts, fill=col, width=3)

    # Uneven ink: knock alpha down to 0.6x in ~15% speckles, no blur
    alpha = layer.getchannel("A")
    speckle = Image.effect_noise(bg.size, 70).point(lambda v: 255 if v > 55 else 0).convert("L")
    alpha = Image.composite(alpha, alpha.point(lambda v: int(v * 0.6)), speckle)
    layer.putalpha(alpha)

    out = bg.copy()
    out.alpha_composite(layer)
    return out


def _rounded_cut(img: Image.Image, radius: int) -> Image.Image:
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    out = Image.new("RGBA", (w, h), TRANSPARENT_KEY)
    out.paste(img, (0, 0), mask)
    return out


def render_airmail(img: Image.Image, w: int, h: int, date: str = "") -> Image.Image:
    s = min(w, h)
    band = max(10, int(s * 0.06))
    cream = (248, 244, 236, 255)
    colors = [(200, 40, 50, 255), cream, (30, 70, 150, 255), cream]
    stripe = band * 1.6

    pat = Image.new("RGBA", (w, h), cream)
    pd = ImageDraw.Draw(pat)
    x, i = -float(w + h), 0
    while x < w + h:
        pd.polygon([(x, 0), (x + stripe, 0), (x + stripe + h, h), (x + h, h)], fill=colors[i % 4])
        x += stripe
        i += 1
    pd.rectangle((band, band, w - band - 1, h - band - 1), fill=cream)

    pad = band + max(6, int(s * 0.035))
    caption_h = int(s * 0.09)
    box = (pad, pad, w - pad, h - pad - caption_h)
    photo = fit_photo(img, (box[2] - box[0], box[3] - box[1]))
    pat.paste(photo, box[:2])

    ink = (30, 70, 150)
    cy = (box[3] + h - band) // 2
    pd.text((box[0], cy), "PAR AVION", font=_font("georgiab.ttf", max(9, int(s * 0.052))), fill=ink, anchor="lm")
    if date:
        pd.text((box[2], cy), date, font=_font("georgiai.ttf", max(9, int(s * 0.048))), fill=ink, anchor="rm")
    return _rounded_cut(pat, max(8, int(s * 0.04)))


def render(shape: str, img: Image.Image, w: int, h: int, path: Optional[str] = None, index: int = 1) -> Image.Image:
    img = protect_key_color(img)
    date = photo_date(path)
    if shape == "postmark":
        return render_postmark(img, w, h, date=date)
    if shape == "airmail":
        return render_airmail(img, w, h, date=date)
    return render_stamp(img, w, h, date=date)
