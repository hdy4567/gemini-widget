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
import threading
import webbrowser
from collections import deque
import tkinter as tk
import requests
from PIL import Image, ImageTk, ImageDraw
import desktop_pin
import logger

WIDGET_WIDTH = 320
WIDGET_HEIGHT = 240
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "earth_settings.json")
PID_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "earth_widget.pid")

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
    ("Seoul, South Korea", 37.5665, 126.9780, 12),
    ("Grand Canyon, USA", 36.1069, -112.1129, 12),
    ("Venice, Italy", 45.4408, 12.3155, 13),
    ("Bora Bora, French Polynesia", -16.5004, -151.7415, 12),
    ("Mount Fuji, Japan", 35.3606, 138.7274, 12),
    ("Sahara Eye, Mauritania", 21.1240, -11.4020, 11),
    ("Great Barrier Reef, Australia", -18.2871, 147.6992, 11),
    ("Dubai Palm Jumeirah, UAE", 25.1124, 55.1390, 13),
    ("Santorini, Greece", 36.3932, 25.4615, 13),
    ("Malé Atoll, Maldives", 4.1755, 73.5093, 12),
    # UNESCO World Heritage Sites
    ("Machu Picchu, Peru (UNESCO)", -13.1631, -72.5450, 13),
    ("Angkor Wat, Cambodia (UNESCO)", 13.4125, 103.8670, 13),
    ("Giza Pyramids, Egypt (UNESCO)", 29.9792, 31.1342, 13),
    ("Petra, Jordan (UNESCO)", 30.3285, 35.4444, 13),
    ("Ha Long Bay, Vietnam (UNESCO)", 20.9101, 107.1839, 12),
    ("Yellowstone, USA (UNESCO)", 44.4280, -110.5885, 11),
]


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


def find_wikipedia_landmark(lat: float, lon: float):
    """Finds a notable Wikipedia landmark within 10km of (lat, lon)."""
    try:
        url = (
            f"https://en.wikipedia.org/w/api.php?action=query&list=geosearch"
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


def reverse_geocode(lat: float, lon: float) -> str:
    """Dynamically resolves (lat, lon) to 'City, Country' via Nominatim."""
    try:
        url = f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}&zoom=10&accept-language=en"
        r = requests.get(url, timeout=4, headers={"User-Agent": "GeminiEarthWidget/1.0"})
        if r.status_code == 200:
            addr = r.json().get("address", {})
            place = addr.get("city") or addr.get("town") or addr.get("state") or addr.get("region")
            country = addr.get("country")
            if place and country:
                return f"{place}, {country}"
            if country:
                return country
    except Exception:
        pass
    return f"Earth ({lat:.2f}, {lon:.2f})"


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


def ensure_single_instance():
    current_pid = os.getpid()
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, "r", encoding="utf-8") as f:
                old_pid = int(f.read().strip())
            if old_pid and old_pid != current_pid:
                os.system(f"taskkill /F /PID {old_pid} >nul 2>&1")
        except Exception:
            pass
    try:
        with open(PID_FILE, "w", encoding="utf-8") as f:
            f.write(str(current_pid))
    except Exception:
        pass


