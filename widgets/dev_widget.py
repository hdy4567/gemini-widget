"""
Dev Widget test bench (run_dev.bat)
- One desktop widget that hosts 8 candidate developer widgets (widgets/dev_panels/).
- 🎨 switches the candidate; the choice and window position persist in dev_settings.json.
- Same window behaviour as the Earth widget: hover header, desktop pin (🖥), always-on-top (📌), drag.
- Not registered for autostart on purpose — it's for trying candidates out.
"""
import json
import os
import sys
import threading
import tkinter as tk

from PIL import ImageTk

import app_paths
import layout
import desktop_pin
import logger
import dev_panels
from dev_panels import base

WIDGET_WIDTH = 320          # default size; resizable with the ↘ grip or the right-click menu
WIDGET_HEIGHT = 284
MIN_W, MAX_W = 220, 1200
MIN_H, MAX_H = 180, 900
SIZE_PRESETS = [(240, 213, "소형"), (320, 284, "기본"), (420, 373, "중형"), (560, 497, "대형"), (480, 284, "와이드")]
SETTINGS_FILE = app_paths.data_file("dev_settings.json", migrate=False)
PID_FILE = app_paths.data_file("dev_widget.pid", migrate=False)

COLOR_TRANSPARENT_KEY = "#010101"
COLOR_BG_SURFACE = "#131722"
COLOR_PRIMARY = "#38bdf8"
COLOR_TEXT_MUTED = "#94a3b8"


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


