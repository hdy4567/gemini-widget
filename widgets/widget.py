"""
Gemini Desktop Floating Widget (Material Design 3 & Background Tray)
- Design: Android Material You inspired rounded card with floating pill controls.
- Behavior: Always-on-top floating by default, settings persistence (position, state).
- Background: Minimizes to Windows System Tray (KakaoTalk style) for near-zero resource usage.
- Integration: Enter copies prompt to clipboard and opens Gemini in browser.
"""

import os
import sys
import json
import threading
import webbrowser
import tkinter as tk
from tkinter import font
import ctypes
import observer
import logger
import api_client
import desktop_pin
import app_paths
import layout

try:
    import pyperclip
    HAS_PYPERCLIP = True
except ImportError:
    HAS_PYPERCLIP = False

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_PYSTRAY = True
except ImportError:
    HAS_PYSTRAY = False

GEMINI_URL = "https://gemini.google.com/app"
WIDGET_WIDTH = 320
WIDGET_HEIGHT = 240
SETTINGS_FILE = app_paths.data_file("settings.json")

# Material You / Google Create-My-Widget Rounded Purple Theme
COLOR_TRANSPARENT_KEY = "#010101"
COLOR_BG_SURFACE = "#1d1b26"       # Material You Dark Purple Surface
COLOR_BG_CARD = "#292536"          # Elevated Pill Container
COLOR_OUTLINE = "#a855f7"          # Soft Purple Outer Glow
COLOR_PRIMARY = "#d0bcff"          # Material You Lavender Primary
COLOR_PRIMARY_HOVER = "#eaddff"
COLOR_ON_PRIMARY = "#381e72"       # Deep Purple Text on Primary
COLOR_TEXT_MAIN = "#f3edf7"        # Soft White-Lavender
COLOR_TEXT_MUTED = "#cac4d0"       # M3 On Surface Variant
COLOR_SUCCESS = "#a8dab5"          # Green snackbar
COLOR_WARNING = "#f28b82"          # Red snackbar
COLOR_HANDLE = "#9a82db"           # Rounded Purple Pill Handle


def create_tray_icon_image():
    """Dynamically generates a 64x64 Material-style Gemini star icon."""
    size = 64
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Circle background (Material dark chip)
    draw.ellipse((4, 4, size - 4, size - 4), fill=(30, 31, 34, 255), outline=(168, 199, 250, 220), width=3)

    # Gemini 4-point star in center
    cx, cy = size // 2, size // 2
    r_outer = 18
    r_inner = 5
    star_points = [
        (cx, cy - r_outer),
        (cx + r_inner, cy - r_inner),
        (cx + r_outer, cy),
        (cx + r_inner, cy + r_inner),
        (cx, cy + r_outer),
        (cx - r_inner, cy + r_inner),
        (cx - r_outer, cy),
        (cx - r_inner, cy - r_inner),
    ]
    draw.polygon(star_points, fill=(168, 199, 250, 255))
    return image


