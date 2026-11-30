"""
Gemini Desktop Floating Widget (4:3 Aspect Ratio)
- Top Bar: Draggable titlebar with Always-on-Top toggle, minimize, and close.
- Input Area: 2-line prompt input box.
- Enter Key: Automatically copies text to clipboard and opens Gemini new chat in default browser.
"""

import sys
import tkinter as tk
from tkinter import font
import webbrowser

try:
    import pyperclip
    HAS_PYPERCLIP = True
except ImportError:
    HAS_PYPERCLIP = False

GEMINI_URL = "https://gemini.google.com/app"
WIDGET_WIDTH = 320
WIDGET_HEIGHT = 240  # 4:3 aspect ratio (320x240)


class GeminiWidget:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.always_on_top = True
        self.offset_x = 0
        self.offset_y = 0
        self.placeholder_text = "Gemini에게 물어볼 내용을 입력하세요..."
        self.status_reset_timer = None

        self._setup_window()
        self._build_ui()
        self._bind_events()

    def _setup_window(self):
        self.root.title("Gemini Widget")
        self.root.geometry(f"{WIDGET_WIDTH}x{WIDGET_HEIGHT}")
        self.root.resizable(False, False)
        self.root.overrideredirect(True)  # Frameless for modern look
        self.root.attributes("-topmost", self.always_on_top)
        self.root.configure(bg="#131314")

        # Center on screen or place near bottom-right
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        pos_x = screen_width - WIDGET_WIDTH - 60
        pos_y = screen_height - WIDGET_HEIGHT - 100
        self.root.geometry(f"+{pos_x}+{pos_y}")

    def _build_ui(self):
        # Outer Border Frame
        self.border_frame = tk.Frame(
            self.root,
            bg="#282a2c",
            highlightbackground="#3c4043",
            highlightthickness=1
        )
        self.border_frame.pack(fill="both", expand=True)

        # 1. Top Bar ("대충 바" / Title & Control Bar)
        self.top_bar = tk.Frame(self.border_frame, bg="#1e1f20", height=34)
        self.top_bar.pack(fill="x", side="top")
        self.top_bar.pack_propagate(False)

        # Gemini Logo & Title
        self.title_label = tk.Label(
            self.top_bar,
            text="✨ Gemini",
            bg="#1e1f20",
            fg="#8ab4f8",
            font=("Segoe UI", 10, "bold")
        )
        self.title_label.pack(side="left", padx=(10, 5))

        # Drag grip hint
        self.drag_hint = tk.Label(
            self.top_bar,
            text="::: 드래그 이동",
            bg="#1e1f20",
            fg="#5f6368",
            font=("Segoe UI", 8)
        )
        self.drag_hint.pack(side="left", padx=2)

        # Window Control Buttons
        btn_style = {
            "bg": "#1e1f20",
            "fg": "#e3e3e3",
            "activebackground": "#303134",
            "activeforeground": "#ffffff",
            "relief": "flat",
            "bd": 0,
            "width": 3,
            "font": ("Segoe UI", 9)
        }

        self.btn_close = tk.Button(self.top_bar, text="✕", command=self.on_close, **btn_style)
        self.btn_close.pack(side="right", padx=(0, 4))
        self.btn_close.bind("<Enter>", lambda e: self.btn_close.config(bg="#d93025", fg="#ffffff"))
        self.btn_close.bind("<Leave>", lambda e: self.btn_close.config(bg="#1e1f20", fg="#e3e3e3"))

        self.btn_min = tk.Button(self.top_bar, text="—", command=self.on_minimize, **btn_style)
        self.btn_min.pack(side="right")

        self.btn_pin = tk.Button(
            self.top_bar,
            text="📌",
            command=self.toggle_pin,
            bg="#1e1f20",
            fg="#8ab4f8" if self.always_on_top else "#5f6368",
            activebackground="#303134",
            relief="flat",
            bd=0,
            width=3,
            font=("Segoe UI", 9)
        )
        self.btn_pin.pack(side="right")

        # 2. Main Body Container
        self.body_frame = tk.Frame(self.border_frame, bg="#131314")
        self.body_frame.pack(fill="both", expand=True, padx=12, pady=(10, 8))

        # Status / Feedback Banner (above input)
        self.status_label = tk.Label(
            self.body_frame,
            text="새 질문을 작성하고 Enter를 누르세요",
            bg="#131314",
            fg="#9aa0a6",
            font=("Segoe UI", 8),
            anchor="w"
        )
        self.status_label.pack(fill="x", pady=(0, 6))

        # Input Box Container with rounded effect styling
        self.input_container = tk.Frame(
            self.body_frame,
            bg="#1e1f20",
            highlightbackground="#3c4043",
            highlightthickness=1,
            padx=6,
            pady=6
        )
        self.input_container.pack(fill="both", expand=True)

        # 2-line Text Box
        self.text_input = tk.Text(
            self.input_container,
            bg="#1e1f20",
            fg="#e3e3e3",
            insertbackground="#8ab4f8",
            font=("Segoe UI", 10),
            height=2,
            wrap="word",
            relief="flat",
            bd=0
        )
        self.text_input.pack(fill="both", expand=True)
        self.text_input.insert("1.0", self.placeholder_text)
        self.text_input.config(fg="#5f6368")

        # 3. Bottom Guide Bar
        self.bottom_bar = tk.Frame(self.body_frame, bg="#131314")
        self.bottom_bar.pack(fill="x", side="bottom", pady=(6, 0))

        self.guide_label = tk.Label(
            self.bottom_bar,
            text="Enter: 복사 및 Gemini 열기 | Shift+Enter: 줄바꿈",
            bg="#131314",
            fg="#5f6368",
            font=("Segoe UI", 7)
        )
        self.guide_label.pack(side="left")

        self.btn_send = tk.Button(
            self.bottom_bar,
            text="전송 ↵",
            command=self.submit_prompt,
            bg="#8ab4f8",
            fg="#131314",
            activebackground="#aecbfa",
            activeforeground="#131314",
            relief="flat",
            bd=0,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=2,
            cursor="hand2"
        )
        self.btn_send.pack(side="right")

    def _bind_events(self):
        # Window Dragging on Top Bar and Labels
        for widget in (self.top_bar, self.title_label, self.drag_hint):
            widget.bind("<Button-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._do_drag)

        # Placeholder focus events
        self.text_input.bind("<FocusIn>", self._on_focus_in)
        self.text_input.bind("<FocusOut>", self._on_focus_out)

        # Enter vs Shift+Enter
        self.text_input.bind("<Return>", self._on_enter_pressed)
        self.text_input.bind("<Shift-Return>", self._on_shift_enter_pressed)

        # Escape key to clear or close
        self.root.bind("<Escape>", lambda e: self.on_minimize())

    def _start_drag(self, event):
        self.offset_x = event.x_root - self.root.winfo_x()
        self.offset_y = event.y_root - self.root.winfo_y()

    def _do_drag(self, event):
        new_x = event.x_root - self.offset_x
        new_y = event.y_root - self.offset_y
        self.root.geometry(f"+{new_x}+{new_y}")

    def _on_focus_in(self, event):
        content = self.text_input.get("1.0", "end-1c")
        if content == self.placeholder_text:
            self.text_input.delete("1.0", "end")
            self.text_input.config(fg="#e3e3e3")
        self.input_container.config(highlightbackground="#8ab4f8")

    def _on_focus_out(self, event):
        content = self.text_input.get("1.0", "end-1c").strip()
        if not content:
            self.text_input.delete("1.0", "end")
            self.text_input.insert("1.0", self.placeholder_text)
            self.text_input.config(fg="#5f6368")
        self.input_container.config(highlightbackground="#3c4043")

    def _on_enter_pressed(self, event):
        # Prevent default newline insertion and trigger submission
        self.submit_prompt()
        return "break"

    def _on_shift_enter_pressed(self, event):
        # Allow newline insertion on Shift+Enter
        return None

    def copy_to_clipboard(self, text: str):
        """Copies text to clipboard using pyperclip or tkinter fallback."""
        if HAS_PYPERCLIP:
            pyperclip.copy(text)
        else:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update()  # stay on clipboard

    def open_gemini_browser(self):
        """Opens Gemini new chat in the default browser."""
        webbrowser.open_new_tab(GEMINI_URL)

    def submit_prompt(self):
        content = self.text_input.get("1.0", "end-1c").strip()
        if not content or content == self.placeholder_text:
            self.flash_status("⚠️ 질문 내용을 먼저 입력해주세요", fg="#f28b82")
            return

        # 1. Copy prompt to clipboard
        self.copy_to_clipboard(content)

        # 2. Open Gemini in browser
        self.open_gemini_browser()

        # 3. Visual feedback
        self.flash_status("📋 복사 완료! Gemini에서 Ctrl+V로 붙여넣으세요", fg="#81c995", duration=3000)

        # 4. Clear input
        self.text_input.delete("1.0", "end")
        self.text_input.insert("1.0", self.placeholder_text)
        self.text_input.config(fg="#5f6368")
        self.root.focus_set()

    def flash_status(self, message: str, fg="#81c995", duration=2500):
        if self.status_reset_timer:
            self.root.after_cancel(self.status_reset_timer)
        self.status_label.config(text=message, fg=fg)
        self.status_reset_timer = self.root.after(duration, self._reset_status)

    def _reset_status(self):
        self.status_label.config(text="새 질문을 작성하고 Enter를 누르세요", fg="#9aa0a6")
        self.status_reset_timer = None

    def toggle_pin(self):
        self.always_on_top = not self.always_on_top
        self.root.attributes("-topmost", self.always_on_top)
        pin_color = "#8ab4f8" if self.always_on_top else "#5f6368"
        self.btn_pin.config(fg=pin_color)
        state_str = "고정됨 (Always on top)" if self.always_on_top else "고정 해제"
        self.flash_status(f"📌 {state_str}", fg="#8ab4f8", duration=1500)

    def on_minimize(self):
        self.root.iconify()

    def on_close(self):
        self.root.destroy()


def main():
    root = tk.Tk()
    app = GeminiWidget(root)
    root.mainloop()


if __name__ == "__main__":
    main()