class EarthWidget:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = self.load_settings()
        self.always_on_top = self.settings.get("always_on_top", True)
        self.desktop_pinned = self.settings.get("desktop_pinned", True)
        if self.desktop_pinned and self.always_on_top:
            self.always_on_top = False
        self.interval_sec = self.settings.get("interval_sec", 30)
        self.current_index = 0
        self.current_coords = (37.5665, 126.9780)
        self.current_photo_ref = None
        self.slide_timer = None
        self.offset_x = 0
        self.offset_y = 0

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
            if self.root.state() == "normal":
                self.settings["x"] = self.root.winfo_x()
                self.settings["y"] = self.root.winfo_y()
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _setup_window(self):
        self.root.title("Google Earth Widget")
        self.root.geometry(f"{WIDGET_WIDTH}x{WIDGET_HEIGHT}")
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
            px = max(0, min(sx, screen_w - WIDGET_WIDTH))
            py = max(0, min(sy, screen_h - WIDGET_HEIGHT))
        else:
            px = max(40, screen_w - WIDGET_WIDTH - 390)
            py = max(40, screen_h - WIDGET_HEIGHT - 360)
        self.root.geometry(f"+{px}+{py}")

    def _draw_rounded_card(self, canvas, w, h, r=28):
        pts = [
            r, 2, w - r, 2, w - 2, 2, w - 2, r,
            w - 2, h - r, w - 2, h - 2, w - r, h - 2, r, h - 2,
            2, h - 2, 2, h - r, 2, r, 2, 2,
        ]
        canvas.create_polygon(pts, smooth=True, fill=COLOR_BG_SURFACE, outline=COLOR_OUTLINE, width=2)

    def _build_ui(self):
        self.canvas = tk.Canvas(
            self.root, width=WIDGET_WIDTH, height=WIDGET_HEIGHT,
            bg=COLOR_TRANSPARENT_KEY, highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)
        self._draw_rounded_card(self.canvas, WIDGET_WIDTH, WIDGET_HEIGHT, r=28)

        self.card = tk.Frame(self.canvas, bg=COLOR_BG_SURFACE)
        self.canvas.create_window(
            (WIDGET_WIDTH // 2, WIDGET_HEIGHT // 2),
            window=self.card, width=WIDGET_WIDTH - 22, height=WIDGET_HEIGHT - 22
        )

        # Header
        self.header = tk.Frame(self.card, bg=COLOR_BG_SURFACE)
        self.header.pack(fill="x", pady=(2, 2))

        self.title_lbl = tk.Label(
            self.header, text="🌍 Earth", bg=COLOR_BG_SURFACE, fg=COLOR_PRIMARY,
            font=("Segoe UI", 9, "bold")
        )
        self.title_lbl.pack(side="left", padx=4)

        btn_cfg = {
            "bg": COLOR_BG_SURFACE, "fg": COLOR_TEXT_MUTED,
            "activebackground": COLOR_BG_CARD, "activeforeground": COLOR_TEXT_MAIN,
            "relief": "flat", "bd": 0, "width": 2, "cursor": "hand2", "font": ("Segoe UI", 9)
        }
        tk.Button(self.header, text="✕", command=self.quit_app, **btn_cfg).pack(side="right")
        tk.Button(self.header, text="—", command=self.root.iconify, **btn_cfg).pack(side="right")
        self.btn_pin = tk.Button(self.header, text="📌", command=self.toggle_pin, **btn_cfg)
        self.btn_pin.config(fg=COLOR_PRIMARY if self.always_on_top else COLOR_TEXT_MUTED)
        self.btn_pin.pack(side="right")
        tk.Button(self.header, text="🔄", command=self.next_location, **btn_cfg).pack(side="right")
        self.btn_desktop_pin = tk.Button(self.header, text="🖥", command=self.toggle_desktop_pin, **btn_cfg)
        self.btn_desktop_pin.config(fg=COLOR_PRIMARY if self.desktop_pinned else COLOR_TEXT_MUTED)
        self.btn_desktop_pin.pack(side="right")

        if self.desktop_pinned:
            self.root.after(100, lambda: desktop_pin.set_desktop_pin(self.root, True))

        # Satellite Image
        self.img_label = tk.Label(
            self.card, text="위성 사진 불러오는 중...",
            bg=COLOR_BG_CARD, fg=COLOR_TEXT_MUTED, font=("Segoe UI", 9)
        )
        self.img_label.pack(fill="both", expand=True, padx=2, pady=2)

        # Bottom Location Bar
        self.bottom = tk.Frame(self.card, bg=COLOR_BG_SURFACE)
        self.bottom.pack(fill="x", pady=(2, 0))

        self.loc_lbl = tk.Label(
            self.bottom, text="", bg=COLOR_BG_SURFACE, fg=COLOR_TEXT_MAIN,
            font=("Segoe UI", 8, "bold")
        )
        self.loc_lbl.pack(side="left", padx=4)

        tk.Button(
            self.bottom, text="🌐 Earth 열기", command=self.open_in_earth,
            bg=COLOR_BG_CARD, fg=COLOR_PRIMARY, relief="flat", bd=0,
            font=("Segoe UI", 7, "bold"), padx=6, cursor="hand2"
        ).pack(side="right", padx=2)

    def _bind_events(self):
        for w in (self.header, self.title_lbl, self.canvas, self.card):
            w.bind("<Button-1>", self._start_drag)
            w.bind("<B1-Motion>", self._do_drag)
            w.bind("<ButtonRelease-1>", lambda e: self.save_settings() if not self.desktop_pinned else None)

    def _start_drag(self, event):
        if self.desktop_pinned:
            return
        self.offset_x = event.x_root - self.root.winfo_x()
        self.offset_y = event.y_root - self.root.winfo_y()

    def _do_drag(self, event):
        if self.desktop_pinned:
            return
        self.root.geometry(f"+{event.x_root - self.offset_x}+{event.y_root - self.offset_y}")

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

    def _build_one_item(self):
        """Fetches 1 Earth item (80% local/random Wikipedia, 20% curated UNESCO/EarthView)."""
        if random.random() < CURATED_PROBABILITY:
            name, lat, lon, zoom = pick_earthview_curated()
        else:
            lat, lon, zoom = pick_random_land_coords()
            wiki_name, w_lat, w_lon = find_wikipedia_landmark(lat, lon)
            if wiki_name:
                lat, lon = w_lat, w_lon
                name = wiki_name
            else:
                name = reverse_geocode(lat, lon)
        img = fetch_satellite_tile(lat, lon, zoom)
        img = img.resize((288, 152), Image.Resampling.LANCZOS)
        return (name, lat, lon, img)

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
            name, lat, lon, img = item
            self.current_coords = (lat, lon)
            self.loc_lbl.config(text=f"📍 {name}")
            self._set_image(img)
        else:
            # Instant fallback while queue warms up
            name, lat, lon, zoom = pick_earthview_curated()
            self.current_coords = (lat, lon)
            self.loc_lbl.config(text=f"📍 {name}")

            def load_now():
                try:
                    img = fetch_satellite_tile(lat, lon, zoom)
                    img = img.resize((288, 152), Image.Resampling.LANCZOS)
                    self.root.after(0, lambda: self._set_image(img))
                except Exception as e:
                    logger.warn(f"Earth tile fetch failed: {e}")

            threading.Thread(target=load_now, daemon=True).start()

        if self.slide_timer:
            self.root.after_cancel(self.slide_timer)
        self.slide_timer = self.root.after(self.interval_sec * 1000, self.next_location)

    def _set_image(self, img: Image.Image):
        self.current_photo_ref = ImageTk.PhotoImage(img)
        self.img_label.config(image=self.current_photo_ref, text="")

    def quit_app(self):
        self.save_settings()
        self.root.destroy()
        sys.exit(0)


def main():
    ensure_single_instance()
    root = tk.Tk()
    EarthWidget(root)
    root.mainloop()


if __name__ == "__main__":
    main()
