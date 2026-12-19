"""
Google Earth Satellite View Floating Widget
- Displays curated Google Earth View satellite imagery with location & country.
- Click 🌐 to open the exact coordinates in Google Earth Web (earth.google.com).
- Supports WorkerW/HWND_BOTTOM desktop pinning (🖥), drag lock, and single-instance PID guard.
"""

import io
import os
import sys
import json
import math
import random
import re
import threading
import time
import webbrowser
from collections import deque
import tkinter as tk
import requests
from PIL import Image, ImageTk, ImageDraw
import desktop_pin
import logger
import app_paths
import layout
import single_instance
from resize_grip import ResizeGripMixin
import earth_render
import earth_stubs
from earth_render import EarthItem

WIDGET_WIDTH = 320          # default size; resizable with the ↘ grip or the right-click menu
WIDGET_HEIGHT = 284
MIN_W, MAX_W = 240, 800
MIN_H, MAX_H = 200, 710
SIZE_PRESETS = [(240, 213, "소형"), (320, 284, "기본"), (420, 373, "중형"), (520, 462, "대형")]
SETTINGS_FILE = app_paths.data_file("earth_settings.json")
PID_FILE = app_paths.data_file("earth_widget.pid", migrate=False)

COLOR_TRANSPARENT_KEY = "#010101"
COLOR_BG_SURFACE = "#131722"
COLOR_BG_CARD = "#1c2233"
COLOR_OUTLINE = "#38bdf8"
COLOR_PRIMARY = "#38bdf8"
COLOR_TEXT_MAIN = "#f0f9ff"
COLOR_TEXT_MUTED = "#94a3b8"

USE_WIKIPEDIA_GEOSEARCH = True
USE_EARTHVIEW_CURATED = False

CURATED_PROBABILITY = 0.20  # 20% Curated (UNESCO + Iconic), 80% Random Wikipedia GeoSearch

# Unified curated list: Iconic Earth locations + UNESCO World Heritage sites
CURATED_EARTH_LOCATIONS = [
    ("서울, 대한민국", 37.5665, 126.9780, 12),
    ("그랜드 캐니언, 미국", 36.1069, -112.1129, 12),
    ("베네치아, 이탈리아", 45.4408, 12.3155, 13),
    ("보라보라, 프랑스령 폴리네시아", -16.5004, -151.7415, 12),
    ("후지산, 일본", 35.3606, 138.7274, 12),
    ("사하라의 눈, 모리타니", 21.1240, -11.4020, 11),
    ("그레이트 배리어 리프, 오스트레일리아", -18.2871, 147.6992, 11),
    ("팜 주메이라, 아랍에미리트", 25.1124, 55.1390, 13),
    ("산토리니, 그리스", 36.3932, 25.4615, 13),
    ("말레 환초, 몰디브", 4.1755, 73.5093, 12),
    # UNESCO World Heritage Sites
    ("마추픽추, 페루 (UNESCO)", -13.1631, -72.5450, 13),
    ("앙코르 와트, 캄보디아 (UNESCO)", 13.4125, 103.8670, 13),
    ("기자 피라미드, 이집트 (UNESCO)", 29.9792, 31.1342, 13),
    ("페트라, 요르단 (UNESCO)", 30.3285, 35.4444, 13),
    ("하롱베이, 베트남 (UNESCO)", 20.9101, 107.1839, 12),
    ("옐로스톤, 미국 (UNESCO)", 44.4280, -110.5885, 11),
]

CURATED_COUNTRY_CODES = {
    "대한민국": "KR",
    "미국": "US",
    "이탈리아": "IT",
    "프랑스령 폴리네시아": "PF",
    "일본": "JP",
    "모리타니": "MR",
    "오스트레일리아": "AU",
    "아랍에미리트": "AE",
    "그리스": "GR",
    "몰디브": "MV",
    "페루": "PE",
    "캄보디아": "KH",
    "이집트": "EG",
    "요르단": "JO",
    "베트남": "VN",
}

DEFAULT_HOME = {"code": "SEL", "lat": 37.5665, "lon": 126.9780}
WORLD_MAP_CACHE = app_paths.data_file("earth_world.png", migrate=False)
CLOCK_REFRESH_MS = 60_000


