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
import desktop_pin
import logger
import dev_panels
from dev_panels import base

WIDGET_WIDTH = 320
WIDGET_HEIGHT = 284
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
        defaults = {"x": None, "y": None, "always_on_top": False, "desktop_pinned": False,
                    "panel": dev_panels.DEFAULT_PANEL}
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
                                 panel=self.panel_key)
            if self.root.state() == "normal":
                self.settings["x"], self.settings["y"] = self.root.winfo_x(), self.root.winfo_y()
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    # ------------------------------------------------------------------ window
    def _setup_window(self):
        self.root.title("Dev Widget")
        self.root.geometry(f"{WIDGET_WIDTH}x{WIDGET_HEIGHT}")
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
            px, py = max(0, min(sx, sw - WIDGET_WIDTH)), max(0, min(sy, sh - WIDGET_HEIGHT))
        else:
            px, py = max(40, sw - WIDGET_WIDTH - 740), max(40, sh - WIDGET_HEIGHT - 360)
        self.root.geometry(f"+{px}+{py}")

    def _build_ui(self):
        self.img_label = tk.Label(self.root, text="불러오는 중...", bg=COLOR_BG_SURFACE, fg=COLOR_TEXT_MUTED,
                                  font=("Malgun Gothic", 9), bd=0, highlightthickness=0)
        self.img_label.place(x=0, y=0, width=WIDGET_WIDTH, height=WIDGET_HEIGHT)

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

    def _bind_events(self):
        self.img_label.bind("<Button-1>", self._start_drag)
        self.img_label.bind("<B1-Motion>", self._do_drag)
        self.img_label.bind("<ButtonRelease-1>", self._on_release)
        self.root.bind("<Enter>", lambda e: (self.header.place(relx=1.0, x=-10, y=10, anchor="ne"),
                                             self.header.lift()))
        self.root.bind("<Leave>", self._on_leave)

    def _on_leave(self, event=None):
        px, py = self.root.winfo_pointerxy()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        if not (rx <= px <= rx + WIDGET_WIDTH and ry <= py <= ry + WIDGET_HEIGHT):
            self.header.place_forget()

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
        try:
            if panel.on_click(event.x, event.y, self.data.get(self.panel_key)):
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
        try:
            if isinstance(data, dict) and "__error__" in data:
                img = base.error_card(WIDGET_WIDTH, WIDGET_HEIGHT, panel.label, data["__error__"])
            else:
                img = panel.render(WIDGET_WIDTH, WIDGET_HEIGHT, data)
        except Exception as e:
            logger.warn(f"Dev panel render failed ({key}): {e}")
            img = base.error_card(WIDGET_WIDTH, WIDGET_HEIGHT, panel.label, f"그리기 오류: {e}")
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
