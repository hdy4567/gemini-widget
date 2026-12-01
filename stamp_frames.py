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

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

TRANSPARENT_KEY = (1, 1, 1, 255)
STAMP_SHAPES = ("stamp", "stamp_dark", "postmark", "airmail", "stamp_sheet")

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
    """Returns (paper, ink) colors tuned to the photo: warm cream paper with a
    hint of the photo's average tone, and a deep ink taken from its darker hues."""
    small = photo.convert("RGB").resize((48, 48))
    avg = [sum(c) / len(c) for c in zip(*small.getdata())]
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
                 hole_fill=TRANSPARENT_KEY, with_postmark: bool = False,
                 dark: bool = False) -> Image.Image:
    s = min(w, h)
    pad = max(14, int(s * 0.085))
    caption_h = int(s * 0.10)
    if dark:
        paper_c, ink = (34, 38, 48), (206, 214, 228)
    else:
        paper_c, ink = _palette(img)

    bg = _paper(w, h, paper_c)
    box = (pad, pad, w - pad, h - pad - caption_h)
    photo = ImageOps.fit(img.convert("RGBA"), (box[2] - box[0], box[3] - box[1]), Image.Resampling.LANCZOS)
    bg.paste(photo, box[:2])

    d = ImageDraw.Draw(bg)
    rule = tuple(min(255, int(c * 1.35)) for c in paper_c) if dark else tuple(int(c * 0.78) for c in paper_c)
    d.rectangle((box[0] - 1, box[1] - 1, box[2], box[3]), outline=rule, width=1)

    cap_y = (box[3] + h - pad // 2) // 2
    if date:
        d.text((box[0], cap_y), date, font=_font("georgiai.ttf", max(9, int(s * 0.05))), fill=ink, anchor="lm")
    if value:
        d.text((box[2], cap_y), value, font=_font("georgiab.ttf", max(12, int(s * 0.088))), fill=ink, anchor="rm")

    if with_postmark:
        bg = _postmark(bg, int(box[0] + s * 0.17), int(box[1] + s * 0.15), int(s * 0.16), date, ink)
        d = ImageDraw.Draw(bg)

    _perforate(d, w, h, fill=hole_fill)
    return bg


def _postmark(bg: Image.Image, cx: int, cy: int, r: int, date: str, ink) -> Image.Image:
    """Circular date cancellation + wavy lines, inked with slight unevenness."""
    layer = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    col = ink + (165,)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=2)
    d.ellipse((cx - r * 0.7, cy - r * 0.7, cx + r * 0.7, cy + r * 0.7), outline=col, width=1)

    short = date[2:] if len(date) == 10 else date  # 2026.11.30 -> 26.11.30
    d.text((cx, cy), short, font=_font("consolab.ttf", max(8, int(r * 0.34))), fill=col, anchor="mm")

    f = _font("consolab.ttf", max(7, int(r * 0.22)))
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
        d.line(pts, fill=col, width=2)

    # Uneven ink: knock alpha down in random speckles
    alpha = layer.getchannel("A")
    speckle = Image.effect_noise(bg.size, 70).point(lambda v: 255 if v > 80 else 0).convert("L")
    alpha = Image.composite(alpha, alpha.point(lambda v: v // 3), speckle)
    layer.putalpha(alpha.filter(ImageFilter.GaussianBlur(0.3)))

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
    photo = ImageOps.fit(img.convert("RGBA"), (box[2] - box[0], box[3] - box[1]), Image.Resampling.LANCZOS)
    pat.paste(photo, box[:2])

    ink = (30, 70, 150)
    cy = (box[3] + h - band) // 2
    pd.text((box[0], cy), "PAR AVION", font=_font("georgiab.ttf", max(9, int(s * 0.052))), fill=ink, anchor="lm")
    if date:
        pd.text((box[2], cy), date, font=_font("georgiai.ttf", max(9, int(s * 0.048))), fill=ink, anchor="rm")
    return _rounded_cut(pat, max(8, int(s * 0.04)))


def render_stamp_sheet(img: Image.Image, w: int, h: int, date: str = "", index: int = 1) -> Image.Image:
    """Souvenir sheet: a perforated stamp mounted on a deep navy margin."""
    s = min(w, h)
    sheet = (34, 52, 74, 255)
    base = Image.new("RGBA", (w, h), sheet)
    m = max(14, int(s * 0.09))
    top = m + int(s * 0.06)
    stamp = render_stamp(img, w - 2 * m, h - top - m, date=date, hole_fill=sheet)
    base.paste(stamp, (m, top))

    d = ImageDraw.Draw(base)
    ty = (m + top) // 2 - 2
    year = date[:4] if date else time.strftime("%Y")
    d.text((m + 2, ty), f"MEMORIES · {year}", font=_font("georgiab.ttf", max(9, int(s * 0.05))),
           fill=(226, 214, 180), anchor="lm")
    d.text((w - m - 2, ty), f"No. {index:02d}", font=_font("georgiai.ttf", max(9, int(s * 0.045))),
           fill=(180, 190, 205), anchor="rm")
    return _rounded_cut(base, max(10, int(s * 0.06)))


def render(shape: str, img: Image.Image, w: int, h: int, path: Optional[str] = None, index: int = 1) -> Image.Image:
    img = protect_key_color(img)
    date = photo_date(path)
    if shape == "stamp_dark":
        return render_stamp(img, w, h, date=date, dark=True)
    if shape == "postmark":
        return render_stamp(img, w, h, date=date, with_postmark=True)
    if shape == "airmail":
        return render_airmail(img, w, h, date=date)
    if shape == "stamp_sheet":
        return render_stamp_sheet(img, w, h, date=date, index=index)
    return render_stamp(img, w, h, date=date)
