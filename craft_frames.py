"""
Non-postal "object" photo frames for the Photo Widget: torn paper, ticket,
masking tape, tag, cassette label and slide mount.

Sizing follows the agreed requirements: thin borders (~15-19px at the default
320x240 widget) and small captions that fit snugly inside the margin instead of
adding a wide strip. All dimensions scale with the widget's short side.

Like stamp_frames, outputs are RGBA images where TRANSPARENT_KEY pixels become
see-through on the desktop, so every cut-out uses hard (non-antialiased) edges.
"""

import math
import random
import zlib
from typing import Optional

from PIL import Image, ImageChops, ImageDraw, ImageOps

from stamp_frames import TRANSPARENT_KEY, _font, _paper, photo_date, protect_key_color

CRAFT_SHAPES = ("torn", "ticket", "tape", "tag", "cassette", "slide")


def _k(w: int, h: int) -> float:
    """Scale factor relative to the default widget's drawable short side (232px)."""
    return min(w, h) / 232.0


def _px(base: float, k: float, minimum: int = 1) -> int:
    return max(minimum, round(base * k))


def _fit(img: Image.Image, box) -> Image.Image:
    return ImageOps.fit(img.convert("RGBA"), (box[2] - box[0], box[3] - box[1]), Image.Resampling.LANCZOS)


def _apply_mask(img: Image.Image, mask: Image.Image) -> Image.Image:
    out = Image.new("RGBA", img.size, TRANSPARENT_KEY)
    out.paste(img, (0, 0), mask)
    return out


def _seed(path: Optional[str], w: int, h: int) -> int:
    """Stable per-photo randomness so a photo's frame doesn't change on re-render."""
    return zlib.crc32(f"{path or ''}|{w}x{h}".encode("utf-8"))


# ---------------------------------------------------------------- ① torn paper
def _torn_edge(length: int, depth: int, rnd: random.Random, step: int):
    """Random-walk offsets (0..depth) along an edge, sampled every `step` px."""
    pts, v = [], rnd.uniform(0, depth)
    for p in range(0, length + step, step):
        v = min(depth, max(0.0, v + rnd.uniform(-depth * 0.6, depth * 0.6)))
        pts.append((min(p, length), v))
    return pts


def render_torn(img, w, h, date="", path=None):
    k = _k(w, h)
    rnd = random.Random(_seed(path, w, h))
    depth = _px(5, k, 3)
    step = _px(4, k, 3)
    pad = _px(17, k, 12)
    text_px = _px(10, k, 9)

    bottom = max(pad, text_px + depth + 6)  # keep the caption clear of the torn edge
    paper = _paper(w, h, (248, 246, 240))
    box = (pad, pad, w - pad, h - bottom)
    paper.paste(_fit(img, box), box[:2])
    d = ImageDraw.Draw(paper)
    if date:
        cap_y = (box[3] + h - depth) // 2
        d.text((w - pad, cap_y), date, font=_font("segoepr.ttf", text_px), fill=(96, 92, 86), anchor="rm")

    poly = []
    poly += [(x, y) for x, y in _torn_edge(w - 1, depth, rnd, step)]                         # top
    poly += [(w - 1 - y, x) for x, y in _torn_edge(h - 1, depth, rnd, step)]                 # right
    poly += [(w - 1 - x, h - 1 - y) for x, y in _torn_edge(w - 1, depth, rnd, step)]         # bottom
    poly += [(y, h - 1 - x) for x, y in _torn_edge(h - 1, depth, rnd, step)]                 # left
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    return _apply_mask(paper, mask)