class GeminiWidget:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = self.load_settings()

        self.always_on_top = self.settings.get("always_on_top", True)
        self.opacity = self.settings.get("opacity", 0.98)
        self.placeholder_text = "Gemini에게 물어볼 내용을 입력하세요..."
        self.status_reset_timer = None
        self.tray_icon = None
        self.api_client = api_client.GeminiWebApiClient()
        self.response_window = None
        self.task_window = None
        self.task_memos = self.settings.get("task_memos", [])
        self.desktop_pinned = self.settings.get("desktop_pinned", True)
        if self.desktop_pinned and self.always_on_top:
            self.always_on_top = False

        self.offset_x = 0
        self.offset_y = 0

        self._setup_window()
        self._build_ui()
        self._bind_events()
        self._setup_tray()

    def load_settings(self) -> dict:
        """Loads persistent user configuration."""
        defaults = {
            "x": None,
            "y": None,
            "always_on_top": True,
            "desktop_pinned": True,
            "opacity": 0.98,
            "minimize_to_tray": True,
            "target_url": GEMINI_URL
        }
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    defaults.update(data)
            except Exception:
                pass
        return defaults

    def save_settings(self):
        """Persists current configuration to disk."""
        try:
            self.settings["always_on_top"] = self.always_on_top
            self.settings["desktop_pinned"] = self.desktop_pinned
            if hasattr(self, "url_var"):
                self.settings["target_url"] = self.url_var.get().strip() or GEMINI_URL
            self.settings["opacity"] = self.opacity
            if self.root.winfo_exists():
                self.settings["x"] = self.root.winfo_x()
                self.settings["y"] = self.root.winfo_y()
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
            layout.sync(self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        except Exception:
            pass

    def _setup_window(self):
        self.root.title("Gemini Widget")
        self.root.geometry(f"{WIDGET_WIDTH}x{WIDGET_HEIGHT}")
        self.root.resizable(False, False)
        self.root.overrideredirect(True)

        # Transparency key for true rounded corners on Windows
        self.root.configure(bg=COLOR_TRANSPARENT_KEY)
        try:
            self.root.attributes("-transparentcolor", COLOR_TRANSPARENT_KEY)
            self.root.attributes("-alpha", self.opacity)
        except Exception:
            pass

        self.root.attributes("-topmost", self.always_on_top)

        # Restore saved position or use the default layout
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        saved_x = self.settings.get("x")
        saved_y = self.settings.get("y")

        if saved_x is not None and saved_y is not None:
            # Check bounds
            pos_x = max(0, min(saved_x, screen_w - WIDGET_WIDTH))
            pos_y = max(0, min(saved_y, screen_h - WIDGET_HEIGHT))
        else:
            pos_x, pos_y = self._default_position(screen_w, screen_h)

        self.root.geometry(f"+{pos_x}+{pos_y}")

        # Windows 11 DWM rounded corner hint
        self._apply_native_round_corners()

    @staticmethod
    def _default_position(screen_w: int, screen_h: int) -> tuple:
        return layout.default_position("gemini", screen_w, screen_h,
                                       (screen_w - WIDGET_WIDTH - 50, screen_h - WIDGET_HEIGHT - 90))

    def _apply_native_round_corners(self):
        """Attempts to apply Windows 11 DWM rounded corner attribute."""
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            if not hwnd:
                hwnd = self.root.winfo_id()
            DWMWA_WINDOW_CORNER_PREFERENCE = 33
            DWMWCP_ROUND = 2
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd,
                DWMWA_WINDOW_CORNER_PREFERENCE,
                ctypes.byref(ctypes.c_int(DWMWCP_ROUND)),
                ctypes.sizeof(ctypes.c_int)
            )
        except Exception:
            pass

    def _draw_rounded_card(self, canvas, w, h, radius=22):
        """Draws a smooth Material 3 rounded rectangle on the transparent canvas."""
        canvas.delete("card_bg")
        pad = 2
        x1, y1 = pad, pad
        x2, y2 = w - pad, h - pad

        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1,
        ]
        canvas.create_polygon(
            points,
            smooth=True,
            fill=COLOR_BG_SURFACE,
            outline=COLOR_OUTLINE,
            width=1.5,
            tags="card_bg"
        )

    def _build_ui(self):
        # 1. Main Canvas (handles rounded background + transparency mask)
        self.canvas = tk.Canvas(
            self.root,
            width=WIDGET_WIDTH,
            height=WIDGET_HEIGHT,
            bg=COLOR_TRANSPARENT_KEY,
            highlightthickness=0,
            bd=0
        )
        self.canvas.pack(fill="both", expand=True)

        self._draw_rounded_card(self.canvas, WIDGET_WIDTH, WIDGET_HEIGHT, radius=36)

        # 2. Inner Container inside the rounded card
        self.card_frame = tk.Frame(self.canvas, bg=COLOR_BG_SURFACE)
        self.canvas.create_window(
            (WIDGET_WIDTH // 2, WIDGET_HEIGHT // 2),
            window=self.card_frame,
            width=WIDGET_WIDTH - 16,
            height=WIDGET_HEIGHT - 16
        )

        # 3. Top Header Bar (Android Pill Handle & Controls)
        self.header_frame = tk.Frame(self.card_frame, bg=COLOR_BG_SURFACE, height=36)
        self.header_frame.pack(fill="x", side="top", pady=(2, 4))
        self.header_frame.pack_propagate(False)

        # App Brand
        self.brand_frame = tk.Frame(self.header_frame, bg=COLOR_BG_SURFACE)
        self.brand_frame.pack(side="left")

        self.logo_label = tk.Label(
            self.brand_frame,
            text="✦",
            bg=COLOR_BG_SURFACE,
            fg=COLOR_PRIMARY,
            font=("Segoe UI Symbol", 12, "bold")
        )
        self.logo_label.pack(side="left", padx=(4, 2))

        self.title_label = tk.Label(
            self.brand_frame,
            text="Gemini",
            bg=COLOR_BG_SURFACE,
            fg=COLOR_TEXT_MAIN,
            font=("Segoe UI", 10, "bold")
        )
        self.title_label.pack(side="left")

        # Android Drag Handle Pill (center indicator)
        self.handle_canvas = tk.Canvas(
            self.header_frame,
            width=36,
            height=8,
            bg=COLOR_BG_SURFACE,
            highlightthickness=0
        )
        self.handle_canvas.pack(side="left", expand=True)
        # Rounded pill shape for drag handle
        self.handle_canvas.create_oval(2, 2, 8, 6, fill=COLOR_HANDLE, outline=COLOR_HANDLE)
        self.handle_canvas.create_rectangle(5, 2, 31, 6, fill=COLOR_HANDLE, outline=COLOR_HANDLE)
        self.handle_canvas.create_oval(28, 2, 34, 6, fill=COLOR_HANDLE, outline=COLOR_HANDLE)

        # Right Action Icons (Pin, Close)
        icon_btn_style = {
            "bg": COLOR_BG_SURFACE,
            "fg": COLOR_TEXT_MUTED,
            "activebackground": COLOR_BG_CARD,
            "activeforeground": COLOR_TEXT_MAIN,
            "relief": "flat",
            "bd": 0,
            "width": 2,
            "cursor": "hand2",
            "font": ("Segoe UI", 9)
        }

        # Close button (Hides to Tray like KakaoTalk)
        self.btn_close = tk.Button(
            self.header_frame,
            text="✕",
            command=self.hide_to_tray,
            **icon_btn_style
        )
        self.btn_close.pack(side="right", padx=(1, 2))
        self.btn_close.bind("<Enter>", lambda e: self.btn_close.config(bg="#d93025", fg="#ffffff"))
        self.btn_close.bind("<Leave>", lambda e: self.btn_close.config(bg=COLOR_BG_SURFACE, fg=COLOR_TEXT_MUTED))

        # Minimize button (between Pin and Close)
        self.btn_min = tk.Button(
            self.header_frame,
            text="—",
            command=self.hide_to_tray,
            **icon_btn_style
        )
        self.btn_min.pack(side="right", padx=1)

        # Always-on-Top Pin button
        pin_color = COLOR_PRIMARY if self.always_on_top else COLOR_TEXT_MUTED
        self.btn_pin = tk.Button(
            self.header_frame,
            text="📌",
            command=self.toggle_pin,
            **icon_btn_style
        )
        self.btn_pin.config(fg=pin_color)
        self.btn_pin.pack(side="right", padx=1)

        # Gemini API Key Button
        self.btn_api_key = tk.Button(
            self.header_frame,
            text="🔑",
            command=self.open_api_key_dialog,
            **icon_btn_style
        )
        self.btn_api_key.pack(side="right", padx=1)

        # Task Memo List Button (left of API Key button)
        self.btn_tasks = tk.Button(
            self.header_frame,
            text="📝",
            command=self.toggle_task_drawer,
            **icon_btn_style
        )
        self.btn_tasks.pack(side="right", padx=1)

        # WorkerW Desktop Pin Button (leftmost of right-side buttons)
        self.btn_desktop_pin = tk.Button(
            self.header_frame,
            text="🖥",
            command=self.toggle_desktop_pin,
            **icon_btn_style
        )
        self.btn_desktop_pin.config(fg=COLOR_PRIMARY if self.desktop_pinned else COLOR_TEXT_MUTED)
        self.btn_desktop_pin.pack(side="right", padx=1)

        if self.desktop_pinned:
            self.root.after(100, lambda: desktop_pin.set_desktop_pin(self.root, True))

        # 4. Status Banner (Android Snackbar / Chip style)
        self.status_label = tk.Label(
            self.card_frame,
            text="질문을 작성하고 Enter를 누르세요",
            bg=COLOR_BG_SURFACE,
            fg=COLOR_TEXT_MUTED,
            font=("Segoe UI", 8),
            anchor="w"
        )
        self.status_label.pack(fill="x", padx=4, pady=(0, 4))

        # 4.5 Target URL Bar
        self.url_frame = tk.Frame(self.card_frame, bg=COLOR_BG_SURFACE)
        self.url_frame.pack(fill="x", padx=2, pady=(0, 6))

        self.url_label = tk.Label(
            self.url_frame,
            text="🌐",
            bg=COLOR_BG_SURFACE,
            fg=COLOR_TEXT_MUTED,
            font=("Segoe UI", 8)
        )
        self.url_label.pack(side="left", padx=(2, 4))

        self.url_var = tk.StringVar(value=self.settings.get("target_url", GEMINI_URL))
        self.url_entry = tk.Entry(
            self.url_frame,
            textvariable=self.url_var,
            bg=COLOR_BG_CARD,
            fg=COLOR_TEXT_MUTED,
            insertbackground=COLOR_PRIMARY,
            font=("Segoe UI", 8),
            relief="flat",
            bd=2
        )
        self.url_entry.pack(fill="x", expand=True, side="left")
        self.url_entry.bind("<FocusOut>", lambda e: self.save_settings())

        # 5. Input Field (Material 3 Outlined Box)
        self.input_card = tk.Frame(
            self.card_frame,
            bg=COLOR_BG_CARD,
            highlightbackground=COLOR_OUTLINE,
            highlightthickness=1,
            padx=8,
            pady=6
        )
        self.input_card.pack(fill="both", expand=True, padx=2)

        self.text_input = tk.Text(
            self.input_card,
            bg=COLOR_BG_CARD,
            fg=COLOR_TEXT_MAIN,
            insertbackground=COLOR_PRIMARY,
            font=("Segoe UI", 10),
            height=3,
            wrap="word",
            relief="flat",
            bd=0
        )
        self.text_input.pack(fill="both", expand=True)

        # Zero-leak Overlay Placeholder Label (no fake text in Text buffer)
        self.placeholder_label = tk.Label(
            self.text_input,
            text=self.placeholder_text,
            bg=COLOR_BG_CARD,
            fg=COLOR_TEXT_MUTED,
            font=("Segoe UI", 10),
            cursor="xterm"
        )
        self.placeholder_label.place(x=2, y=2)
        self.placeholder_label.bind("<Button-1>", lambda e: self.text_input.focus_set())

        # 6. Bottom Controls Bar
        self.bottom_bar = tk.Frame(self.card_frame, bg=COLOR_BG_SURFACE)
        self.bottom_bar.pack(fill="x", side="bottom", pady=(8, 2), padx=2)

        self.guide_label = tk.Label(
            self.bottom_bar,
            text="Enter 전송 | Shift+Enter 줄바꿈 | Esc 숨김",
            bg=COLOR_BG_SURFACE,
            fg=COLOR_TEXT_MUTED,
            font=("Segoe UI", 7)
        )
        self.guide_label.pack(side="left", padx=2)

        # Material 3 Pill Button for Send
        self.btn_send = tk.Button(
            self.bottom_bar,
            text="전송 ✦",
            command=self.submit_prompt,
            bg=COLOR_PRIMARY,
            fg=COLOR_ON_PRIMARY,
            activebackground=COLOR_PRIMARY_HOVER,
            activeforeground=COLOR_ON_PRIMARY,
            relief="flat",
            bd=0,
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=3,
            cursor="hand2"
        )
        self.btn_send.pack(side="right")

        # 7. Context Menu for Quick Settings
        self._build_context_menu()

    def _build_context_menu(self):
        """Creates right-click settings context menu."""
        self.context_menu = tk.Menu(self.root, tearoff=0, bg="#282a2c", fg="#e3e3e3", activebackground="#3c4043")
        self.context_menu.add_command(label="📌 항상 위에 고정 토글", command=self.toggle_pin)
        self.context_menu.add_command(label="📍 기본 위치로 리셋", command=self.reset_position)
        self.context_menu.add_command(label="🔑 Gemini API 키 설정", command=self.open_api_key_dialog)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="_ 트레이로 숨기기 (카톡 스타일)", command=self.hide_to_tray)
        self.context_menu.add_command(label="✕ 완전 종료", command=self.quit_app)

    def _bind_events(self):
        # Window Dragging on Header, Logo, Title, Handle Canvas
        draggable_widgets = (
            self.header_frame,
            self.brand_frame,
            self.logo_label,
            self.title_label,
            self.handle_canvas,
            self.card_frame,
            self.canvas
        )
        for w in draggable_widgets:
            w.bind("<Button-1>", self._start_drag)
            w.bind("<B1-Motion>", self._do_drag)
            w.bind("<ButtonRelease-1>", self._end_drag)
            w.bind("<Button-3>", self._show_context_menu)

        # Text change & focus events for zero-leak placeholder
        self.text_input.bind("<KeyRelease>", self._update_placeholder)
        self.text_input.bind("<FocusIn>", self._on_focus_in)
        self.text_input.bind("<FocusOut>", self._on_focus_out)

        # Enter vs Shift+Enter
        self.text_input.bind("<Return>", self._on_enter_pressed)
        self.text_input.bind("<Shift-Return>", self._on_shift_enter_pressed)

        # Escape key to hide to tray (KakaoTalk style)
        self.root.bind("<Escape>", lambda e: self.hide_to_tray())

    def _show_context_menu(self, event):
        try:
            self.context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.context_menu.grab_release()

    def _start_drag(self, event):
        if self.desktop_pinned:
            return
        self.offset_x = event.x_root - self.root.winfo_x()
        self.offset_y = event.y_root - self.root.winfo_y()

    def _do_drag(self, event):
        if self.desktop_pinned:
            return
        new_x = event.x_root - self.offset_x
        new_y = event.y_root - self.offset_y
        self.root.geometry(f"+{new_x}+{new_y}")

    def _end_drag(self, event):
        if self.desktop_pinned:
            return
        self.save_settings()

    def _update_placeholder(self, event=None):
        text = self.text_input.get("1.0", "end-1c")
        if text:
            self.placeholder_label.place_forget()
        else:
            self.placeholder_label.place(x=2, y=2)

    def _on_focus_in(self, event):
        self.input_card.config(highlightbackground=COLOR_PRIMARY)
        self._update_placeholder()

    def _on_focus_out(self, event):
        self.input_card.config(highlightbackground=COLOR_OUTLINE)
        self._update_placeholder()

    def _on_enter_pressed(self, event):
        self.submit_prompt()
        return "break"

    def _on_shift_enter_pressed(self, event):
        return None

    def copy_to_clipboard(self, text: str):
        if HAS_PYPERCLIP:
            pyperclip.copy(text)
        else:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update()

    def open_gemini_browser(self):
        webbrowser.open_new_tab(GEMINI_URL)

    def submit_prompt(self):
        content = self.text_input.get("1.0", "end-1c").strip()
        logger.info(f"submit_prompt triggered: {content!r} (len={len(content)})")

        if not content:
            self.flash_status("⚠️ 질문을 먼저 입력해주세요", fg=COLOR_WARNING)
            return

        # 1. Clear input cleanly
        self.text_input.delete("1.0", "end")
        self._update_placeholder()
        self.root.focus_set()

        # 2. Check if API Key is configured for Genuine Web API integration
        if self.api_client.api_key:
            self.flash_status("🌐 [1/2] Gemini Web API 요청 전송 중...", fg=COLOR_PRIMARY, duration=5000)

            def run_api():
                res = self.api_client.generate_content(
                    content,
                    status_cb=lambda msg, col: self.root.after(0, lambda: self.flash_status(msg, fg=col, duration=4000))
                )
                if res.get("success"):
                    self.root.after(0, lambda: self.show_response_card(content, res.get("text", "")))
                    self.root.after(0, lambda: self.flash_status("✨ 실제 응답 수신 완료!", fg=COLOR_SUCCESS, duration=3500))
                else:
                    self.root.after(0, lambda: self.flash_status(f"❌ {res.get('message', 'API 오류')}", fg=COLOR_WARNING, duration=4000))

            threading.Thread(target=run_api, daemon=True).start()
        else:
            # Fallback when API key is not configured: Copy to clipboard and run UIA observer
            logger.info("API Key not set. Running UIA observer dispatch.")
            self.copy_to_clipboard(content)

            def threadsafe_status_update(msg: str, color: str):
                try:
                    self.root.after(0, lambda: self.flash_status(msg, fg=color, duration=3500))
                except Exception:
                    pass

            exclude_hwnds = [self.root.winfo_id()]
            try:
                parent_hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
                if parent_hwnd:
                    exclude_hwnds.append(parent_hwnd)
            except Exception:
                pass

            target_url = self.url_var.get().strip() or GEMINI_URL
            self.save_settings()

            threading.Thread(
                target=observer.dispatch_with_observation,
                args=(content, target_url, threadsafe_status_update, 1, exclude_hwnds),
                daemon=True
            ).start()

    def show_response_card(self, prompt: str, response_text: str):
        """Displays genuine Gemini API response in a clean, scrollable card next to the widget."""
        if self.response_window and self.response_window.winfo_exists():
            self.response_window.destroy()

        self.response_window = tk.Toplevel(self.root)
        self.response_window.title("Gemini Response")
        self.response_window.geometry("380x320")
        self.response_window.configure(bg="#1e1f20")
        self.response_window.attributes("-topmost", self.always_on_top)

        # Position next to widget
        wx = self.root.winfo_x()
        wy = self.root.winfo_y()
        target_x = max(10, wx - 390) if wx > 400 else wx + WIDGET_WIDTH + 15
        self.response_window.geometry(f"+{target_x}+{wy}")

        # Header
        header = tk.Frame(self.response_window, bg="#282a2c", height=32)
        header.pack(fill="x")
        header.pack_propagate(False)

        title_lbl = tk.Label(
            header,
            text=f"✨ Gemini: {prompt[:16]}...",
            bg="#282a2c",
            fg="#8ab4f8",
            font=("Segoe UI", 9, "bold")
        )
        title_lbl.pack(side="left", padx=8)

        btn_close = tk.Button(
            header,
            text="✕",
            command=self.response_window.destroy,
            bg="#282a2c",
            fg="#e3e3e3",
            relief="flat",
            bd=0,
            font=("Segoe UI", 8),
            cursor="hand2"
        )
        btn_close.pack(side="right", padx=6)

        # Response Text Box (Scrollable)
        text_frame = tk.Frame(self.response_window, bg="#1e1f20", padx=8, pady=8)
        text_frame.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(text_frame)
        scrollbar.pack(side="right", fill="y")

        resp_text_widget = tk.Text(
            text_frame,
            bg="#1e1f20",
            fg="#e3e3e3",
            font=("Segoe UI", 10),
            wrap="word",
            relief="flat",
            bd=0,
            yscrollcommand=scrollbar.set
        )
        resp_text_widget.pack(fill="both", expand=True)
        scrollbar.config(command=resp_text_widget.yview)

        resp_text_widget.insert("1.0", response_text)
        resp_text_widget.config(state="disabled")

        # Bottom Action Bar
        bottom = tk.Frame(self.response_window, bg="#1e1f20", padx=8, pady=6)
        bottom.pack(fill="x", side="bottom")

        btn_copy = tk.Button(
            bottom,
            text="📋 답변 복사",
            command=lambda: [self.copy_to_clipboard(response_text), self.flash_status("📋 답변 복사 완료!", fg=COLOR_SUCCESS)],
            bg="#8ab4f8",
            fg="#131314",
            relief="flat",
            bd=0,
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=3,
            cursor="hand2"
        )
        btn_copy.pack(side="left")

        btn_web = tk.Button(
            bottom,
            text="🌐 웹에서 열기",
            command=lambda: webbrowser.open_new_tab(GEMINI_URL),
            bg="#3c4043",
            fg="#e3e3e3",
            relief="flat",
            bd=0,
            font=("Segoe UI", 8),
            padx=8,
            pady=3,
            cursor="hand2"
        )
        btn_web.pack(side="right")

    def send_task_memo(self, memo_text: str):
        """Inserts memo text into the main widget input box and triggers submit_prompt."""
        if not memo_text.strip():
            return
        self.text_input.delete("1.0", "end")
        self.text_input.insert("1.0", memo_text.strip())
        self._update_placeholder()
        self.submit_prompt()

    def toggle_task_drawer(self):
        """Toggles the Task Memo list window (same height=240, resizable width, scrollable)."""
        if self.task_window and self.task_window.winfo_exists():
            self.task_window.destroy()
            self.task_window = None
            return

        self.task_window = tk.Toplevel(self.root)
        self.task_window.title("Task Memos")
        self.task_window.geometry(f"280x{WIDGET_HEIGHT}")
        self.task_window.minsize(220, WIDGET_HEIGHT)
        self.task_window.maxsize(700, WIDGET_HEIGHT)
        self.task_window.resizable(True, False)
        self.task_window.configure(bg=COLOR_BG_SURFACE)
        self.task_window.attributes("-topmost", self.always_on_top)

        wx = self.root.winfo_x()
        wy = self.root.winfo_y()
        target_x = max(10, wx - 290) if wx > 300 else wx + WIDGET_WIDTH + 10
        self.task_window.geometry(f"+{target_x}+{wy}")

        header = tk.Frame(self.task_window, bg=COLOR_BG_SURFACE, padx=10, pady=6)
        header.pack(fill="x")
        tk.Label(
            header,
            text="📝 Task 메모 (클릭 시 즉시 전송)",
            bg=COLOR_BG_SURFACE,
            fg=COLOR_PRIMARY,
            font=("Segoe UI", 9, "bold")
        ).pack(side="left")

        add_frame = tk.Frame(self.task_window, bg=COLOR_BG_SURFACE, padx=8, pady=4)
        add_frame.pack(fill="x")

        memo_var = tk.StringVar()
        memo_entry = tk.Entry(
            add_frame,
            textvariable=memo_var,
            bg=COLOR_BG_CARD,
            fg=COLOR_TEXT_MAIN,
            insertbackground=COLOR_PRIMARY,
            font=("Segoe UI", 9),
            relief="flat",
            bd=3
        )
        memo_entry.pack(side="left", fill="x", expand=True, padx=(0, 4))

        list_container = tk.Frame(self.task_window, bg=COLOR_BG_SURFACE, padx=8, pady=4)
        list_container.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_container, orient="vertical")
        scrollbar.pack(side="right", fill="y")

        canvas = tk.Canvas(
            list_container,
            bg=COLOR_BG_SURFACE,
            highlightthickness=0,
            yscrollcommand=scrollbar.set
        )
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=canvas.yview)

        inner_frame = tk.Frame(canvas, bg=COLOR_BG_SURFACE)
        canvas_window = canvas.create_window((0, 0), window=inner_frame, anchor="nw")

        def _on_frame_configure(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        inner_frame.bind("<Configure>", _on_frame_configure)
        canvas.bind("<Configure>", _on_canvas_configure)
        canvas.bind("<MouseWheel>", _on_mousewheel)
        inner_frame.bind("<MouseWheel>", _on_mousewheel)

        def render_memos():
            for child in inner_frame.winfo_children():
                child.destroy()
            for idx, text in enumerate(self.task_memos):
                row = tk.Frame(inner_frame, bg=COLOR_BG_CARD, pady=2, padx=4)
                row.pack(fill="x", pady=2)
                row.bind("<MouseWheel>", _on_mousewheel)

                btn_memo = tk.Button(
                    row,
                    text=text,
                    command=lambda t=text: self.send_task_memo(t),
                    bg=COLOR_BG_CARD,
                    fg=COLOR_TEXT_MAIN,
                    activebackground=COLOR_OUTLINE,
                    activeforeground="#ffffff",
                    relief="flat",
                    bd=0,
                    anchor="w",
                    font=("Segoe UI", 9),
                    cursor="hand2"
                )
                btn_memo.pack(side="left", fill="x", expand=True)
                btn_memo.bind("<MouseWheel>", _on_mousewheel)

                btn_del = tk.Button(
                    row,
                    text="✕",
                    command=lambda i=idx: delete_memo(i),
                    bg=COLOR_BG_CARD,
                    fg=COLOR_TEXT_MUTED,
                    relief="flat",
                    bd=0,
                    font=("Segoe UI", 8),
                    cursor="hand2"
                )
                btn_del.pack(side="right", padx=2)
            _on_frame_configure()

        def add_memo(event=None):
            txt = memo_var.get().strip()
            if txt:
                self.task_memos.append(txt)
                memo_var.set("")
                self.save_settings()
                render_memos()

        def delete_memo(index: int):
            if 0 <= index < len(self.task_memos):
                self.task_memos.pop(index)
                self.save_settings()
                render_memos()

        memo_entry.bind("<Return>", add_memo)
        tk.Button(
            add_frame,
            text="+",
            command=add_memo,
            bg=COLOR_PRIMARY,
            fg=COLOR_ON_PRIMARY,
            relief="flat",
            bd=0,
            font=("Segoe UI", 9, "bold"),
            width=3,
            cursor="hand2"
        ).pack(side="right")

        render_memos()

    def open_api_key_dialog(self):
        """Opens a modal dialog to input or update the Gemini API key."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Gemini API 키 설정")
        dialog.geometry("380x200")
        dialog.configure(bg="#1e1f20")
        dialog.attributes("-topmost", True)
        dialog.resizable(False, False)

        wx = self.root.winfo_x()
        wy = self.root.winfo_y()
        dialog.geometry(f"+{wx - 30}+{wy + 20}")

        pad_frame = tk.Frame(dialog, bg="#1e1f20", padx=16, pady=16)
        pad_frame.pack(fill="both", expand=True)

        lbl_title = tk.Label(
            pad_frame,
            text="🔑 Gemini Web API 키 설정",
            bg="#1e1f20",
            fg="#8ab4f8",
            font=("Segoe UI", 11, "bold")
        )
        lbl_title.pack(anchor="w", pady=(0, 6))

        lbl_sub = tk.Label(
            pad_frame,
            text="Google AI Studio에서 무료로 발급받은 API 키를 입력하면\n실제 Web API로 위젯 내에서 즉시 응답을 받습니다.",
            bg="#1e1f20",
            fg="#9aa0a6",
            font=("Segoe UI", 8),
            justify="left"
        )
        lbl_sub.pack(anchor="w", pady=(0, 10))

        entry_var = tk.StringVar(value=self.api_client.api_key or "")
        entry_box = tk.Entry(
            pad_frame,
            textvariable=entry_var,
            bg="#282a2c",
            fg="#e3e3e3",
            insertbackground="#8ab4f8",
            relief="flat",
            font=("Segoe UI", 9),
            bd=4
        )
        entry_box.pack(fill="x", pady=(0, 14))

        btn_frame = tk.Frame(pad_frame, bg="#1e1f20")
        btn_frame.pack(fill="x")

        def on_save():
            k = entry_var.get().strip()
            if k:
                self.api_client.set_api_key(k)
                logger.info("API Key successfully set by user")
                self.flash_status("🔑 API 키 저장 완료!", fg=COLOR_SUCCESS)
            dialog.destroy()

        btn_save = tk.Button(
            btn_frame,
            text="저장",
            command=on_save,
            bg="#8ab4f8",
            fg="#131314",
            relief="flat",
            bd=0,
            font=("Segoe UI", 9, "bold"),
            padx=14,
            pady=4,
            cursor="hand2"
        )
        btn_save.pack(side="left")

        btn_get_key = tk.Button(
            btn_frame,
            text="무료 API 키 발급받기 ↗",
            command=lambda: webbrowser.open_new_tab("https://aistudio.google.com/app/apikey"),
            bg="#3c4043",
            fg="#8ab4f8",
            relief="flat",
            bd=0,
            font=("Segoe UI", 8),
            padx=10,
            pady=4,
            cursor="hand2"
        )
        btn_get_key.pack(side="right")

    def flash_status(self, message: str, fg=COLOR_SUCCESS, duration=2500):
        if self.status_reset_timer:
            self.root.after_cancel(self.status_reset_timer)
        self.status_label.config(text=message, fg=fg)
        self.status_reset_timer = self.root.after(duration, self._reset_status)

    def _reset_status(self):
        self.status_label.config(text="질문을 작성하고 Enter를 누르세요", fg=COLOR_TEXT_MUTED)
        self.status_reset_timer = None

    def toggle_desktop_pin(self):
        self.desktop_pinned = not self.desktop_pinned
        if self.desktop_pinned and self.always_on_top:
            self.always_on_top = False
            self.root.attributes("-topmost", False)
            self.btn_pin.config(fg=COLOR_TEXT_MUTED)
        ok = desktop_pin.set_desktop_pin(self.root, self.desktop_pinned)
        if not ok and self.desktop_pinned:
            self.desktop_pinned = False
            self.flash_status("⚠️ 바탕화면(WorkerW) 결합 실패", fg=COLOR_WARNING, duration=2000)
            return
        self.btn_desktop_pin.config(fg=COLOR_PRIMARY if self.desktop_pinned else COLOR_TEXT_MUTED)
        msg = "🖥 바탕화면에 고정됨 (이동 잠금)" if self.desktop_pinned else "🖥 바탕화면 고정 해제"
        self.flash_status(msg, fg=COLOR_PRIMARY, duration=1800)
        self.save_settings()

    def toggle_pin(self):
        self.always_on_top = not self.always_on_top
        self.root.attributes("-topmost", self.always_on_top)
        pin_color = COLOR_PRIMARY if self.always_on_top else COLOR_TEXT_MUTED
        self.btn_pin.config(fg=pin_color)
        state_str = "항상 위 고정 켜짐" if self.always_on_top else "항상 위 고정 꺼짐"
        self.flash_status(f"📌 {state_str}", fg=COLOR_PRIMARY, duration=1500)
        self.save_settings()

    def reset_position(self):
        """Resets widget position to the default layout."""
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        pos_x, pos_y = self._default_position(screen_w, screen_h)
        self.root.geometry(f"+{pos_x}+{pos_y}")
        self.save_settings()
        self.flash_status("📍 위치가 기본값으로 복원되었습니다", fg=COLOR_PRIMARY, duration=1500)

    # -------------------------------------------------------------
    # System Tray & Background Residency (KakaoTalk Style)
    # -------------------------------------------------------------
    def _setup_tray(self):
        """Initializes system tray icon in a background daemon thread."""
        if not HAS_PYSTRAY:
            return

        def run_tray():
            tray_img = create_tray_icon_image()
            menu = pystray.Menu(
                pystray.MenuItem("✨ Gemini 위젯 열기", self.show_from_tray, default=True),
                pystray.MenuItem("📌 항상 위에 고정", self._tray_toggle_pin, checked=lambda item: self.always_on_top),
                pystray.MenuItem("📍 기본 위치로 리셋", lambda: self.root.after(0, self.reset_position)),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("✕ 완전 종료", self._tray_quit)
            )
            self.tray_icon = pystray.Icon("gemini_widget", tray_img, "Gemini Quick Widget", menu)
            self.tray_icon.run()

        tray_thread = threading.Thread(target=run_tray, daemon=True)
        tray_thread.start()

    def _tray_toggle_pin(self, icon, item):
        self.root.after(0, self.toggle_pin)

    def _tray_quit(self, icon, item):
        self.root.after(0, self.quit_app)

    def hide_to_tray(self):
        """Minimizes window to background tray without killing process."""
        self.save_settings()
        self.root.withdraw()

    def show_from_tray(self, icon=None, item=None):
        """Restores window from background tray."""
        self.root.after(0, self._restore_window)

    def _restore_window(self):
        self.root.deiconify()
        self.root.attributes("-topmost", self.always_on_top)
        self.root.lift()
        self.root.focus_force()
        self.text_input.focus_set()

    def quit_app(self):
        """Completely terminates the application."""
        self.save_settings()
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.root.destroy()
        sys.exit(0)


PID_FILE = app_paths.data_file("widget.pid", migrate=False)


def ensure_single_instance():
    """Terminates any previous widget instance so only 1 task stays alive."""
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


def main():
    ensure_single_instance()
    root = tk.Tk()
    app = GeminiWidget(root)
    root.protocol("WM_DELETE_WINDOW", app.hide_to_tray)
    root.mainloop()


if __name__ == "__main__":
    main()