RANDOM_PICK_ATTEMPTS = 3


def clean_wiki_title(title: str) -> str:
    """'애버라본 (영국 의회 선거구)' -> '애버라본' (drop Wikipedia disambiguation)."""
    base = re.sub(r"\s*\([^)]*\)\s*$", "", title or "").strip()
    return base or title


def split_curated_name(label: str):
    """'마추픽추, 페루 (UNESCO)' -> ('마추픽추', '페루', True)."""
    unesco = label.endswith("(UNESCO)")
    label = label.replace("(UNESCO)", "").strip()
    name, _, country = label.partition(",")
    return name.strip(), country.strip(), unesco


def pick_random_land_coords():
    """Picks random coordinates within major continental bounding boxes (avoids empty ocean)."""
    regions = [
        (35.0, 55.0, -10.0, 40.0),     # Europe
        (20.0, 50.0, 70.0, 140.0),     # Asia
        (25.0, 50.0, -125.0, -70.0),   # North America
        (-35.0, 5.0, -75.0, -35.0),    # South America
        (-30.0, 30.0, -15.0, 45.0),    # Africa
        (-38.0, -15.0, 115.0, 152.0),  # Australia
    ]
    lat_min, lat_max, lon_min, lon_max = random.choice(regions)
    lat = round(random.uniform(lat_min, lat_max), 4)
    lon = round(random.uniform(lon_min, lon_max), 4)
    zoom = random.randint(10, 13)
    return lat, lon, zoom


def find_wikipedia_landmark(lat: float, lon: float, langs=("ko", "en")):
    """Finds a notable Wikipedia landmark within 10km of (lat, lon).
    Korean Wikipedia first (Korean names), English as the fallback."""
    for lang in langs:
        try:
            url = (
                f"https://{lang}.wikipedia.org/w/api.php?action=query&list=geosearch"
                f"&gscoord={lat}|{lon}&gsradius=10000&gslimit=5&format=json"
            )
            r = requests.get(url, timeout=4, headers={"User-Agent": "GeminiEarthWidget/1.0"})
            if r.status_code == 200:
                items = r.json().get("query", {}).get("geosearch", [])
                if items:
                    pick = random.choice(items)
                    return pick.get("title"), pick.get("lat", lat), pick.get("lon", lon)
        except Exception:
            pass
    return None, lat, lon


def pick_earthview_curated():
    """Returns a curated Earth View / UNESCO location from the unified list."""
    return random.choice(CURATED_EARTH_LOCATIONS)


_nominatim_lock = threading.Lock()
_nominatim_last = [0.0]


def reverse_geocode_info(lat: float, lon: float) -> dict:
    """Nominatim reverse lookup in Korean: {'place', 'country', 'country_code'}.
    Calls are serialised and spaced >= 1.1s apart (Nominatim usage policy)."""
    info = {"place": "", "country": "", "country_code": ""}
    try:
        with _nominatim_lock:
            wait = 1.1 - (time.monotonic() - _nominatim_last[0])
            if wait > 0:
                time.sleep(wait)
            url = (f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}"
                   f"&zoom=10&accept-language=ko,en")
            r = requests.get(url, timeout=4, headers={"User-Agent": "GeminiEarthWidget/1.0"})
            _nominatim_last[0] = time.monotonic()
        if r.status_code == 200:
            addr = r.json().get("address", {})
            info["place"] = addr.get("city") or addr.get("town") or addr.get("state") or addr.get("region") or ""
            info["country"] = addr.get("country", "")
            info["country_code"] = addr.get("country_code", "").upper()
    except Exception:
        pass
    return info


def reverse_geocode(lat: float, lon: float) -> str:
    """Dynamically resolves (lat, lon) to 'City, Country' via Nominatim."""
    info = reverse_geocode_info(lat, lon)
    if info["place"] and info["country"]:
        return f"{info['place']}, {info['country']}"
    return info["country"] or f"Earth ({lat:.2f}, {lon:.2f})"


