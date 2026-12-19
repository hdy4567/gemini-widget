"""
↘ resize grip shared by the photo and Earth widgets.

The widget provides root, desktop_pinned, widget_width, widget_height and
set_size(w, h, final): final=False while dragging, True once the size is settled.
Desktop pinning locks the position only, so resizing works while pinned.
"""

import tkinter as tk

import desktop_pin


class ResizeGripMixin:
    _resizing = False

    def _build_resize_grip(self, parent, bg: str):
        self.resize_grip = tk.Label(parent, text="↘", bg=bg, fg="#9aa5b1", font=("Segoe UI", 8, "bold"),
                                    cursor="size_nw_se", padx=3, pady=0)
        self.resize_grip.bind("<Button-1>", self._start_resize)
        self.resize_grip.bind("<B1-Motion>", self._do_resize)
        self.resize_grip.bind("<ButtonRelease-1>", self._end_resize)

    def _start_resize(self, event):
        self._resizing = True
        self._resize_start = (event.x_root, event.y_root, self.widget_width, self.widget_height)

    def _do_resize(self, event):
        if not self._resizing:
            return
        x0, y0, w0, h0 = self._resize_start
        self.set_size(w0 + event.x_root - x0, h0 + event.y_root - y0, False)

    def _end_resize(self, event):
        if not self._resizing:
            return
        self._resizing = False
        self.set_size(self.widget_width, self.widget_height, True)
        if self.desktop_pinned:  # clicking raised the window; send it back behind the others
            desktop_pin.set_desktop_pin(self.root, True)
