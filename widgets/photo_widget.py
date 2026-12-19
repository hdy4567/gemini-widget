"""
Google Photos Floating Slideshow Widget (Material You Rounded Purple Design)
- Displays photos from Google Photos Picker API or a local/synced folder.
- Automatically cycles through photos at configurable intervals (default: 10s).
- Single-instance PID guard (photo_widget.pid) so only 1 photo widget runs at a time.
"""

import os
import sys
import math
import json
import threading
from datetime import datetime
import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageTk, ImageOps, ImageDraw, ImageFont
import photos_client
import logger
import desktop_pin
import app_paths
import layout
import stamp_frames
import craft_frames
import travel_frames

try:
    import pystray
    HAS_PYSTRAY = True
except ImportError:
    HAS_PYSTRAY = False

WIDGET_WIDTH = 320
WIDGET_HEIGHT = 240
SETTINGS_FILE = app_paths.data_file("photo_settings.json")
PID_FILE = app_paths.data_file("photo_widget.pid", migrate=False)

# Business-Standard Clean Slate Theme
COLOR_TRANSPARENT_KEY = "#010101"
COLOR_BG_SURFACE = "#1f242d"
COLOR_BG_CARD = "#282e38"
COLOR_OUTLINE = "#3b4252"
COLOR_PRIMARY = "#4f8cff"
COLOR_ON_PRIMARY = "#ffffff"
COLOR_TEXT_MAIN = "#eceff4"
COLOR_TEXT_MUTED = "#9aa5b1"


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