def _latlon_to_tile(lat: float, lon: float, zoom: int):
    lat_rad = math.radians(lat)
    n = 2.0 ** zoom
    xtile = int((lon + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return xtile, ytile


def fetch_satellite_tile(lat: float, lon: float, zoom: int = 12) -> Image.Image:
    """Fetches a Google satellite tile for the given coordinates."""
    x, y = _latlon_to_tile(lat, lon, zoom)
    url = f"https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={zoom}"
    resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    return Image.open(io.BytesIO(resp.content)).convert("RGBA")


class EarthWidget(ResizeGripMixin):
    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = self.load_settings()
        self.always_on_top = self.settings.get("always_on_top", True)
        self.desktop_pinned = self.settings.get("desktop_pinned", True)
        if self.desktop_pinned and self.always_on_top:
            self.always_on_top = False
        self.interval_sec = self.settings.get("interval_sec", 30)
        def_w, def_h = layout.default_size("earth", (WIDGET_WIDTH, WIDGET_HEIGHT))
        self.widget_width, self.widget_height = self._clamp_size(
            self.settings.get("width", def_w), self.settings.get("height", def_h))
        self._render_pending = False
        self.current_index = 0
        self.current_coords = (37.5665, 126.9780)
        self.current_photo_ref = None
        self.current_item = None
        self._flight_hovered = False
        self.stub_style = self.settings.get("stub_style", earth_stubs.DEFAULT_STYLE)
        if self.stub_style not in earth_stubs.STYLE_KEYS:
            self.stub_style = earth_stubs.DEFAULT_STYLE
        self.slide_timer = None
        self.clock_timer = None
        self.offset_x = 0
        self.offset_y = 0

        home = {**DEFAULT_HOME, **(self.settings.get("home") or {})}
        self.home = (float(home["lat"]), float(home["lon"]))
        self.home_code = str(home["code"])
        self.fetch_tile = earth_render.google_tile_fetcher()
        self.world_img = None
        threading.Thread(target=self._load_world_map, daemon=True).start()

        self.prefetch_queue = deque()
        self.queue_lock = threading.Lock()
        self.refill_running = False

        self._setup_window()
        self._build_ui()
        self._bind_events()
        self._trigger_refill()
        self.next_location()

    def load_settings(self) -> dict:
        defaults = {
            "x": None,
            "y": None,
            "always_on_top": True,
            "desktop_pinned": True,
            "interval_sec": 30,
            "home": dict(DEFAULT_HOME),
            "stub_style": earth_stubs.DEFAULT_STYLE,
        }
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    defaults.update(json.load(f))
            except Exception:
                pass
        return defaults

    def save_settings(self):
        try:
            self.settings["always_on_top"] = self.always_on_top
            self.settings["desktop_pinned"] = self.desktop_pinned
            self.settings["interval_sec"] = self.interval_sec
            self.settings["stub_style"] = self.stub_style
            self.settings["width"] = self.widget_width
            self.settings["height"] = self.widget_height
            if self.root.state() == "normal":
                self.settings["x"] = self.root.winfo_x()
                self.settings["y"] = self.root.winfo_y()
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
            layout.sync(self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        except Exception:
            pass

    def _setup_window(self):
        self.root.title("Google Earth Widget")
        self.root.geometry(f"{self.widget_width}x{self.widget_height}")
        self.root.resizable(False, False)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", self.always_on_top)
        self.root.configure(bg=COLOR_TRANSPARENT_KEY)
        try:
            self.root.attributes("-transparentcolor", COLOR_TRANSPARENT_KEY)
        except Exception:
            self.root.configure(bg=COLOR_BG_SURFACE)

        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        sx, sy = self.settings.get("x"), self.settings.get("y")
        if sx is not None and sy is not None:
            px = max(0, min(sx, screen_w - self.widget_width))
            py = max(0, min(sy, screen_h - self.widget_height))
        else:
            px, py = layout.default_position(
                "earth", screen_w, screen_h,
                (max(40, screen_w - self.widget_width - 390), max(40, screen_h - self.widget_height - 360)))
        self.root.geometry(f"+{px}+{py}")

    def _build_ui(self):
        """Full-bleed card: the whole widget is one rendered image (satellite photo,
        place, route, local time, mini map). Controls appear only on hover."""
        self.img_label = tk.Label(
            self.root, text="🛰  위성 사진 불러오는 중...", bg=COLOR_BG_SURFACE, fg=COLOR_TEXT_MUTED,
            font=("Malgun Gothic", 9), bd=0, highlightthickness=0
        )
        self.img_label.place(x=0, y=0, relwidth=1.0, relheight=1.0)

        pill_bg, pill_hover = "#121722", "#232b3b"
        self.header = tk.Frame(self.root, bg=pill_bg, highlightbackground="#2d3545", highlightthickness=1)
        btn_cfg = {
            "bg": pill_bg, "fg": "#d8dee9", "activebackground": pill_hover, "activeforeground": "#ffffff",
            "relief": "flat", "bd": 0, "width": 2, "cursor": "hand2", "font": ("Segoe UI", 9),
        }
        tk.Button(self.header, text="✕", command=self.quit_app, **btn_cfg).pack(side="right", padx=(0, 3), pady=2)
        tk.Button(self.header, text="—", command=self.minimize, **btn_cfg).pack(side="right", pady=2)
        self.btn_pin = tk.Button(self.header, text="📌", command=self.toggle_pin, **btn_cfg)
        self.btn_pin.config(fg=COLOR_PRIMARY if self.always_on_top else COLOR_TEXT_MUTED)
        self.btn_pin.pack(side="right", pady=2)
        tk.Button(self.header, text="🌐", command=self.open_in_earth, **btn_cfg).pack(side="right", pady=2)
        tk.Button(self.header, text="✈️", command=self.open_flights, **btn_cfg).pack(side="right", pady=2)
        tk.Button(self.header, text="🔄", command=self.next_location, **btn_cfg).pack(side="right", pady=2)
        self.btn_design = tk.Button(self.header, text="🎨", command=self.show_design_menu, **btn_cfg)
        self.btn_design.pack(side="right", pady=2)
        self.btn_desktop_pin = tk.Button(self.header, text="🖥", command=self.toggle_desktop_pin, **btn_cfg)
        self.btn_desktop_pin.config(fg=COLOR_PRIMARY if self.desktop_pinned else COLOR_TEXT_MUTED)
        self.btn_desktop_pin.pack(side="right", padx=(3, 0), pady=2)

        self._build_resize_grip(self.root, pill_bg)

        menu_cfg = {"tearoff": 0, "bg": pill_bg, "fg": "#d8dee9",
                    "activebackground": pill_hover, "activeforeground": "#ffffff"}
        self.menu = tk.Menu(self.root, **menu_cfg)
        size_menu = tk.Menu(self.menu, **menu_cfg)
        for w, h, label in SIZE_PRESETS:
            size_menu.add_command(label=f"{label} ({w}×{h})", command=lambda ww=w, hh=h: self.set_size(ww, hh))
        self.menu.add_cascade(label="📐 크기 조절", menu=size_menu)
        self.menu.add_separator()
        self.menu.add_command(label="✕ 종료", command=self.quit_app)

        if self.desktop_pinned:
            self.root.after(100, lambda: desktop_pin.set_desktop_pin(self.root, True))

    def _bind_events(self):
        self.img_label.bind("<Button-1>", self._start_drag)
        self.img_label.bind("<B1-Motion>", self._do_drag)
        self.img_label.bind("<ButtonRelease-1>", self._on_release)
        self.img_label.bind("<Button-3>", self._show_menu)
        self.img_label.bind("<Motion>", self._on_pointer_motion)
        self.img_label.bind("<Leave>", lambda e: self._set_flight_hover(False))
        self.img_label.bind("<Double-Button-1>", lambda e: self.open_in_earth())
        self.root.bind("<Enter>", self._on_hover_enter)
        self.root.bind("<Leave>", self._on_hover_leave)

    def _on_hover_enter(self, event=None):
        self.header.place(relx=1.0, x=-10, y=10, anchor="ne")
        self.header.lift()
        self._place_resize_grip()
        self.resize_grip.lift()

    def _on_hover_leave(self, event=None):
        if self._resizing:
            return
        px, py = self.root.winfo_pointerxy()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        if rx <= px <= rx + self.widget_width and ry <= py <= ry + self.widget_height:
            return
        self.header.place_forget()
        self.resize_grip.place_forget()

    def _place_resize_grip(self):
        """Bottom-right corner of the satellite photo, clear of the flight button below it."""
        stub = earth_render.stub_height(self.widget_width, self.widget_height)
        self.resize_grip.place(relx=1.0, rely=1.0, x=-8, y=-stub - 8, anchor="se")

    def _show_menu(self, event):
        self.menu.entryconfig(0, state="disabled" if self.desktop_pinned else "normal")  # 📐 size
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    @staticmethod
    def _clamp_size(w, h) -> tuple:
        return max(MIN_W, min(MAX_W, int(w))), max(MIN_H, min(MAX_H, int(h)))

    def set_size(self, w: int, h: int, final: bool = True):
        self.widget_width, self.widget_height = self._clamp_size(w, h)
        self.root.geometry(f"{self.widget_width}x{self.widget_height}")
        if self.resize_grip.winfo_manager():  # shown: keep it on the photo corner while resizing
            self._place_resize_grip()
        if not self._render_pending:  # coalesce rapid drag events into one render per idle cycle
            self._render_pending = True
            self.root.after_idle(self._flush_render)
        if final:
            self._load_larger_image()
            self.save_settings()

    def _flush_render(self):
        self._render_pending = False
        self._render_current()

    def _load_larger_image(self):
        """Fetches the current place again when its photo is smaller than the widget,
        instead of leaving it stretched and blurry."""
        item, w, h = self.current_item, self.widget_width, self.widget_height
        if item is None or item.image is None or (item.image.width >= w and item.image.height >= h):
            return

        def load():
            try:
                image = earth_render.fetch_mosaic(item.lat, item.lon, item.zoom, w, h, self.fetch_tile)
                self.root.after(0, lambda: self._replace_image(item, image))
            except Exception as e:
                logger.warn(f"Earth tile fetch failed: {e}")

        threading.Thread(target=load, daemon=True).start()

    def _replace_image(self, item: EarthItem, image: Image.Image):
        item.image = image
        if self.current_item is item:
            self._render_current()

    def minimize(self):
        try:
            self.root.iconify()
        except tk.TclError:
            pass  # override-redirect windows can't be iconified (same as before: no-op)

    def _load_world_map(self):
        img = earth_render.world_map(self.fetch_tile, WORLD_MAP_CACHE)
        if img is not None:
            self.world_img = img
            try:
                self.root.after(0, self._render_current)
            except Exception:
                pass

    def _start_drag(self, event):
        self._press_x = event.x
        self._press_y = event.y
        self._drag_moved = False
        if self.desktop_pinned:
            return
        self.offset_x = event.x_root - self.root.winfo_x()
        self.offset_y = event.y_root - self.root.winfo_y()

    def _do_drag(self, event):
        if abs(event.x - getattr(self, "_press_x", event.x)) > 4 or abs(event.y - getattr(self, "_press_y", event.y)) > 4:
            self._drag_moved = True
        if self.desktop_pinned:
            return
        self.root.geometry(f"+{event.x_root - self.offset_x}+{event.y_root - self.offset_y}")

    def _in_flight_stub(self, y: int) -> bool:
        return y >= self.widget_height - earth_render.stub_height(self.widget_width, self.widget_height)

    def _set_flight_hover(self, hovered: bool):
        if hovered == self._flight_hovered:
            return
        self._flight_hovered = hovered
        self.img_label.config(cursor="hand2" if hovered else "")
        self._render_current()

    def _on_pointer_motion(self, event):
        self._set_flight_hover(self._in_flight_stub(event.y))

    def _on_release(self, event):
        if not self.desktop_pinned:
            self.save_settings()
        if not getattr(self, "_drag_moved", False) and self._in_flight_stub(event.y):
            self.open_flights()

    def show_design_menu(self):
        """🎨 — pick the boarding-pass stub design (same pattern as the photo widget's frame menu)."""
        menu = tk.Menu(self.root, tearoff=0, bg="#121722", fg="#d8dee9",
                       activebackground="#232b3b", activeforeground="#ffffff")
        for key, label in earth_stubs.STUB_STYLES:
            mark = "✓ " if self.stub_style == key else "   "
            menu.add_command(label=f"{mark}{label}", command=lambda s=key: self.set_stub_style(s))
            if key == earth_stubs.DEFAULT_STYLE:
                menu.add_separator()
        try:
            x = self.btn_design.winfo_rootx()
            y = self.btn_design.winfo_rooty() + self.btn_design.winfo_height()
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def set_stub_style(self, style: str):
        if style not in earth_stubs.STYLE_KEYS:
            return
        self.stub_style = style
        self.save_settings()
        self._render_current()

    def toggle_desktop_pin(self):
        self.desktop_pinned = not self.desktop_pinned
        if self.desktop_pinned and self.always_on_top:
            self.always_on_top = False
            self.root.attributes("-topmost", False)
            self.btn_pin.config(fg=COLOR_TEXT_MUTED)
        ok = desktop_pin.set_desktop_pin(self.root, self.desktop_pinned)
        if not ok and self.desktop_pinned:
            self.desktop_pinned = False
            return
        self.btn_desktop_pin.config(fg=COLOR_PRIMARY if self.desktop_pinned else COLOR_TEXT_MUTED)
        self.save_settings()

    def toggle_pin(self):
        self.always_on_top = not self.always_on_top
        self.root.attributes("-topmost", self.always_on_top)
        self.btn_pin.config(fg=COLOR_PRIMARY if self.always_on_top else COLOR_TEXT_MUTED)
        self.save_settings()

    def open_in_earth(self):
        lat, lon = self.current_coords
        earth_url = f"https://earth.google.com/web/@{lat},{lon},15000a,35y,0h,0t,0r"

        def _navigate():
            try:
                import websocket
                import cdp_client
                if cdp_client.is_cdp_available():
                    tabs = requests.get(f"http://127.0.0.1:{cdp_client.CDP_PORT}/json", timeout=1.0).json()
                    for tab in tabs:
                        if tab.get("type") == "page" and "earth.google.com" in tab.get("url", ""):
                            ws_url = tab.get("webSocketDebuggerUrl")
                            if ws_url:
                                ws = websocket.create_connection(ws_url, timeout=5)
                                ws.send(json.dumps({
                                    "id": 1,
                                    "method": "Page.navigate",
                                    "params": {"url": earth_url}
                                }))
                                ws.close()
                                return
                    # CDP running but no earth tab yet -> open 1st earth tab in CDP
                    requests.put(f"http://127.0.0.1:{cdp_client.CDP_PORT}/json/new?{earth_url}", timeout=2.0)
                    return
                else:
                    # Launch CDP browser with earth_url so subsequent clicks reuse this tab
                    if cdp_client.ensure_cdp_browser(earth_url):
                        return
            except Exception:
                pass
            webbrowser.open_new_tab(earth_url)

        threading.Thread(target=_navigate, daemon=True).start()

    def open_flights(self):
        """Opens Skyscanner cheapest-flights search from home to the current country."""
        origin = self.home_code.lower()
        cc = (self.current_item.country_code if self.current_item else "").strip().lower()
        if cc and cc != origin and cc != "kr":
            url = f"https://www.skyscanner.co.kr/transport/flights/{origin}/{cc}/"
        else:
            url = f"https://www.skyscanner.co.kr/transport/flights-from/{origin}/"
        webbrowser.open_new_tab(url)

    @staticmethod
    def _fetch_temperature(lat: float, lon: float):
        try:
            r = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={"latitude": lat, "longitude": lon, "current_weather": "true"},
                timeout=2.5,
            )
            if r.status_code == 200:
                return r.json().get("current_weather", {}).get("temperature")
        except Exception:
            pass
        return None

    def _curated_item(self) -> EarthItem:
        label, lat, lon, zoom = pick_earthview_curated()
        name, country, unesco = split_curated_name(label)
        cc = CURATED_COUNTRY_CODES.get(country, "")
        return EarthItem(name, lat, lon, zoom, country=country, country_code=cc, unesco=unesco)

    def _build_one_item(self) -> EarthItem:
        """Fetches 1 Earth item (80% local/random Wikipedia, 20% curated UNESCO/EarthView)."""
        item = None
        if random.random() >= CURATED_PROBABILITY:
            # Random continent boxes include sea; re-roll points with no country (open ocean).
            for _ in range(RANDOM_PICK_ATTEMPTS):
                lat, lon, zoom = pick_random_land_coords()
                wiki_name, w_lat, w_lon = find_wikipedia_landmark(lat, lon)
                if wiki_name:
                    lat, lon = w_lat, w_lon
                geo = reverse_geocode_info(lat, lon)
                if not geo["country"]:
                    continue
                name = clean_wiki_title(wiki_name) if wiki_name else (geo["place"] or geo["country"])
                item = EarthItem(name, lat, lon, zoom, country=geo["country"], country_code=geo["country_code"])
                break
        if item is None:
            item = self._curated_item()
        item.image = earth_render.fetch_mosaic(item.lat, item.lon, item.zoom, self.widget_width, self.widget_height,
                                               self.fetch_tile)
        item.temp_c = self._fetch_temperature(item.lat, item.lon)
        return item

    def _trigger_refill(self):
        """Asynchronously refills prefetch_queue up to 5 items whenever length <= 4."""
        with self.queue_lock:
            if self.refill_running or len(self.prefetch_queue) >= 5:
                return
            self.refill_running = True

        def worker():
            try:
                while True:
                    with self.queue_lock:
                        if len(self.prefetch_queue) >= 5:
                            break
                    try:
                        item = self._build_one_item()
                        with self.queue_lock:
                            self.prefetch_queue.append(item)
                    except Exception as e:
                        logger.warn(f"Prefetch item failed: {e}")
                        break
            finally:
                with self.queue_lock:
                    self.refill_running = False

        threading.Thread(target=worker, daemon=True).start()

    def next_location(self):
        item = None
        with self.queue_lock:
            if self.prefetch_queue:
                item = self.prefetch_queue.popleft()
            need_refill = len(self.prefetch_queue) <= 4

        if need_refill:
            self._trigger_refill()

        if item:
            self._show_item(item)
        else:
            # Instant fallback while queue warms up: show text now, imagery when it arrives
            item = self._curated_item()
            self._show_item(item)

            def load_now():
                try:
                    item.image = earth_render.fetch_mosaic(item.lat, item.lon, item.zoom,
                                                           self.widget_width, self.widget_height, self.fetch_tile)
                    self.root.after(0, lambda: self._render_current() if self.current_item is item else None)
                except Exception as e:
                    logger.warn(f"Earth tile fetch failed: {e}")

            threading.Thread(target=load_now, daemon=True).start()

        if self.slide_timer:
            self.root.after_cancel(self.slide_timer)
        self.slide_timer = self.root.after(self.interval_sec * 1000, self.next_location)

    def _show_item(self, item: EarthItem):
        self.current_item = item
        self.current_coords = (item.lat, item.lon)
        self._render_current()
        self._load_larger_image()  # prefetched before the widget was enlarged

    def _render_current(self):
        """Re-renders the card (also every minute so the local clock stays current)."""
        if self.clock_timer:
            try:
                self.root.after_cancel(self.clock_timer)
            except Exception:
                pass
        if self.current_item is not None:
            try:
                card = earth_render.render_card(self.current_item, self.widget_width, self.widget_height,
                                                self.home, self.home_code, world=self.world_img,
                                                flight_hover=self._flight_hovered,
                                                stub_style=self.stub_style)
                self._set_image(card)
            except Exception as e:
                logger.warn(f"Earth card render failed: {e}")
        self.clock_timer = self.root.after(CLOCK_REFRESH_MS, self._render_current)

    def _set_image(self, img: Image.Image):
        self.current_photo_ref = ImageTk.PhotoImage(img)
        self.img_label.config(image=self.current_photo_ref, text="", bg=COLOR_TRANSPARENT_KEY)

    def quit_app(self):
        for timer in (self.slide_timer, self.clock_timer):
            if timer:
                try:
                    self.root.after_cancel(timer)
                except Exception:
                    pass
        self.save_settings()
        self.root.destroy()
        sys.exit(0)


def main():
    single_instance.ensure(PID_FILE)
    root = tk.Tk()
    EarthWidget(root)
    root.mainloop()


if __name__ == "__main__":
    main()