# ---------------------------------------------------------------- ② ticket
def render_ticket(img, w, h, date="", index=1):
    k = _k(w, h)
    pad = _px(15, k, 10)
    stub_w = _px(40, k, 28)
    notch_r = _px(9, k, 6)
    radius = _px(8, k, 5)
    text_px = _px(11, k, 9)
    paper_c, ink = (246, 240, 226), (36, 92, 98)

    base = _paper(w, h, paper_c)
    stub_x = w - stub_w
    box = (pad, pad, stub_x - pad // 2, h - pad)
    base.paste(_fit(img, box), box[:2])
    d = ImageDraw.Draw(base)
    d.rectangle((box[0] - 1, box[1] - 1, box[2], box[3]), outline=(214, 204, 182), width=1)

    dash, gap = _px(5, k, 3), _px(4, k, 3)
    y = notch_r + gap
    while y < h - notch_r - gap:
        d.line((stub_x, y, stub_x, min(y + dash, h - notch_r - gap)), fill=ink, width=1)
        y += dash + gap

    # Vertical caption on the stub: rendered horizontally, then rotated 90°.
    label = f"No.{index:02d}  ·  {date}" if date else f"No.{index:02d}"
    f = _font("bahnschrift.ttf", text_px)
    tw = int(d.textlength(label, font=f)) + 4
    strip = Image.new("RGBA", (tw, text_px + 6), paper_c + (255,))
    ImageDraw.Draw(strip).text((tw // 2, (text_px + 6) // 2), label, font=f, fill=ink, anchor="mm")
    strip = strip.rotate(90, expand=True)
    sx = stub_x + (stub_w - strip.width) // 2
    sy = (h - strip.height) // 2
    if strip.height <= h - 2 * notch_r:
        base.paste(strip, (sx, sy))

    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    for cy in (0, h - 1):
        md.ellipse((stub_x - notch_r, cy - notch_r, stub_x + notch_r, cy + notch_r), fill=0)
    return _apply_mask(base, mask)


# ---------------------------------------------------------------- ③ masking tape
def _tape_polygon(cx, cy, length, width, angle_deg, rnd, teeth=5):
    """A strip of tape centred at (cx, cy) with torn zig-zag ends."""
    a = math.radians(angle_deg)
    ux, uy = math.cos(a), math.sin(a)          # along the tape
    vx, vy = -uy, ux                           # across the tape
    hl, hw = length / 2, width / 2

    def pt(u, v):
        return (cx + ux * u + vx * v, cy + uy * u + vy * v)

    poly = [pt(-hl, -hw), pt(hl, -hw)]
    for i in range(1, teeth):
        poly.append(pt(hl + rnd.uniform(-2, 2) * (1 if i % 2 else -1), -hw + width * i / teeth))
    poly += [pt(hl, hw), pt(-hl, hw)]
    for i in range(teeth - 1, 0, -1):
        poly.append(pt(-hl + rnd.uniform(-2, 2) * (1 if i % 2 else -1), -hw + width * i / teeth))
    return poly


def render_tape(img, w, h, date="", path=None):
    k = _k(w, h)
    rnd = random.Random(_seed(path, w, h))
    inset = _px(9, k, 6)          # room for tape to overhang the paper
    pad = _px(10, k, 7)
    bottom = _px(19, k, 14)
    text_px = _px(10, k, 9)
    tape_c = (236, 218, 168)

    canvas = Image.new("RGBA", (w, h), TRANSPARENT_KEY)
    paper_box = (inset, inset, w - inset, h - inset)
    paper = _paper(paper_box[2] - paper_box[0], paper_box[3] - paper_box[1], (250, 250, 247))
    pw, ph = paper.size
    box = (pad, pad, pw - pad, ph - bottom)
    paper.paste(_fit(img, box), box[:2])
    if date:
        ImageDraw.Draw(paper).text((pw - pad, (box[3] + ph) // 2), date,
                                   font=_font("segoepr.ttf", text_px), fill=(90, 90, 96), anchor="rm")
    canvas.paste(paper, paper_box[:2])

    paper_mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(paper_mask).rectangle((paper_box[0], paper_box[1], paper_box[2] - 1, paper_box[3] - 1), fill=255)

    tape_mask = Image.new("L", (w, h), 0)
    tl, tw_ = _px(64, k, 40), _px(18, k, 12)
    td = ImageDraw.Draw(tape_mask)
    td.polygon(_tape_polygon(inset + tl * 0.22, inset + tl * 0.12, tl, tw_, -38 + rnd.uniform(-5, 5), rnd), fill=255)
    td.polygon(_tape_polygon(w - inset - tl * 0.22, inset + tl * 0.12, tl, tw_, 38 + rnd.uniform(-5, 5), rnd), fill=255)

    solid = Image.new("RGBA", (w, h), tape_c + (255,))
    # Over the paper/photo the tape is translucent; past the paper edge it's opaque
    # (blending with the transparency key colour would leave a dark fringe).
    canvas.paste(Image.blend(canvas, solid, 0.72), (0, 0), ImageChops.multiply(tape_mask, paper_mask))
    canvas.paste(solid, (0, 0), ImageChops.multiply(tape_mask, ImageChops.invert(paper_mask)))
    return canvas


# ---------------------------------------------------------------- ④ tag
def render_tag(img, w, h, date="", path=None):
    k = _k(w, h)
    pad = _px(15, k, 10)
    bottom = _px(19, k, 14)
    left_w = _px(38, k, 26)
    chamfer = _px(26, k, 18)
    hole_r = _px(7, k, 5)
    text_px = _px(10, k, 9)
    kraft, ink = (206, 174, 130), (78, 52, 30)

    base = _paper(w, h, kraft)
    box = (left_w, pad, w - pad, h - bottom)
    base.paste(_fit(img, box), box[:2])
    d = ImageDraw.Draw(base)
    d.rectangle((box[0] - 1, box[1] - 1, box[2], box[3]), outline=(170, 138, 98), width=1)
    if date:
        d.text((box[2], (box[3] + h) // 2), date, font=_font("consolab.ttf", text_px), fill=ink, anchor="rm")

    hx, hy = left_w // 2 + 1, h // 2
    ring = hole_r + _px(4, k, 3)
    d.ellipse((hx - ring, hy - ring, hx + ring, hy + ring), fill=(232, 214, 184), outline=(170, 138, 98))

    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(chamfer, 0), (w - 1, 0), (w - 1, h - 1), (chamfer, h - 1), (0, h - 1 - chamfer), (0, chamfer)], fill=255)
    md.ellipse((hx - hole_r, hy - hole_r, hx + hole_r, hy + hole_r), fill=0)
    return _apply_mask(base, mask)


# ---------------------------------------------------------------- ⑤ cassette label
def render_cassette(img, w, h, date="", index=1):
    k = _k(w, h)
    pad = _px(14, k, 10)
    label_h = _px(20, k, 15)
    bottom = _px(18, k, 13)
    chamfer = _px(16, k, 11)
    radius = _px(9, k, 6)
    text_px = _px(10, k, 9)
    shell = (44, 46, 52)

    base = Image.new("RGBA", (w, h), shell + (255,))
    d = ImageDraw.Draw(base)

    label = (pad, pad, w - pad, pad + label_h)
    d.rectangle(label, fill=(246, 241, 228))
    stripe_y = label[3] - _px(4, k, 3)
    d.rectangle((label[0], stripe_y, label[2], label[3]), fill=(228, 104, 72))
    side = "A" if index % 2 else "B"
    caption = f"SIDE {side}   {date}" if date else f"SIDE {side}"
    d.text((label[0] + _px(6, k, 4), (label[1] + stripe_y) // 2), caption,
           font=_font("segoepr.ttf", text_px), fill=(40, 40, 60), anchor="lm")

    box = (pad, label[3], w - pad, h - bottom)
    base.paste(_fit(img, box), box[:2])

    screw = _px(3, k, 2)
    off = _px(6, k, 4)
    for sx, sy in ((off, off), (w - 1 - off, off), (off + chamfer // 2, h - 1 - off), (w - 1 - off - chamfer // 2, h - 1 - off)):
        d.ellipse((sx - screw, sy - screw, sx + screw, sy + screw), fill=(92, 95, 104))

    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    md.polygon([(0, h - 1 - chamfer), (chamfer, h - 1), (0, h - 1)], fill=0)
    md.polygon([(w - 1, h - 1 - chamfer), (w - 1 - chamfer, h - 1), (w - 1, h - 1)], fill=0)
    return _apply_mask(base, mask)


# ---------------------------------------------------------------- ⑥ slide mount
def render_slide(img, w, h, date="", index=1):
    k = _k(w, h)
    side = _px(17, k, 12)
    top = _px(21, k, 15)
    radius = _px(8, k, 5)
    window_r = _px(10, k, 6)
    text_px = _px(9, k, 8)
    plastic, ink = (238, 236, 231), (120, 122, 130)

    base = _paper(w, h, plastic)
    box = (side, top, w - side, h - side)
    photo = _fit(img, box)
    wmask = Image.new("L", photo.size, 0)
    ImageDraw.Draw(wmask).rounded_rectangle((0, 0, photo.width - 1, photo.height - 1), radius=window_r, fill=255)
    base.paste(photo, box[:2], wmask)

    d = ImageDraw.Draw(base)
    d.rounded_rectangle((box[0] - 1, box[1] - 1, box[2], box[3]), radius=window_r + 1, outline=(196, 194, 188), width=1)
    d.rounded_rectangle((box[0] - 2, box[1] - 2, box[2] + 1, box[3] + 1), radius=window_r + 2, outline=(252, 252, 250), width=1)
    cy = top // 2 + 1
    f = _font("consolab.ttf", text_px)
    if date:
        d.text((side, cy), date, font=f, fill=ink, anchor="lm")
    d.text((w - side, cy), f"{index:02d}", font=f, fill=ink, anchor="rm")

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    return _apply_mask(base, mask)


def render(shape: str, img: Image.Image, w: int, h: int, path: Optional[str] = None, index: int = 1) -> Image.Image:
    img = protect_key_color(img)
    date = photo_date(path)
    if shape == "torn":
        return render_torn(img, w, h, date=date, path=path)
    if shape == "ticket":
        return render_ticket(img, w, h, date=date, index=index)
    if shape == "tape":
        return render_tape(img, w, h, date=date, path=path)
    if shape == "tag":
        return render_tag(img, w, h, date=date, path=path)
    if shape == "cassette":
        return render_cassette(img, w, h, date=date, index=index)
    if shape == "slide":
        return render_slide(img, w, h, date=date, index=index)
    raise ValueError(f"unknown craft shape: {shape}")