class DevWidget:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = self.load_settings()
        self.always_on_top = self.settings.get("always_on_top", False)
        self.desktop_pinned = self.settings.get("desktop_pinned", False)
        if self.desktop_pinned and self.always_on_top:
            self.always_on_top = False
        self.w, self.h = self._clamp(self.settings.get("width", WIDGET_WIDTH), self.settings.get("height", WIDGET_HEIGHT))
        base.ANGULAR = bool(self.settings.get("angular", True))
        self._scale = 1.0
        self._render_pending = False

        self.panels = {key: cls() for key, _, cls in dev_panels.PANELS}
        self.panel_key = self.settings.get("panel", dev_panels.DEFAULT_PANEL)
        if self.panel_key not in self.panels:
            self.panel_key = dev_panels.DEFAULT_PANEL
        self.data = {}                 # panel key -> last collected data (or {"__error__": msg})
        self._collecting = set()
        self._timer = None
        self._photo = None
        self.offset_x = self.offset_y = 0

        self._setup_window()
        self._build_ui()
        self._bind_events()
        self.refresh(now=True)

    # ------------------------------------------------------------------ settings
    def load_settings(self) -> dict:
        def_w, def_h = layout.default_size("dev", (WIDGET_WIDTH, WIDGET_HEIGHT))
        defaults = {"x": None, "y": None, "always_on_top": False, "desktop_pinned": False,
                    "panel": dev_panels.DEFAULT_PANEL, "width": def_w, "height": def_h,
                    "angular": True}
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    defaults.update(json.load(f))
            except Exception:
                pass
        return defaults

    def save_settings(self):
        try:
            self.settings.update(always_on_top=self.always_on_top, desktop_pinned=self.desktop_pinned,
                                 panel=self.panel_key, width=self.w, height=self.h, angular=base.ANGULAR)
            if self.root.state() == "normal":
                self.settings["x"], self.settings["y"] = self.root.winfo_x(), self.root.winfo_y()
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
            layout.sync(self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        except Exception:
            pass

    # ------------------------------------------------------------------ window
    def _setup_window(self):
        self.root.title("Dev Widget")
        self.root.geometry(f"{self.w}x{self.h}")
        self.root.resizable(False, False)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", self.always_on_top)
        self.root.configure(bg=COLOR_TRANSPARENT_KEY)
        try:
            self.root.attributes("-transparentcolor", COLOR_TRANSPARENT_KEY)
        except Exception:
            self.root.configure(bg=COLOR_BG_SURFACE)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        sx, sy = self.settings.get("x"), self.settings.get("y")
        if sx is not None and sy is not None:
            px, py = max(0, min(sx, sw - self.w)), max(0, min(sy, sh - self.h))
        else:
            px, py = layout.default_position(
                "dev", sw, sh, (max(40, sw - self.w - 740), max(40, sh - self.h - 360)))
        self.root.geometry(f"+{px}+{py}")

    def _build_ui(self):
        self.img_label = tk.Label(self.root, text="불러오는 중...", bg=COLOR_BG_SURFACE, fg=COLOR_TEXT_MUTED,
                                  font=("Malgun Gothic", 9), bd=0, highlightthickness=0)
        self.img_label.place(x=0, y=0, relwidth=1.0, relheight=1.0)

        pill_bg, pill_hover = "#121722", "#232b3b"
        self.header = tk.Frame(self.root, bg=pill_bg, highlightbackground="#2d3545", highlightthickness=1)
        cfg = {"bg": pill_bg, "fg": "#d8dee9", "activebackground": pill_hover, "activeforeground": "#ffffff",
               "relief": "flat", "bd": 0, "width": 2, "cursor": "hand2", "font": ("Segoe UI", 9)}
        tk.Button(self.header, text="✕", command=self.quit_app, **cfg).pack(side="right", padx=(0, 3), pady=2)
        self.btn_pin = tk.Button(self.header, text="📌", command=self.toggle_pin, **cfg)
        self.btn_pin.config(fg=COLOR_PRIMARY if self.always_on_top else COLOR_TEXT_MUTED)
        self.btn_pin.pack(side="right", pady=2)
        tk.Button(self.header, text="🔄", command=lambda: self.refresh(now=True), **cfg).pack(side="right", pady=2)
        self.btn_design = tk.Button(self.header, text="🎨", command=self.show_design_menu, **cfg)
        self.btn_design.pack(side="right", pady=2)
        self.btn_desktop_pin = tk.Button(self.header, text="🖥", command=self.toggle_desktop_pin, **cfg)
        self.btn_desktop_pin.config(fg=COLOR_PRIMARY if self.desktop_pinned else COLOR_TEXT_MUTED)
        self.btn_desktop_pin.pack(side="right", padx=(3, 0), pady=2)
        if self.desktop_pinned:
            self.root.after(100, lambda: desktop_pin.set_desktop_pin(self.root, True))

        # ↘ resize grip (bottom-right, on hover) — same interaction as the photo widget
        self.resize_grip = tk.Label(self.root, text="↘", bg=pill_bg, fg="#9aa5b1", font=("Segoe UI", 8, "bold"),
                                    cursor="size_nw_se", padx=3, pady=0)
        self.resize_grip.bind("<Button-1>", self._start_resize)
        self.resize_grip.bind("<B1-Motion>", self._do_resize)
        self.resize_grip.bind("<ButtonRelease-1>", self._end_resize)

        # right-click: size presets + corner style
        self.menu = tk.Menu(self.root, tearoff=0, bg="#121722", fg="#d8dee9",
                            activebackground="#232b3b", activeforeground="#ffffff")
        size_menu = tk.Menu(self.menu, tearoff=0, bg="#121722", fg="#d8dee9",
                            activebackground="#232b3b", activeforeground="#ffffff")
        for w, h, label in SIZE_PRESETS:
            size_menu.add_command(label=f"{label} ({w}×{h})", command=lambda ww=w, hh=h: self.set_size(ww, hh))
        self.menu.add_cascade(label="📐 크기", menu=size_menu)
        self.menu.add_command(label="◻ 모서리: 직각 ↔ 둥글게", command=self.toggle_angular)
        self.menu.add_separator()
        self.menu.add_command(label="✕ 종료", command=self.quit_app)

    def _bind_events(self):
        self.img_label.bind("<Button-1>", self._start_drag)
        self.img_label.bind("<B1-Motion>", self._do_drag)
        self.img_label.bind("<ButtonRelease-1>", self._on_release)
        self.img_label.bind("<Button-3>", self._show_menu)
        self.img_label.bind("<MouseWheel>", self._on_wheel)
        self.root.bind("<Enter>", self._on_enter)
        self.root.bind("<Leave>", self._on_leave)

    def _on_wheel(self, event):
        """Mouse wheel scrolls whichever list is under the pointer (ports, worktrees, PRs, clipboard)."""
        steps = -1 if event.delta > 0 else 1
        s = self._scale or 1.0
        try:
            if self.panels[self.panel_key].on_scroll(event.x / s, event.y / s, steps):
                self._queue_render()
        except Exception as e:
            logger.warn(f"Dev panel scroll failed ({self.panel_key}): {e}")

    def _show_menu(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _on_enter(self, event=None):
        self.header.place(relx=1.0, x=-10, y=10, anchor="ne")
        self.header.lift()
        if not self.desktop_pinned:
            self.resize_grip.place(relx=1.0, rely=1.0, x=-4, y=-4, anchor="se")
            self.resize_grip.lift()

    def _on_leave(self, event=None):
        px, py = self.root.winfo_pointerxy()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        if getattr(self, "_resizing", False) or (rx <= px <= rx + self.w and ry <= py <= ry + self.h):
            return
        self.header.place_forget()
        self.resize_grip.place_forget()

    # ------------------------------------------------------------------ resize
    @staticmethod
    def _clamp(w, h):
        return max(MIN_W, min(MAX_W, int(w))), max(MIN_H, min(MAX_H, int(h)))

    def _start_resize(self, event):
        if self.desktop_pinned:
            return
        self._resizing = True
        self._rs = (event.x_root, event.y_root, self.w, self.h)

    def _do_resize(self, event):
        if self.desktop_pinned or not getattr(self, "_resizing", False):
            return
        x0, y0, w0, h0 = self._rs
        self.set_size(w0 + event.x_root - x0, h0 + event.y_root - y0, save=False)

    def _end_resize(self, event):
        self._resizing = False
        self.save_settings()

    def set_size(self, w, h, save=True):
        w, h = self._clamp(w, h)
        if (w, h) == (self.w, self.h):
            return
        self.w, self.h = w, h
        self.root.geometry(f"{w}x{h}")
        self._queue_render()
        if save:
            self.save_settings()

    def toggle_angular(self):
        base.ANGULAR = not base.ANGULAR
        self.root.configure(bg=COLOR_TRANSPARENT_KEY)
        self.save_settings()
        self._render()

    def _queue_render(self):
        """Coalesce rapid resize events into one render per idle cycle."""
        if not self._render_pending:
            self._render_pending = True
            self.root.after_idle(self._flush_render)

    def _flush_render(self):
        self._render_pending = False
        self._render()

    def _start_drag(self, event):
        self._press = (event.x, event.y)
        self._moved = False
        self.offset_x = event.x_root - self.root.winfo_x()
        self.offset_y = event.y_root - self.root.winfo_y()

    def _do_drag(self, event):
        px, py = getattr(self, "_press", (event.x, event.y))
        if abs(event.x - px) > 4 or abs(event.y - py) > 4:
            self._moved = True
        if self._moved and not self.desktop_pinned:
            self.root.geometry(f"+{event.x_root - self.offset_x}+{event.y_root - self.offset_y}")

    def _on_release(self, event):
        if self._moved:
            if not self.desktop_pinned:
                self.save_settings()
            return
        panel = self.panels[self.panel_key]
        s = self._scale or 1.0                       # panels hit-test in logical (design) units
        try:
            if panel.on_click(event.x / s, event.y / s, self.data.get(self.panel_key)):
                self.refresh(now=True)
        except Exception as e:
            logger.warn(f"Dev panel click failed ({self.panel_key}): {e}")

    # ------------------------------------------------------------------ design menu
    def show_design_menu(self):
        menu = tk.Menu(self.root, tearoff=0, bg="#121722", fg="#d8dee9",
                       activebackground="#232b3b", activeforeground="#ffffff")
        for key, label, _ in dev_panels.PANELS:
            mark = "✓ " if self.panel_key == key else "   "
            menu.add_command(label=f"{mark}{label}", command=lambda k=key: self.set_panel(k))
        try:
            menu.tk_popup(self.btn_design.winfo_rootx(),
                          self.btn_design.winfo_rooty() + self.btn_design.winfo_height())
        finally:
            menu.grab_release()

    def set_panel(self, key: str):
        if key not in self.panels:
            return
        self.panel_key = key
        self.save_settings()
        self.refresh(now=True)

    # ------------------------------------------------------------------ data + render loop
    def refresh(self, now=False):
        """Collects the current panel's data off the Tk thread, then renders and reschedules."""
        if self._timer:
            try:
                self.root.after_cancel(self._timer)
            except Exception:
                pass
            self._timer = None
        key = self.panel_key
        if key in self.data:
            self._render()                 # show cached data instantly while the new collect runs
        if key in self._collecting:
            return
        self._collecting.add(key)
        panel = self.panels[key]

        def worker():
            try:
                result = panel.collect()
            except Exception as e:
                result = {"__error__": str(e) or e.__class__.__name__}
            self.root.after(0, lambda: self._collected(key, result))

        threading.Thread(target=worker, daemon=True).start()

    def _collected(self, key, result):
        self._collecting.discard(key)
        self.data[key] = result
        if key == self.panel_key:
            self._render()
            self._timer = self.root.after(self.panels[key].interval_ms, self.refresh)

    def _render(self):
        key = self.panel_key
        panel = self.panels[key]
        data = self.data.get(key)
        if data is None:
            return
        err = data["__error__"] if isinstance(data, dict) and "__error__" in data else None
        try:
            img, self._scale = base.render_panel(panel, self.w, self.h, data, error=err)
        except Exception as e:
            logger.warn(f"Dev panel render failed ({key}): {e}")
            img, self._scale = base.render_panel(panel, self.w, self.h, None, error=f"그리기 오류: {e}")
        self._photo = ImageTk.PhotoImage(img)
        self.img_label.config(image=self._photo, text="", bg=COLOR_TRANSPARENT_KEY)

    # ------------------------------------------------------------------ toggles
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

    def quit_app(self):
        if self._timer:
            try:
                self.root.after_cancel(self._timer)
            except Exception:
                pass
        self.save_settings()
        self.root.destroy()
        sys.exit(0)


def main():
    ensure_single_instance()
    root = tk.Tk()
    DevWidget(root)
    root.mainloop()


if __name__ == "__main__":
    main()
