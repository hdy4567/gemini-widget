"""
Gemini Desktop Floating Widget (Material Design 3 / Android Style)
- Android Material You rounded card design with seamless transparent window corners.
- Always-on-top desktop floating with persistent geometry and settings.
- Low-resource background execution (KakaoTalk style):
  * Closes to system tray instead of exiting.
  * System tray icon with toggle, pin control, and full exit.
  * 0% idle CPU and ultra-lightweight memory footprint.
"""

import os
import sys
import json
import threading
import tkinter as tk
from tkinter import font
import webbrowser
import ctypes
from typing import Optional

# Optional dependencies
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
WIDGET_WIDTH = 340
WIDGET_HEIGHT = 255  # ~4:3 aspect ratio with comfortable Material padding
CORNER_RADIUS = 24   # Android M3 rounded corner radius
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")

# Material Design 3 Dark Theme Palette (Google / Material You)
M3_SURFACE_BG = "#1e1f20"         # Surface Container High
M3_SURFACE_VARIANT = "#28292a"    # Input box & card highlight
M3_OUTLINE = "#444746"            # Subtle card border
M3_PRIMARY = "#a8c7fa"            # Gemini Blue / Android accent
M3_PRIMARY_CONTAINER = "#004a77"  # Deep blue accent container
M3_ON_PRIMARY = "#041e49"         # Text on primary pill
M3_ON_SURFACE = "#e3e3e3"         # High-contrast text
M3_ON_SURFACE_VARIANT = "#8e918f" # Placeholder & secondary text
M3_CHIP_BG = "#2b2c2e"            # Control chip background
M3_CHIP_HOVER = "#3c3d40"         # Control chip hover
M3_CLOSE_HOVER = "#d93025"        # Google red
M3_SUCCESS = "#81c995"            # Google green toast
M3_WARNING = "#f28b82"            # Google coral/red toast
KEY_TRANSPARENT = "#000001"       # Chroma key for rounded transparency on Windows


def create_tray_icon_image():
    """Dynamically generates a modern Gemini 4-point star icon for system tray."""
    size = (64, 64)
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    
    # Outer rounded background
    draw.rounded_rectangle([2, 2, 62, 62], radius=18, fill=(30, 31, 32, 255))
    
    # Draw stylized Gemini star
    cx, cy = 32, 32
    points = [
        (cx, 8),
        (cx + 6, cy - 6),
        (cx + 24, cy),
        (cx + 6, cy + 6),
        (cx, 56),
        (cx - 6, cy + 6),
        (cx - 24, cy),
        (cx - 6, cy - 6)
    ]
    draw.polygon(points, fill=(168, 199, 250, 255))  # #a8c7fa
    # Center sparkle
    draw.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=(255, 255, 255, 255))
    return image


