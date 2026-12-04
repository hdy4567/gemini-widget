"""
Rendering and geo helpers for the Earth widget.

- Sharp satellite imagery: a mosaic of map tiles cropped around the point at
  native resolution (no stretching a single 256px tile into a 4:3 box).
- Travel info: great-circle distance and estimated flight time from "home",
  local time (nearest tz city from the bundled tzdata zone table) and day/night.
- A full-bleed card: satellite photo, bottom scrim with place name, country,
  coordinates and the flight line, a local-time pill, and a mini world map with
  the route from home to the destination.

Output images use TRANSPARENT_KEY for the see-through rounded corners (Tk
colorkey), so the artwork is key-protected before the corners are cut.
"""

import io
import math
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Callable, Optional, Tuple
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

TRANSPARENT_KEY = (1, 1, 1, 255)
TILE = 256
EARTH_RADIUS_KM = 6371.0
CRUISE_KMH = 830.0
TAXI_CLIMB_H = 0.5

_FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")


@dataclass
class EarthItem:
    name: str
    lat: float
    lon: float
    zoom: int
    image: Optional[Image.Image] = None     # raw satellite crop, widget-sized
    country: str = ""
    country_code: str = ""
    unesco: bool = False
    temp_c: Optional[float] = None
    extra: dict = field(default_factory=dict)


# ------------------------------------------------------------------ fonts
@lru_cache(maxsize=64)
def font(name: str, size: int):
    try:
        return ImageFont.truetype(os.path.join(_FONT_DIR, name), size)
    except OSError:
        return ImageFont.load_default()


# ------------------------------------------------------------------ geo math
def world_px(lat: float, lon: float, zoom: int) -> Tuple[float, float]:
    """Web-Mercator global pixel coordinates at `zoom`."""
    lat = max(-85.05112878, min(85.05112878, lat))
    n = TILE * (2 ** zoom)
    x = (lon + 180.0) / 360.0 * n
    s = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def haversine_km(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(h)))


def flight_hours(km: float) -> Optional[float]:
    """Rough door-less airtime: cruise speed + fixed taxi/climb. None if too close to fly."""
    if km < 150:
        return None
    return km / CRUISE_KMH + TAXI_CLIMB_H


def format_flight(km: float) -> str:
    hours = flight_hours(km)
    dist = f"{km:,.0f}km"
    if hours is None:
        return f"{dist} · 가까운 곳"
    h, m = int(hours), int(round((hours - int(hours)) * 60 / 5) * 5)
    if m == 60:
        h, m = h + 1, 0
    return f"{dist} · 약 {h}시간 {m:02d}분" if h else f"{dist} · 약 {m}분"


def format_coords(lat: float, lon: float) -> str:
    return f"{abs(lat):.2f}°{'N' if lat >= 0 else 'S'} {abs(lon):.2f}°{'E' if lon >= 0 else 'W'}"


# ------------------------------------------------------------------ time zones
def _iso6709(text: str) -> Tuple[float, float]:
    """Parses zone.tab coordinates like +3540+13945 or -332830-0703700."""
    split = max(text.rfind("+"), text.rfind("-"))
    lat_s, lon_s = text[:split], text[split:]

    def conv(s, deg_digits):
        sign = -1 if s[0] == "-" else 1
        s = s[1:]
        d = int(s[:deg_digits])
        m = int(s[deg_digits:deg_digits + 2])
        sec = int(s[deg_digits + 2:] or 0)
        return sign * (d + m / 60 + sec / 3600)

    return conv(lat_s, 2), conv(lon_s, 3)


@lru_cache(maxsize=1)
def _zone_table():
    """[(country_code, lat, lon, tz_name)] from tzdata's zone.tab."""
    try:
        import tzdata
        path = os.path.join(os.path.dirname(tzdata.__file__), "zoneinfo", "zone.tab")
        rows = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue
                parts = line.rstrip("\n").split("\t")
                lat, lon = _iso6709(parts[1])
                rows.append((parts[0].upper(), lat, lon, parts[2]))
        return rows
    except Exception:
        return []


def nearest_timezone(lat: float, lon: float, country_code: str = "") -> Optional[str]:
    """Time zone of the nearest tz reference city (restricted to the country when known)."""
    rows = _zone_table()
    if country_code:
        same = [r for r in rows if r[0] == country_code.upper()]
        rows = same or rows
    if not rows:
        return None
    return min(rows, key=lambda r: haversine_km((lat, lon), (r[1], r[2])))[3]