class PhotoWidget:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = self.load_settings()
        self.always_on_top = self.settings.get("always_on_top", True)
        self.interval_sec = self.settings.get("interval_sec", 10)
        self.folder_path = self.settings.get("folder_path", "")
        self.shape = self.settings.get("shape", "rounded")
        def_w, def_h = layout.default_size("photo", (WIDGET_WIDTH, WIDGET_HEIGHT))
        self.widget_width = max(180, min(800, int(self.settings.get("width", def_w))))
        self.widget_height = max(140, min(600, int(self.settings.get("height", def_h))))
        self.paused = False
        self.desktop_pinned = self.settings.get("desktop_pinned", True)
        if self.desktop_pinned and self.always_on_top:
            self.always_on_top = False

        self.picker_client = photos_client.GooglePhotosPickerClient()
        self.image_paths = []
        self.current_index = 0
        self.current_photo_ref = None
        self._last_rendered_img = None
        self._fade_timer = None
        self.slide_timer = None
        self.tray_icon = None
        self.offset_x = 0
        self.offset_y = 0

        self._setup_window()
        self._build_ui()
        self._bind_events()
        self._load_initial_images()
        self._setup_tray()

    def load_settings(self) -> dict:
        defaults = {
            "x": None,
            "y": None,
            "always_on_top": True,
            "interval_sec": 10,
            "folder_path": "",
            "shape": "rounded",
            "desktop_pinned": True,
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
            self.settings["interval_sec"] = self.interval_sec
            self.settings["folder_path"] = self.folder_path
            self.settings["shape"] = self.shape
            self.settings["desktop_pinned"] = self.desktop_pinned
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
        self.root.title("Gemini Photo Widget")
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
                "photo", screen_w, screen_h,
                (screen_w - self.widget_width - 50, max(40, screen_h - self.widget_height - 360)))
        self.root.geometry(f"+{px}+{py}")

    @staticmethod
    def _get_flower_points(w: int, h: int, steps: int = 60, margin: int = 4) -> list:
        cx, cy = w / 2, h / 2
        rx, ry = w / 2 - margin, h / 2 - margin
        pts = []
        for i in range(steps):
            ang = (2 * math.pi * i) / steps
            scallop = 1.0 + 0.06 * math.cos(8 * ang)
            pts.append((cx + rx * scallop * math.cos(ang), cy + ry * scallop * math.sin(ang)))
        return pts

    @staticmethod
    def _get_hexagon_points(w: int, h: int, margin: int = 4) -> list:
        dx = max(16, int((w - 2 * margin) * 0.24))
        return [
            (margin + dx, margin),
            (w - margin - dx, margin),
            (w - margin, h / 2),
            (w - margin - dx, h - margin),
            (margin + dx, h - margin),
            (margin, h / 2),
        ]

    def _draw_rounded_card(self, canvas, w, h, r=36):
        canvas.delete("frame_bg")
        shape = getattr(self, "shape", "rounded")
        if shape == "circle":
            canvas.create_oval(2, 2, w - 2, h - 2, fill=COLOR_BG_SURFACE, outline=COLOR_OUTLINE, width=2, tags="frame_bg")
        elif shape == "pill":
            # Draw true pill without vertical chord artifacts
            d = h - 4
            canvas.create_oval(2, 2, 2 + d, h - 2, fill=COLOR_BG_SURFACE, outline=COLOR_OUTLINE, width=2, tags="frame_bg")
            canvas.create_oval(w - 2 - d, 2, w - 2, h - 2, fill=COLOR_BG_SURFACE, outline=COLOR_OUTLINE, width=2, tags="frame_bg")
            canvas.create_rectangle(2 + d // 2, 2, w - 2 - d // 2, h - 2, fill=COLOR_BG_SURFACE, outline="", tags="frame_bg")
            canvas.create_line(2 + d // 2, 2, w - 2 - d // 2, 2, fill=COLOR_OUTLINE, width=2, tags="frame_bg")
            canvas.create_line(2 + d // 2, h - 2, w - 2 - d // 2, h - 2, fill=COLOR_OUTLINE, width=2, tags="frame_bg")
        elif shape == "flower":
            pts = [coord for pt in self._get_flower_points(w, h, steps=48, margin=8) for coord in pt]
            canvas.create_polygon(pts, smooth=True, fill=COLOR_BG_SURFACE, outline=COLOR_OUTLINE, width=2, tags="frame_bg")
        elif shape == "hexagon":
            pts = [coord for pt in self._get_hexagon_points(w, h, margin=3) for coord in pt]
            canvas.create_polygon(pts, fill=COLOR_BG_SURFACE, outline=COLOR_OUTLINE, width=2, tags="frame_bg")
        else:
            # Default / stamp / stamp_dark / polaroid / film / ticket / airmail / arch: rendered directly in _apply_shape_mask
            pass
        canvas.tag_lower("frame_bg")

    def _build_ui(self):
        self.canvas = tk.Canvas(
            self.root, width=self.widget_width, height=self.widget_height,
            bg=COLOR_TRANSPARENT_KEY, highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)
        self._draw_rounded_card(self.canvas, self.widget_width, self.widget_height, r=16)

        self.card = tk.Frame(self.canvas, bg=COLOR_TRANSPARENT_KEY)
        self.card_win = self.canvas.create_window(
            (self.widget_width // 2, self.widget_height // 2),
            window=self.card, width=self.widget_width - 4, height=self.widget_height - 4
        )

        # Full-bleed Photo Display Area (fills entire card)
        self.img_label = tk.Label(
            self.card, text="☁️\n\nGoogle Photos 사진을 선택하세요",
            bg=COLOR_BG_SURFACE, fg=COLOR_TEXT_MUTED, font=("Segoe UI", 10),
            wraplength=240, justify="center"
        )
        self.img_label.place(x=0, y=0, relwidth=1, relheight=1)

        # Compact Floating Top-Right Action Pill (no clunky full-width bar)
        PILL_BG = "#141820"
        PILL_HOVER = "#252c3a"
        self.header = tk.Frame(self.card, bg=PILL_BG, highlightbackground="#2d3545", highlightthickness=1)

        btn_cfg = {
            "bg": PILL_BG, "fg": "#d8dee9",
            "activebackground": PILL_HOVER, "activeforeground": "#ffffff",
            "relief": "flat", "bd": 0, "width": 2, "cursor": "hand2", "font": ("Segoe UI", 9)
        }
        tk.Button(self.header, text="✕", command=self.hide_to_tray, **btn_cfg).pack(side="right", padx=(0, 3), pady=2)
        tk.Button(self.header, text="—", command=self.hide_to_tray, **btn_cfg).pack(side="right", pady=2)
        self.btn_pin = tk.Button(self.header, text="📌", command=self.toggle_pin, **btn_cfg)
        self.btn_pin.config(fg=COLOR_PRIMARY if self.always_on_top else "#8892a4")
        self.btn_pin.pack(side="right", pady=2)
        tk.Button(self.header, text="☁️", command=self.start_google_photos_picker, **btn_cfg).pack(side="right", pady=2)
        self.btn_design = tk.Button(self.header, text="🎨", command=self.show_design_menu, **btn_cfg)
        self.btn_design.pack(side="right", pady=2)
        self.btn_desktop_pin = tk.Button(self.header, text="🖥", command=self.toggle_desktop_pin, **btn_cfg)
        self.btn_desktop_pin.config(fg=COLOR_PRIMARY if self.desktop_pinned else "#8892a4")
        self.btn_desktop_pin.pack(side="right", padx=(3, 0), pady=2)

        if self.desktop_pinned:
            self.root.after(100, lambda: desktop_pin.set_desktop_pin(self.root, True))

        # Compact Floating Bottom Playback Pill
        self.bottom = tk.Frame(self.card, bg=PILL_BG, highlightbackground="#2d3545", highlightthickness=1)

        self.status_lbl = tk.Label(
            self.bottom, text=f"{self.interval_sec}s",
            bg=PILL_BG, fg="#9aa5b1", font=("Segoe UI", 8)
        )
        self.status_lbl.pack(side="left", padx=(8, 4), pady=2)

        ctrl_cfg = {
            "bg": PILL_BG, "fg": "#eceff4", "activebackground": PILL_HOVER,
            "activeforeground": "#ffffff", "relief": "flat",
            "bd": 0, "font": ("Segoe UI", 8), "padx": 5, "cursor": "hand2"
        }
        tk.Button(self.bottom, text="▶", command=self.next_photo, **ctrl_cfg).pack(side="right", padx=(0, 4), pady=2)
        self.btn_pause = tk.Button(self.bottom, text="⏸", command=self.toggle_pause, **ctrl_cfg)
        self.btn_pause.pack(side="right", pady=2)
        tk.Button(self.bottom, text="◀", command=self.prev_photo, **ctrl_cfg).pack(side="right", pady=2)

        # Hover Resize Grip (bottom-right)
        self.resize_grip = tk.Label(
            self.card, text="↘", bg=PILL_BG, fg="#9aa5b1",
            font=("Segoe UI", 8, "bold"), cursor="size_nw_se", padx=3, pady=0
        )
        self.resize_grip.bind("<Button-1>", self._start_resize)
        self.resize_grip.bind("<B1-Motion>", self._do_resize)
        self.resize_grip.bind("<ButtonRelease-1>", self._end_resize)

        # Hover show/hide bindings
        self.root.bind("<Enter>", self._on_hover_enter)
        self.root.bind("<Leave>", self._on_hover_leave)

        # Right-click interval, size & account menu
        self.menu = tk.Menu(self.root, tearoff=0, bg=COLOR_BG_CARD, fg=COLOR_TEXT_MAIN)
        size_menu = tk.Menu(self.menu, tearoff=0, bg=COLOR_BG_CARD, fg=COLOR_TEXT_MAIN)
        for w, h, label in [(240, 180, "소형 (240×180)"), (320, 240, "기본 (320×240)"), (420, 315, "중형 (420×315)"), (520, 390, "대형 (520×390)")]:
            size_menu.add_command(label=label, command=lambda ww=w, hh=h: self.set_size(ww, hh))
        self.menu.add_cascade(label="📐 크기 조절", menu=size_menu)
        self.menu.add_separator()
        self.menu.add_command(label="👤 Google 계정 전환/선택", command=lambda: self.start_google_photos_picker(force_select=True))
        self.menu.add_separator()
        for sec, label in [(5, "5초"), (10, "10초"), (30, "30초"), (60, "1분"), (300, "5분")]:
            self.menu.add_command(label=f"⏱ 전환 간격: {label}", command=lambda s=sec: self.set_interval(s))
        self.menu.add_separator()
        self.menu.add_command(label="✕ 종료", command=self.quit_app)

    def _bind_events(self):
        for w in (self.header, self.canvas, self.card, self.img_label):
            w.bind("<Button-1>", self._start_drag)
            w.bind("<B1-Motion>", self._do_drag)
            w.bind("<ButtonRelease-1>", lambda e: self.save_settings())
            w.bind("<Button-3>", self._show_menu)
        self.img_label.bind("<Button-3>", self._show_menu)

    def _show_menu(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _on_hover_enter(self, event=None):
        self.header.place(relx=1.0, x=-12, y=12, anchor="ne")
        self.bottom.place(relx=0.5, rely=1.0, y=-12, anchor="s")
        self.resize_grip.place(relx=1.0, rely=1.0, x=-8, y=-8, anchor="se")
        self.header.lift()
        self.bottom.lift()
        self.resize_grip.lift()

    def _on_hover_leave(self, event=None):
        px, py = self.root.winfo_pointerxy()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        rw, rh = self.root.winfo_width(), self.root.winfo_height()
        if rx <= px <= rx + rw and ry <= py <= ry + rh:
            return
        self.header.place_forget()
        self.bottom.place_forget()
        self.resize_grip.place_forget()

    def _start_resize(self, event):
        if self.desktop_pinned:
            return
        self._resize_start_x = event.x_root
        self._resize_start_y = event.y_root
        self._resize_orig_w = self.widget_width
        self._resize_orig_h = self.widget_height

    def _do_resize(self, event):
        if self.desktop_pinned:
            return
        nw = max(180, min(800, self._resize_orig_w + (event.x_root - self._resize_start_x)))
        nh = max(140, min(600, self._resize_orig_h + (event.y_root - self._resize_start_y)))
        self.set_size(nw, nh, refresh_photo=False)

    def _end_resize(self, event):
        if self.desktop_pinned:
            return
        if self.image_paths:
            self.show_current_photo(animate=False)
        self.save_settings()

    def set_size(self, w: int, h: int, refresh_photo: bool = True):
        self.widget_width = max(180, min(800, int(w)))
        self.widget_height = max(140, min(600, int(h)))
        self.root.geometry(f"{self.widget_width}x{self.widget_height}")
        self.canvas.config(width=self.widget_width, height=self.widget_height)
        self.canvas.coords(self.card_win, self.widget_width // 2, self.widget_height // 2)
        self.canvas.itemconfig(self.card_win, width=self.widget_width - 4, height=self.widget_height - 4)
        self._draw_rounded_card(self.canvas, self.widget_width, self.widget_height)
        if refresh_photo:
            if self.image_paths:
                self.show_current_photo(animate=False)
            self.save_settings()

    def _start_drag(self, event):
        if self.desktop_pinned:
            return
        self.offset_x = event.x_root - self.root.winfo_x()
        self.offset_y = event.y_root - self.root.winfo_y()

    def _do_drag(self, event):
        if self.desktop_pinned:
            return
        self.root.geometry(f"+{event.x_root - self.offset_x}+{event.y_root - self.offset_y}")

    def show_design_menu(self):
        design_menu = tk.Menu(self.root, tearoff=0, bg=COLOR_BG_CARD, fg=COLOR_TEXT_MAIN)
        shapes = [
            ("rounded", "⬜ 둥글둥글 라운드 (기본)"),
            ("circle", "⚪ 원형 액자 (Circle)"),
            ("pill", "💊 캡슐형 (Pill)"),
            ("polaroid", "🖼 폴라로이드 액자 (Polaroid)"),
            ("flower", "🌸 구글 포토 꽃잎 (Flower)"),
            None,
            ("stamp", "📮 빈티지 우표 (Stamp)"),
            ("postmark", "📬 소인 찍힌 우표 (Postmark)"),
            ("airmail", "✈️ 항공우편 (Airmail)"),
            None,
            ("ticket", "🎟 입장권 티켓 (Ticket)"),
            ("tape", "🩹 마스킹테이프 (Tape)"),
            ("tag", "🏷 꼬리표 (Tag)"),
            None,
            ("travel_card", "🧳 여행 카드 (Travel Card)"),
            ("boarding", "🛫 보딩패스 (Boarding Pass)"),
            ("glass", "🫧 글래스 날짜 (Glass)"),
            ("film_date", "📷 필름카메라 날짜 (Film Date)"),
            ("passport", "🛂 여권 입국 도장 (Passport)"),
            ("strip", "🎞 3컷 포토 스트립 (Strip)"),
            None,
            ("film", "🎞 시네마 필름 (Film)"),
            ("arch", "🏛 아치 창문 (Arch)"),
            ("hexagon", "⬡ 헥사곤 (Hexagon)"),
        ]
        for item in shapes:
            if item is None:
                design_menu.add_separator()
                continue
            key, label = item
            mark = "✓ " if self.shape == key else "   "
            design_menu.add_command(label=f"{mark}{label}", command=lambda s=key: self.set_shape(s))
        try:
            x = self.btn_design.winfo_rootx()
            y = self.btn_design.winfo_rooty() + self.btn_design.winfo_height()
            design_menu.tk_popup(x, y)
        finally:
            design_menu.grab_release()

    def set_shape(self, shape: str):
        self.shape = shape
        self._draw_rounded_card(self.canvas, self.widget_width, self.widget_height)
        if self.image_paths:
            self.show_current_photo(animate=False)
        self.save_settings()
        self.status_lbl.config(text=f"디자인: {shape}")

    def toggle_desktop_pin(self):
        self.desktop_pinned = not self.desktop_pinned
        if self.desktop_pinned and self.always_on_top:
            self.always_on_top = False
            self.root.attributes("-topmost", False)
            self.btn_pin.config(fg=COLOR_TEXT_MUTED)
        ok = desktop_pin.set_desktop_pin(self.root, self.desktop_pinned)
        if not ok and self.desktop_pinned:
            self.desktop_pinned = False
            self.status_lbl.config(text="WorkerW 고정 실패")
            return
        self.btn_desktop_pin.config(fg=COLOR_PRIMARY if self.desktop_pinned else COLOR_TEXT_MUTED)
        self.status_lbl.config(text="바탕화면 고정됨 (이동 잠금)" if self.desktop_pinned else "고정 해제됨")
        self.save_settings()

    def toggle_pin(self):
        self.always_on_top = not self.always_on_top
        self.root.attributes("-topmost", self.always_on_top)
        self.btn_pin.config(fg=COLOR_PRIMARY if self.always_on_top else COLOR_TEXT_MUTED)
        self.save_settings()

    def set_interval(self, sec: int):
        self.interval_sec = sec
        self.status_lbl.config(text=f"{sec}초 간격")
        self.save_settings()
        self._schedule_next()

    def toggle_pause(self):
        self.paused = not self.paused
        self.btn_pause.config(text="▶" if self.paused else "⏸")
        if not self.paused:
            self._schedule_next()

    def _load_initial_images(self):
        if self.folder_path and os.path.isdir(self.folder_path):
            self.image_paths = photos_client.list_local_images(self.folder_path)
        if not self.image_paths:
            self.image_paths = photos_client.list_cached_images()
        if self.image_paths:
            self.show_current_photo()
            self._schedule_next()

    def choose_local_folder(self):
        folder = filedialog.askdirectory(title="사진 폴더 선택")
        if folder:
            self.folder_path = folder
            self.save_settings()
            self.image_paths = photos_client.list_local_images(folder)
            self.current_index = 0
            if self.image_paths:
                self.show_current_photo()
                self._schedule_next()
            else:
                self.img_label.config(image="", text="선택한 폴더에 이미지가 없습니다")

    def start_google_photos_picker(self, force_select: bool = False):
        if not self.picker_client.is_configured():
            self.status_lbl.config(text="credentials.json 필요")
            return
        self.status_lbl.config(text="구글 포토 연결 중...")

        def run():
            if force_select:
                self.picker_client.authenticate(force_select_account=True)
            paths = self.picker_client.pick_and_download_photos(
                status_cb=lambda m: self.root.after(0, lambda: self.status_lbl.config(text=m[:22]))
            )
            if paths:
                self.image_paths = paths
                self.current_index = 0
                self.root.after(0, self.show_current_photo)
                self.root.after(0, self._schedule_next)

        threading.Thread(target=run, daemon=True).start()

    def _apply_shape_mask(self, img: Image.Image, path: str = None) -> Image.Image:
        """Masks the image directly into the selected frame shape with transparent corners."""
        w, h = self.widget_width - 8, self.widget_height - 8
        shape = getattr(self, "shape", "rounded")
        img = stamp_frames.protect_key_color(img)
        bg = Image.new("RGBA", (w, h), (1, 1, 1, 255))

        if shape in stamp_frames.STAMP_SHAPES:
            return stamp_frames.render(shape, img, w, h, path=path, index=self.current_index + 1)
        if shape in craft_frames.CRAFT_SHAPES:
            return craft_frames.render(shape, img, w, h, path=path, index=self.current_index + 1)
        if shape in travel_frames.TRAVEL_SHAPES:
            return travel_frames.render(shape, img, w, h, path=path, index=self.current_index + 1,
                                        all_paths=self.image_paths)

        if shape == "polaroid":
            pad = max(10, int(min(w, h) * 0.045))
            bottom_pad = max(26, int(h * 0.17))
            inner_w, inner_h = max(1, w - 2 * pad), max(1, h - pad - bottom_pad)
            photo = stamp_frames.fit_photo(img, (inner_w, inner_h))

            draw = ImageDraw.Draw(bg)
            draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=6, fill=(248, 249, 250, 255), outline=(218, 222, 228, 255), width=1)
            bg.paste(photo, (pad, pad))
            draw.rectangle((pad - 1, pad - 1, w - pad, pad + inner_h), outline=(224, 228, 234, 255), width=1)
            date_str = stamp_frames.photo_date(path)
            if date_str:
                cy = pad + inner_h + (bottom_pad // 2)
                font = stamp_frames._font("georgiai.ttf", max(9, int(min(w, h) * 0.052)))
                draw.text((w // 2, cy), date_str, font=font, fill=(95, 102, 114, 255), anchor="mm")
            return bg

        if shape == "film":
            # Retro cinema film strip with transparent sprocket holes
            band = max(20, int(h * 0.12))
            side_pad = 10
            inner_w, inner_h = max(1, w - 2 * side_pad), max(1, h - 2 * band)
            photo = stamp_frames.fit_photo(img, (inner_w, inner_h))

            draw = ImageDraw.Draw(bg)
            draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=10, fill=(22, 25, 31, 255))
            bg.paste(photo, (side_pad, band))
            draw.rectangle((side_pad - 1, band - 1, w - side_pad, h - band), outline=(58, 65, 78, 255), width=1)

            hole_w, hole_h = 11, max(7, band - 10)
            step = 22
            top_y = (band - hole_h) // 2
            bot_y = h - band + (band - hole_h) // 2
            for x in range(14, w - 14 - hole_w + 1, step):
                draw.rounded_rectangle((x, top_y, x + hole_w, top_y + hole_h), radius=2, fill=(1, 1, 1, 255))
                draw.rounded_rectangle((x, bot_y, x + hole_w, bot_y + hole_h), radius=2, fill=(1, 1, 1, 255))
            return bg

        img = stamp_frames.fit_photo(img, (w, h))
        mask = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(mask)

        if shape == "circle":
            d = min(w, h)
            ox, oy = (w - d) // 2, (h - d) // 2
            draw.ellipse((ox, oy, ox + d, oy + d), fill=255)
        elif shape == "pill":
            r = min(w, h) // 2
            draw.rounded_rectangle((0, 0, w, h), radius=r, fill=255)
        elif shape == "flower":
            pts = self._get_flower_points(w, h, steps=60, margin=4)
            draw.polygon(pts, fill=255)
        elif shape == "hexagon":
            pts = self._get_hexagon_points(w, h, margin=2)
            draw.polygon(pts, fill=255)
        elif shape == "arch":
            arch_d = min(w, h)
            arch_r = arch_d // 2
            draw.pieslice((0, 0, w - 1, arch_d - 1), 180, 360, fill=255)
            draw.rounded_rectangle((0, arch_r - 12, w - 1, h - 1), radius=14, fill=255)
            draw.rectangle((0, arch_r - 12, w - 1, h - 16), fill=255)
        else:
            draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=26, fill=255)

        bg.paste(img, (0, 0), mask)

        # Subtle glass/frame rim highlight
        rim = ImageDraw.Draw(bg)
        if shape == "rounded":
            rim.rounded_rectangle((0, 0, w - 1, h - 1), radius=26, outline=(255, 255, 255, 45), width=2)
        elif shape == "hexagon":
            rim.polygon(self._get_hexagon_points(w, h, margin=2), outline=(210, 222, 240, 180), width=2)
        elif shape == "arch":
            arch_d = min(w, h)
            arch_r = arch_d // 2
            rim.arc((0, 0, w - 1, arch_d - 1), 180, 360, fill=(240, 232, 215, 210), width=2)
            rim.line((0, arch_r, 0, h - 15), fill=(240, 232, 215, 210), width=2)
            rim.line((w - 1, arch_r, w - 1, h - 15), fill=(240, 232, 215, 210), width=2)
            rim.arc((0, h - 29, 28, h - 1), 90, 180, fill=(240, 232, 215, 210), width=2)
            rim.arc((w - 29, h - 29, w - 1, h - 1), 0, 90, fill=(240, 232, 215, 210), width=2)
            rim.line((14, h - 1, w - 15, h - 1), fill=(240, 232, 215, 210), width=2)
        return bg

    def _cancel_fade(self):
        if self._fade_timer:
            try:
                self.root.after_cancel(self._fade_timer)
            except Exception:
                pass
            self._fade_timer = None

    def _display_rgba(self, rgba_img: Image.Image):
        self.current_photo_ref = ImageTk.PhotoImage(rgba_img)
        self.img_label.config(image=self.current_photo_ref, text="", bg=COLOR_TRANSPARENT_KEY)

    def _crossfade_to(self, prev_img: Image.Image, target_img: Image.Image, step: int = 1, total_steps: int = 6):
        alpha = step / total_steps
        blended = Image.blend(prev_img, target_img, alpha)
        self._display_rgba(blended)
        if step < total_steps:
            self._fade_timer = self.root.after(
                35, lambda: self._crossfade_to(prev_img, target_img, step + 1, total_steps)
            )
        else:
            self._fade_timer = None
            self._last_rendered_img = target_img

    def show_current_photo(self, animate: bool = True):
        if not self.image_paths:
            return
        path = self.image_paths[self.current_index % len(self.image_paths)]
        try:
            img = Image.open(path)
            img = ImageOps.exif_transpose(img)
            shaped = self._apply_shape_mask(img, path)
            self._cancel_fade()
            if (
                animate
                and self._last_rendered_img is not None
                and self._last_rendered_img.size == shaped.size
            ):
                self._crossfade_to(self._last_rendered_img, shaped)
            else:
                self._display_rgba(shaped)
                self._last_rendered_img = shaped
            self.status_lbl.config(
                text=f"{self.current_index + 1}/{len(self.image_paths)} ({self.interval_sec}s)"
            )
        except Exception as e:
            logger.warn(f"Failed to load image {path}: {e}")

    def next_photo(self):
        if not self.image_paths:
            return
        self.current_index = (self.current_index + 1) % len(self.image_paths)
        self.show_current_photo()
        self._schedule_next()

    def prev_photo(self):
        if not self.image_paths:
            return
        self.current_index = (self.current_index - 1) % len(self.image_paths)
        self.show_current_photo()
        self._schedule_next()

    def _schedule_next(self):
        if self.slide_timer:
            self.root.after_cancel(self.slide_timer)
        if not self.paused and self.image_paths:
            self.slide_timer = self.root.after(self.interval_sec * 1000, self.next_photo)

    def _setup_tray(self):
        """Initializes system tray icon so PhotoWidget stays alive in the tray."""
        if not HAS_PYSTRAY:
            return

        def create_tray_img():
            img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle([4, 4, 60, 60], radius=14, fill="#4f8cff")
            draw.rounded_rectangle([14, 18, 50, 46], radius=4, fill="#ffffff")
            draw.polygon([(18, 42), (28, 30), (36, 38), (42, 32), (48, 42)], fill="#4f8cff")
            return img

        def run_tray():
            menu = pystray.Menu(
                pystray.MenuItem("🖼 포토 위젯 열기", self.show_from_tray, default=True),
                pystray.MenuItem("📌 항상 위에 고정", lambda icon, item: self.root.after(0, self.toggle_pin), checked=lambda item: self.always_on_top),
                pystray.MenuItem("🖥 바탕화면 고정", lambda icon, item: self.root.after(0, self.toggle_desktop_pin), checked=lambda item: self.desktop_pinned),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("✕ 완전 종료", lambda icon, item: self.root.after(0, self.quit_app)),
            )
            self.tray_icon = pystray.Icon("gemini_photo_widget", create_tray_img(), "Gemini Photo Widget", menu)
            self.tray_icon.run()

        threading.Thread(target=run_tray, daemon=True).start()

    def hide_to_tray(self):
        self.save_settings()
        self.root.withdraw()

    def show_from_tray(self, icon=None, item=None):
        self.root.after(0, self._restore_window)

    def _restore_window(self):
        self.root.deiconify()
        self.root.lift()

    def quit_app(self):
        self._cancel_fade()
        self.save_settings()
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.root.destroy()
        sys.exit(0)


def main():
    try:
        ensure_single_instance()
        root = tk.Tk()
        PhotoWidget(root)
        root.mainloop()
    except Exception as e:
        import traceback
        from tkinter import messagebox
        err_msg = traceback.format_exc()
        logger.error(f"PhotoWidget startup crash: {err_msg}")
        try:
            messagebox.showerror("Photo Widget 오류", f"실행 중 오류가 발생했습니다:\n{e}\n\n로그: gemini_widget.log")
        except Exception:
            pass


if __name__ == "__main__":
    main()