class GeminiWidget:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = self.load_settings()
        self.always_on_top = self.settings.get("always_on_top", True)
        self.opacity = self.settings.get("opacity", 0.98)
        self.offset_x = 0
        self.offset_y = 0
        self.placeholder_text = "Gemini에게 질문할 내용을 입력하세요..."
        self.status_reset_timer = None
        self.tray_icon = None
        self.tray_thread = None
        self._is_hidden = False

        self._setup_window()
        self._build_material_ui()
        self._bind_events()
        self._setup_system_tray()

    def load_settings(self) -> dict:
        default_settings = {
            "pos_x": None,
            "pos_y": None,
            "always_on_top": True,
            "opacity": 0.98
        }
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    default_settings.update(data)
            except Exception:
                pass
        return default_settings

    def save_settings(self):
        try:
            self.settings["always_on_top"] = self.always_on_top
            self.settings["opacity"] = self.opacity
            self.settings["pos_x"] = self.root.winfo_x()
            self.settings["pos_y"] = self.root.winfo_y()
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2)
        except Exception:
            pass

    def _setup_window(self):
        self.root.title("Gemini Material Widget")
        self.root.geometry(f"{WIDGET_WIDTH}x{WIDGET_HEIGHT}")
        self.root.resizable(False, False)
        self.root.overrideredirect(True)  # Frameless for Android card style
        self.root.attributes("-topmost", self.always_on_top)
        
        # Transparent key for clean rounded corners on Windows
        if sys.platform == "win32":
            try:
                self.root.configure(bg=KEY_TRANSPARENT)
                self.root.attributes("-transparentcolor", KEY_TRANSPARENT)
            except Exception:
                self.root.configure(bg=M3_SURFACE_BG)
        else:
            self.root.configure(bg=M3_SURFACE_BG)

        # Restore window position or place at bottom-right
        pos_x = self.settings.get("pos_x")
        pos_y = self.settings.get("pos_y")
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()

        if pos_x is None or pos_y is None or pos_x < 0 or pos_x > screen_w - 50 or pos_y < 0 or pos_y > screen_h - 50:
            pos_x = screen_w - WIDGET_WIDTH - 40
            pos_y = screen_h - WIDGET_HEIGHT - 90

        self.root.geometry(f"+{pos_x}+{pos_y}")

        # Enable Windows 11 DWM rounded corners if supported
        self._apply_dwm_rounding()

    def _apply_dwm_rounding(self):
        if sys.platform == "win32":
            try:
                # DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2
                DWMWA_WINDOW_CORNER_PREFERENCE = 33
                DWMWCP_ROUND = 2
                hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
                if not hwnd:
                    hwnd = self.root.winfo_id()
                preference = ctypes.c_int(DWMWCP_ROUND)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd,
                    DWMWA_WINDOW_CORNER_PREFERENCE,
                    ctypes.byref(preference),
                    ctypes.sizeof(preference)
                )
            except Exception:
                pass

    def _draw_rounded_card(self, canvas: tk.Canvas, x1, y1, x2, y2, radius, **kwargs):
        """Draws a smooth rounded rectangle on Tkinter canvas for Android M3 feel."""
        points = [
            x1 + radius, y1,
            x1 + radius, y1,
            x2 - radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1 + radius,
            x1, y1
        ]
        return canvas.create_polygon(points, smooth=True, **kwargs)

    def _build_material_ui(self):
        # Master Canvas for rounded background clipping
        self.canvas = tk.Canvas(
            self.root,
            width=WIDGET_WIDTH,
            height=WIDGET_HEIGHT,
            bg=KEY_TRANSPARENT,
            highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)

        # Draw outer subtle border and card body
        self._draw_rounded_card(
            self.canvas,
            1, 1, WIDGET_WIDTH - 1, WIDGET_HEIGHT - 1,
            radius=CORNER_RADIUS,
            fill=M3_SURFACE_BG,
            outline=M3_OUTLINE,
            width=1.5
        )

        # Inner Content Frame embedded in Canvas
        self.card_container = tk.Frame(self.canvas, bg=M3_SURFACE_BG)
        self.canvas_window = self.canvas.create_window(
            (WIDGET_WIDTH // 2, WIDGET_HEIGHT // 2),
            window=self.card_container,
            width=WIDGET_WIDTH - 8,
            height=WIDGET_HEIGHT - 8
        )

        # 1. Android M3 App Bar (Top Control & Drag Strip)
        self.top_bar = tk.Frame(self.card_container, bg=M3_SURFACE_BG, height=36)
        self.top_bar.pack(fill="x", side="top", padx=6, pady=(4, 2))
        self.top_bar.pack_propagate(False)

        # Pill-shaped Gemini Brand Chip
        self.brand_chip = tk.Frame(self.top_bar, bg=M3_CHIP_BG, padx=8, pady=2)
        self.brand_chip.pack(side="left", padx=(4, 6))

        self.logo_label = tk.Label(
            self.brand_chip,
            text="✨",
            bg=M3_CHIP_BG,
            fg=M3_PRIMARY,
            font=("Segoe UI Emoji", 9)
        )
        self.logo_label.pack(side="left")

        self.title_label = tk.Label(
            self.brand_chip,
            text="Gemini",
            bg=M3_CHIP_BG,
            fg=M3_PRIMARY,
            font=("Segoe UI", 9, "bold")
        )
        self.title_label.pack(side="left", padx=(3, 0))

        # Floating drag hint pill
        self.drag_pill = tk.Label(
            self.top_bar,
            text="::: 상시 플로팅",
            bg=M3_SURFACE_BG,
            fg=M3_ON_SURFACE_VARIANT,
            font=("Segoe UI", 8),
            cursor="fleur"
        )
        self.drag_pill.pack(side="left", padx=4)

        # Window Control Buttons (Material Icon Chips)
        chip_btn_style = {
            "bg": M3_CHIP_BG,
            "fg": M3_ON_SURFACE,
            "activebackground": M3_CHIP_HOVER,
            "activeforeground": "#ffffff",
            "relief": "flat",
            "bd": 0,
            "width": 3,
            "font": ("Segoe UI", 9),
            "cursor": "hand2"
        }

        # Close button (Minimizes to Tray KakaoTalk-style)
        self.btn_close = tk.Button(self.top_bar, text="✕", command=self.on_close, **chip_btn_style)
        self.btn_close.pack(side="right", padx=(2, 4))
        self.btn_close.bind("<Enter>", lambda e: self.btn_close.config(bg=M3_CLOSE_HOVER, fg="#ffffff"))
        self.btn_close.bind("<Leave>", lambda e: self.btn_close.config(bg=M3_CHIP_BG, fg=M3_ON_SURFACE))

        # Minimize to Tray button
        self.btn_min = tk.Button(self.top_bar, text="—", command=self.hide_widget, **chip_btn_style)
        self.btn_min.pack(side="right", padx=2)
        self.btn_min.bind("<Enter>", lambda e: self.btn_min.config(bg=M3_CHIP_HOVER))
        self.btn_min.bind("<Leave>", lambda e: self.btn_min.config(bg=M3_CHIP_BG))

        # Pin / Always on top toggle chip
        pin_color = M3_PRIMARY if self.always_on_top else M3_ON_SURFACE_VARIANT
        self.btn_pin = tk.Button(
            self.top_bar,
            text="📌",
            command=self.toggle_pin,
            bg=M3_CHIP_BG,
            fg=pin_color,
            activebackground=M3_CHIP_HOVER,
            relief="flat",
            bd=0,
            width=3,
            font=("Segoe UI", 9),
            cursor="hand2"
        )
        self.btn_pin.pack(side="right", padx=2)
        self.btn_pin.bind("<Enter>", lambda e: self.btn_pin.config(bg=M3_CHIP_HOVER))
        self.btn_pin.bind("<Leave>", lambda e: self.btn_pin.config(bg=M3_CHIP_BG))

        # 2. Main Body (Android Card Content)
        self.body_frame = tk.Frame(self.card_container, bg=M3_SURFACE_BG)
        self.body_frame.pack(fill="both", expand=True, padx=12, pady=(4, 8))

        # Status & Toast Banner
        self.status_label = tk.Label(
            self.body_frame,
            text="질문 입력 후 Enter → Gemini에서 Ctrl+V",
            bg=M3_SURFACE_BG,
            fg=M3_ON_SURFACE_VARIANT,
            font=("Segoe UI", 8),
            anchor="w"
        )
        self.status_label.pack(fill="x", pady=(0, 6))

        # Material 3 Input Card Container
        self.input_card = tk.Frame(
            self.body_frame,
            bg=M3_SURFACE_VARIANT,
            highlightbackground=M3_OUTLINE,
            highlightcolor=M3_PRIMARY,
            highlightthickness=1,
            padx=8,
            pady=6
        )
        self.input_card.pack(fill="both", expand=True)

        # 2-line Prompt Input Box
        self.text_input = tk.Text(
            self.input_card,
            bg=M3_SURFACE_VARIANT,
            fg=M3_ON_SURFACE,
            insertbackground=M3_PRIMARY,
            font=("Segoe UI", 10),
            height=2,
            wrap="word",
            relief="flat",
            bd=0
        )
        self.text_input.pack(fill="both", expand=True)
        self.text_input.insert("1.0", self.placeholder_text)
        self.text_input.config(fg=M3_ON_SURFACE_VARIANT)

        # 3. Bottom Action Bar (Material Capsule Actions)
        self.bottom_bar = tk.Frame(self.card_container, bg=M3_SURFACE_BG)
        self.bottom_bar.pack(fill="x", side="bottom", padx=12, pady=(0, 8))

        self.guide_label = tk.Label(
            self.bottom_bar,
            text="Enter: 전송 | Shift+Enter: 줄바꿈 | Esc: 숨김",
            bg=M3_SURFACE_BG,
            fg=M3_ON_SURFACE_VARIANT,
            font=("Segoe UI", 7)
        )
        self.guide_label.pack(side="left")

        # Android Pill Send Button
        self.btn_send = tk.Button(
            self.bottom_bar,
            text="전송 ↵",
            command=self.submit_prompt,
            bg=M3_PRIMARY,
            fg=M3_ON_PRIMARY,
            activebackground="#c2e7ff",
            activeforeground=M3_ON_PRIMARY,
            relief="flat",
            bd=0,
            font=("Segoe UI", 9, "bold"),
            padx=14,
            pady=4,
            cursor="hand2"
        )
        self.btn_send.pack(side="right")
        self.btn_send.bind("<Enter>", lambda e: self.btn_send.config(bg="#c2e7ff"))
        self.btn_send.bind("<Leave>", lambda e: self.btn_send.config(bg=M3_PRIMARY))

    def _bind_events(self):
        # Dragging events across top bar and canvas
        drag_targets = (self.top_bar, self.brand_chip, self.logo_label, self.title_label, self.drag_pill, self.canvas)
        for target in drag_targets:
            target.bind("<Button-1>", self._start_drag)
            target.bind("<B1-Motion>", self._do_drag)
            target.bind("<ButtonRelease-1>", self._end_drag)

        # Placeholder focus events
        self.text_input.bind("<FocusIn>", self._on_focus_in)
        self.text_input.bind("<FocusOut>", self._on_focus_out)

        # Keyboard shortcuts
        self.text_input.bind("<Return>", self._on_enter_pressed)
        self.text_input.bind("<Shift-Return>", self._on_shift_enter_pressed)
        self.root.bind("<Escape>", lambda e: self.hide_widget())

    def _start_drag(self, event):
        self.offset_x = event.x_root - self.root.winfo_x()
        self.offset_y = event.y_root - self.root.winfo_y()

    def _do_drag(self, event):
        new_x = event.x_root - self.offset_x
        new_y = event.y_root - self.offset_y
        self.root.geometry(f"+{new_x}+{new_y}")

    def _end_drag(self, event):
        # Save position when user finishes dragging
        self.save_settings()

    def _on_focus_in(self, event):
        content = self.text_input.get("1.0", "end-1c")
        if content == self.placeholder_text:
            self.text_input.delete("1.0", "end")
            self.text_input.config(fg=M3_ON_SURFACE)
        self.input_card.config(highlightbackground=M3_PRIMARY)

    def _on_focus_out(self, event):
        content = self.text_input.get("1.0", "end-1c").strip()
        if not content:
            self.text_input.delete("1.0", "end")
            self.text_input.insert("1.0", self.placeholder_text)
            self.text_input.config(fg=M3_ON_SURFACE_VARIANT)
        self.input_card.config(highlightbackground=M3_OUTLINE)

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
        if not content or content == self.placeholder_text:
            self.flash_status("⚠️ 질문 내용을 먼저 입력해주세요", fg=M3_WARNING)
            return

        # 1. Copy prompt to clipboard
        self.copy_to_clipboard(content)

        # 2. Open Gemini in browser
        self.open_gemini_browser()

        # 3. Visual feedback
        self.flash_status("📋 복사 완료! Gemini에서 Ctrl+V로 붙여넣으세요", fg=M3_SUCCESS, duration=3000)

        # 4. Clear input
        self.text_input.delete("1.0", "end")
        self.text_input.insert("1.0", self.placeholder_text)
        self.text_input.config(fg=M3_ON_SURFACE_VARIANT)
        self.root.focus_set()

    def flash_status(self, message: str, fg=M3_SUCCESS, duration=2500):
        if self.status_reset_timer:
            self.root.after_cancel(self.status_reset_timer)
        self.status_label.config(text=message, fg=fg)
        self.status_reset_timer = self.root.after(duration, self._reset_status)

    def _reset_status(self):
        self.status_label.config(text="질문 입력 후 Enter → Gemini에서 Ctrl+V", fg=M3_ON_SURFACE_VARIANT)
        self.status_reset_timer = None

    def toggle_pin(self):
        self.always_on_top = not self.always_on_top
        self.root.attributes("-topmost", self.always_on_top)
        pin_color = M3_PRIMARY if self.always_on_top else M3_ON_SURFACE_VARIANT
        self.btn_pin.config(fg=pin_color)
        state_str = "화면 상단 고정됨 (Always-on-top)" if self.always_on_top else "고정 해제됨"
        self.flash_status(f"📌 {state_str}", fg=M3_PRIMARY, duration=1500)
        self.save_settings()

    # --- KakaoTalk-style Background & System Tray Operations ---

    def _setup_system_tray(self):
        if not HAS_PYSTRAY:
            return

        menu = pystray.Menu(
            pystray.MenuItem("✨ Gemini 위젯 열기 / 숨기기", self.toggle_show_hide, default=True),
            pystray.MenuItem("📌 항상 위에 고정", self._tray_toggle_pin, checked=lambda item: self.always_on_top),
            pystray.MenuItem("📍 화면 중앙으로 위치 초기화", self.reset_position),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("❌ 완전 종료", self.exit_app)
        )

        icon_image = create_tray_icon_image()
        self.tray_icon = pystray.Icon("GeminiWidget", icon_image, "Gemini Floating Widget", menu)
        self.tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
        self.tray_thread.start()

    def _tray_toggle_pin(self, icon, item):
        self.root.after(0, self.toggle_pin)

    def show_widget(self):
        """Restores widget onto the screen."""
        self._is_hidden = False
        self.root.after(0, self._restore_ui)

    def _restore_ui(self):
        self.root.deiconify()
        self.root.attributes("-topmost", self.always_on_top)
        self.root.lift()
        self.root.focus_force()

    def hide_widget(self):
        """Hides widget to system tray (KakaoTalk style low-resource idle)."""
        self._is_hidden = True
        self.root.withdraw()
        if self.tray_icon:
            self.tray_icon.title = "Gemini Widget (백그라운드 실행 중 - 클릭하여 열기)"

    def toggle_show_hide(self, icon=None, item=None):
        if self._is_hidden:
            self.show_widget()
        else:
            self.root.after(0, self.hide_widget)

    def reset_position(self, icon=None, item=None):
        def _do_reset():
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            nx = (sw - WIDGET_WIDTH) // 2
            ny = (sh - WIDGET_HEIGHT) // 2
            self.root.geometry(f"+{nx}+{ny}")
            self.show_widget()
            self.save_settings()
        self.root.after(0, _do_reset)

    def on_close(self):
        """
        Close action: hides to tray like KakaoTalk so it remains instantly accessible.
        If user explicitly wants to quit, they can right-click tray icon -> 완전 종료.
        """
        self.hide_widget()

    def exit_app(self, icon=None, item=None):
        """Completely terminates application."""
        self.save_settings()
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.root.after(0, self.root.destroy)


def main():
    root = tk.Tk()
    app = GeminiWidget(root)
    root.mainloop()


if __name__ == "__main__":
    main()