def local_time(lat: float, lon: float, country_code: str = "", now: Optional[datetime] = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    tz = nearest_timezone(lat, lon, country_code)
    if tz:
        try:
            return now.astimezone(ZoneInfo(tz))
        except Exception:
            pass
    # fallback: solar offset from longitude
    from datetime import timedelta
    return (now + timedelta(hours=round(lon / 15))).replace(tzinfo=None)


def is_daytime(lon: float, now: Optional[datetime] = None) -> bool:
    """Day if local *solar* time is between 06:00 and 18:00 (good enough for an icon)."""
    now = now or datetime.now(timezone.utc)
    solar = (now.hour + now.minute / 60 + lon / 15) % 24
    return 6 <= solar < 18


# ------------------------------------------------------------------ imagery
def _tile_or_parent(x: int, y: int, zoom: int, fetch_tile, max_up: int = 2) -> Image.Image:
    """Some remote areas have no imagery at high zoom (HTTP 404). Fall back to the
    matching quadrant of a lower-zoom parent tile, upscaled."""
    try:
        return fetch_tile(x, y, zoom)
    except Exception:
        if max_up <= 0 or zoom <= 1:
            raise
    parent = _tile_or_parent(x // 2, y // 2, zoom - 1, fetch_tile, max_up - 1)
    half = TILE // 2
    qx, qy = (x % 2) * half, (y % 2) * half
    return parent.crop((qx, qy, qx + half, qy + half)).resize((TILE, TILE), Image.Resampling.LANCZOS)


def fetch_mosaic(lat: float, lon: float, zoom: int, w: int, h: int,
                 fetch_tile: Callable[[int, int, int], Image.Image]) -> Image.Image:
    """Crops a w x h window centred on (lat, lon) at native tile resolution,
    stitching as many tiles as needed (x wraps around the antimeridian)."""
    cx, cy = world_px(lat, lon, zoom)
    n = 2 ** zoom
    max_px = TILE * n
    left = cx - w / 2
    top = min(max(0.0, cy - h / 2), max_px - h)
    tx0, ty0 = math.floor(left / TILE), math.floor(top / TILE)
    tx1, ty1 = math.floor((left + w - 1) / TILE), math.floor((top + h - 1) / TILE)
    canvas = Image.new("RGB", ((tx1 - tx0 + 1) * TILE, (ty1 - ty0 + 1) * TILE), (20, 24, 32))
    got = 0
    last_error = None
    for ty in range(ty0, ty1 + 1):
        if not 0 <= ty < n:
            continue
        for tx in range(tx0, tx1 + 1):
            try:
                tile = _tile_or_parent(tx % n, ty, zoom, fetch_tile)
            except Exception as e:  # leave this cell dark, keep the rest
                last_error = e
                continue
            canvas.paste(tile.convert("RGB"), ((tx - tx0) * TILE, (ty - ty0) * TILE))
            got += 1
    if got == 0:
        raise last_error or RuntimeError("no satellite tiles available")
    ox, oy = left - tx0 * TILE, top - ty0 * TILE
    return canvas.crop((round(ox), round(oy), round(ox) + w, round(oy) + h))


def google_tile_fetcher(session=None):
    import requests
    http = session or requests

    def fetch(x: int, y: int, z: int) -> Image.Image:
        r = http.get(f"https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}", timeout=10,
                     headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        return Image.open(io.BytesIO(r.content)).convert("RGB")

    return fetch


def world_map(fetch_tile: Callable[[int, int, int], Image.Image], cache_path: Optional[str] = None) -> Optional[Image.Image]:
    """512x512 Web-Mercator world map from zoom-1 tiles, cached on disk."""
    if cache_path and os.path.exists(cache_path):
        try:
            return Image.open(cache_path).convert("RGB")
        except Exception:
            pass
    try:
        img = Image.new("RGB", (512, 512))
        for ty in range(2):
            for tx in range(2):
                img.paste(fetch_tile(tx, ty, 1).convert("RGB"), (tx * TILE, ty * TILE))
        if cache_path:
            img.save(cache_path)
        return img
    except Exception:
        return None


# ------------------------------------------------------------------ card
def _k(w, h):
    return min(w, h) / 232.0


def _px(v, k, lo=1):
    return max(lo, round(v * k))


def _protect(img: Image.Image) -> Image.Image:
    return img.convert("RGB").point(lambda v: 2 if v == 1 else v).convert("RGBA")


def _fit_text(draw, text, fnt, max_w):
    if draw.textlength(text, font=fnt) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=fnt) > max_w:
        text = text[:-1]
    return text + "…"


def _scrim(img: Image.Image, start: float, strength: int) -> Image.Image:
    w, h = img.size
    col = Image.new("L", (1, h))
    for y in range(h):
        t = max(0.0, min(1.0, (y / h - start) / (1 - start)))
        col.putpixel((0, y), int(t ** 1.5 * strength))
    out = img.copy()
    out.paste(Image.new("RGBA", (w, h), (6, 10, 18, 255)), (0, 0), col.resize((w, h)))
    return out


def _glass(base: Image.Image, box, radius: int, tint=(10, 14, 22), alpha=0.55):
    from PIL import ImageFilter
    region = base.crop(box).filter(ImageFilter.GaussianBlur(6))
    region = Image.blend(region, Image.new("RGBA", region.size, tint + (255,)), alpha)
    mask = Image.new("L", region.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, region.width - 1, region.height - 1), radius=radius, fill=255)
    base.paste(region, box[:2], mask)


def _mini_map(base: Image.Image, world: Optional[Image.Image], box, home, dest, k):
    """Small world map plate with a dashed route from home to the destination."""
    x0, y0, x1, y1 = box
    mw, mh = x1 - x0, y1 - y0
    radius = _px(8, k, 5)
    # crop ±72° latitude (drop polar distortion), keep full longitude
    top = world_px(72, 0, 1)[1]
    bottom = world_px(-60, 0, 1)[1]
    if world is not None:
        m = world.crop((0, round(top), 512, round(bottom))).resize((mw, mh), Image.Resampling.LANCZOS).convert("RGBA")
        m = Image.blend(m, Image.new("RGBA", m.size, (8, 12, 20, 255)), 0.35)
    else:
        m = Image.new("RGBA", (mw, mh), (18, 24, 36, 255))
    mask = Image.new("L", (mw, mh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mw - 1, mh - 1), radius=radius, fill=255)
    base.paste(m, (x0, y0), mask)
    d = ImageDraw.Draw(base)
    d.rounded_rectangle(box, radius=radius, outline=(255, 255, 255, 255), width=1)

    def to_map(lat, lon):
        px, py = world_px(lat, lon, 1)
        return x0 + px / 512 * mw, y0 + (py - top) / (bottom - top) * mh

    hx, hy = to_map(*home)
    dx, dy = to_map(*dest)
    # shortest way round: if the straight line is longer than half the map, wrap it
    if abs(dx - hx) > mw / 2:
        dx_wrapped = dx - mw if dx > hx else dx + mw
    else:
        dx_wrapped = dx
    steps = 24
    for i in range(0, steps, 2):
        t0, t1 = i / steps, (i + 1) / steps
        ax, ay = hx + (dx_wrapped - hx) * t0, hy + (dy - hy) * t0
        bx, by = hx + (dx_wrapped - hx) * t1, hy + (dy - hy) * t1
        if x0 <= ax <= x1 and x0 <= bx <= x1:
            d.line((ax, ay, bx, by), fill=(255, 255, 255, 255), width=1)
    r_home, r_dest = _px(2, k, 2), _px(3, k, 2)
    d.ellipse((hx - r_home, hy - r_home, hx + r_home, hy + r_home), fill=(255, 255, 255, 255))
    d.ellipse((dx - r_dest - 1, dy - r_dest - 1, dx + r_dest + 1, dy + r_dest + 1), fill=(255, 255, 255, 255))
    d.ellipse((dx - r_dest, dy - r_dest, dx + r_dest, dy + r_dest), fill=(255, 72, 72, 255))


def render_card(item: EarthItem, w: int, h: int, home: Tuple[float, float], home_code: str = "SEL",
                world: Optional[Image.Image] = None, now: Optional[datetime] = None,
                flight_hover: bool = False) -> Image.Image:
    k = _k(w, h)
    pad = _px(14, k, 10)
    stub_h = _px(44, k, 34)
    photo_h = h - stub_h

    base = Image.new("RGBA", (w, h), (214, 210, 200, 255))
    if item.image is not None:
        sat = item.image.convert("RGBA")
        if sat.size != (w, photo_h):
            from PIL import ImageOps
            sat = ImageOps.fit(sat, (w, photo_h), Image.Resampling.LANCZOS)
    else:
        sat = Image.new("RGBA", (w, photo_h), (18, 24, 36, 255))
    sat = _scrim(sat, 0.38, 220)
    base.paste(sat, (0, 0))
    d = ImageDraw.Draw(base)

    # --- mini map with route (top-left)
    mm_w, mm_h = _px(78, k, 56), _px(42, k, 30)
    _mini_map(base, world, (pad, pad, pad + mm_w, pad + mm_h), home, (item.lat, item.lon), k)

    # --- local time pill (top-right)
    lt = local_time(item.lat, item.lon, item.country_code, now)
    day = is_daytime(item.lon, now)
    icon = "☀" if day else "☾"
    f_time = font("bahnschrift.ttf", _px(13, k, 10))
    f_icon = font("seguisym.ttf", _px(12, k, 9))
    f_lbl = font("malgun.ttf", _px(9, k, 8))
    label, clock = "현지 ", lt.strftime("%H:%M")
    temp_str = f" · {round(item.temp_c)}°C" if item.temp_c is not None else ""
    pill_h = _px(24, k, 18)
    inner = (
        d.textlength(icon, font=f_icon) + _px(5, k, 3)
        + d.textlength(label, font=f_lbl) + d.textlength(clock, font=f_time)
        + (d.textlength(temp_str, font=f_lbl) if temp_str else 0)
    )
    px1 = w - pad
    px0 = int(px1 - inner - _px(20, k, 14))
    _glass(base, (px0, pad, px1, pad + pill_h), pill_h // 2)
    d = ImageDraw.Draw(base)
    cy = pad + pill_h / 2
    x = px0 + _px(10, k, 7)
    d.text((x, cy), icon, font=f_icon, fill=(255, 205, 80) if day else (200, 214, 255), anchor="lm")
    x += d.textlength(icon, font=f_icon) + _px(5, k, 3)
    d.text((x, cy + 1), label, font=f_lbl, fill=(210, 218, 230), anchor="lm")
    x += d.textlength(label, font=f_lbl)
    d.text((x, cy), clock, font=f_time, fill=(255, 255, 255), anchor="lm")
    if temp_str:
        x += d.textlength(clock, font=f_time)
        d.text((x, cy + 1), temp_str, font=f_lbl, fill=(186, 230, 253), anchor="lm")

    # --- UNESCO chip under the mini map
    if item.unesco:
        f_chip = font("bahnschrift.ttf", _px(8, k, 7))
        cw = d.textlength("UNESCO", font=f_chip) + _px(12, k, 8)
        ch = _px(15, k, 12)
        cy0 = pad + mm_h + _px(6, k, 4)
        d.rounded_rectangle((pad, cy0, pad + cw, cy0 + ch), radius=ch // 2, fill=(255, 196, 64, 255))
        d.text((pad + cw / 2, cy0 + ch / 2), "UNESCO", font=f_chip, fill=(40, 28, 0), anchor="mm")

    # --- place name & coords at bottom of satellite area
    max_w = w - 2 * pad
    f_name = font("malgunbd.ttf", _px(16, k, 12))
    f_sub = font("malgun.ttf", _px(10, k, 8))
    f_coord = font("consola.ttf", _px(10, k, 8))
    f_route = font("malgunbd.ttf", _px(10, k, 8))
    f_plane = font("seguisym.ttf", _px(11, k, 9))
    f_badge = font("malgunbd.ttf", _px(9, k, 8))

    y_sub = photo_h - _px(8, k, 6)
    y_name = y_sub - _px(16, k, 12)
    d.text((pad, y_name), _fit_text(d, item.name, f_name, max_w), font=f_name, fill=(255, 255, 255), anchor="ls")

    x = pad
    if item.country:
        country = item.country + "  ·  "
        d.text((x, y_sub), country, font=f_sub, fill=(214, 222, 234), anchor="ls")
        x += d.textlength(country, font=f_sub)
    d.text((x, y_sub), format_coords(item.lat, item.lon), font=f_coord, fill=(170, 184, 204), anchor="ls")

    # --- boarding-pass perforation & stub
    notch_r = _px(5, k, 4)
    dash = _px(5, k, 3)
    for dx in range(notch_r + 4, w - notch_r - 4, dash * 2):
        d.line((dx, photo_h, min(dx + dash, w - notch_r - 4), photo_h), fill=(166, 162, 152, 255), width=1)

    # Boarding-pass layout:  SEL ·····✈····· GR  ┊ [✈ tear-off tab = flight button]
    stub_cy = photo_h + stub_h // 2
    ink, muted, sky = (28, 35, 48), (110, 106, 98), (3, 105, 161)
    f_code = font("bahnschrift.ttf", _px(20, k, 15))
    f_tiny = font("malgun.ttf", _px(8, k, 7))
    f_meta = font("malgunbd.ttf", _px(8, k, 7))
    f_tab = font("seguisym.ttf", _px(12, k, 10))
    code_cy = stub_cy - _px(2, k, 1)
    sub_cy = stub_cy + _px(13, k, 10)

    # tear-off tab on the right end: the flight (Skyscanner) button
    tab_w = _px(44, k, 36)
    tx0 = w - tab_w
    d.rectangle((tx0, photo_h + 1, w, h), fill=(44, 60, 94, 255) if flight_hover else (28, 41, 68, 255))
    for ty in range(photo_h + 3, h - 3, 6):
        d.line((tx0, ty, tx0, ty + 3), fill=(166, 162, 152, 255), width=1)
    d.text((tx0 + tab_w / 2 - _px(2, k, 1), stub_cy), "✈", font=f_tab, fill=(125, 211, 252), anchor="mm")

    km = haversine_km(home, (item.lat, item.lon))
    left_x, right_x = pad, tx0 - _px(12, k, 8)
    d.text((left_x, code_cy), home_code, font=f_code, fill=ink, anchor="lm")
    d.text((left_x, sub_cy), "출발", font=f_tiny, fill=muted, anchor="lm")
    lx0 = left_x + d.textlength(home_code, font=f_code) + _px(10, k, 6)
    if km < 10:
        d.text((lx0, code_cy), "현재 위치", font=f_route, fill=sky, anchor="lm")
    else:
        dest = (item.country_code or "—").upper()
        d.text((right_x, code_cy), dest, font=f_code, fill=ink, anchor="rm")
        country = _fit_text(d, item.country, f_tiny, _px(48, k, 36)) if item.country else ""
        if country:
            d.text((right_x, sub_cy), country, font=f_tiny, fill=muted, anchor="rm")
        lx0 = max(lx0, left_x + d.textlength("출발", font=f_tiny) + _px(10, k, 6))
        right_w = max(d.textlength(dest, font=f_code), d.textlength(country, font=f_tiny) if country else 0)
        lx1 = right_x - right_w - _px(10, k, 6)
        for dx in range(int(lx0), int(lx1), 4):  # dotted route line
            d.line((dx, code_cy, min(dx + 2, lx1), code_cy), fill=(150, 146, 136, 255), width=1)
        mid = (lx0 + lx1) / 2
        pw = d.textlength("✈", font=f_plane) + 8
        d.rectangle((mid - pw / 2, code_cy - 8, mid + pw / 2, code_cy + 6), fill=(214, 210, 200, 255))
        d.text((mid, code_cy), "✈", font=f_plane, fill=sky, anchor="mm")
        d.text((mid, sub_cy), _fit_text(d, format_flight(km), f_meta, max(20, lx1 - lx0)),
               font=f_meta, fill=sky, anchor="mm")

    # --- rounded corners + side notches (key-protect artwork first)
    base = _protect(base)
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, w - 1, h - 1), radius=_px(20, k, 12), fill=255)
    md.ellipse((-notch_r, photo_h - notch_r, notch_r, photo_h + notch_r), fill=0)
    md.ellipse((w - 1 - notch_r, photo_h - notch_r, w - 1 + notch_r, photo_h + notch_r), fill=0)
    out = Image.new("RGBA", (w, h), TRANSPARENT_KEY)
    out.paste(base, (0, 0), mask)
    return out
