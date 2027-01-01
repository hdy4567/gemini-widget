"""
Windows Desktop Pinning Helper.
Zero-load one-shot desktop pinning using tk_root.attributes("-topmost", False),
WS_EX_TOOLWINDOW, and SetWindowPos(HWND_BOTTOM).

"Show desktop" (Win+D) raises the desktop window (Progman) above all others, which
covered windows that were merely at the bottom. Windows keeps an owned window above
its owner, so a pinned widget is owned by Progman and comes up together with it.
(Owner, not parent: SetParent into the desktop made the widgets disappear.)

But the desktop remembers which of its windows was used last, and while that was a widget, the
second Win+D didn't bring the user's windows back. So it is made to forget a widget that comes
into use.

When explorer.exe restarts, the old Progman is destroyed and Windows clears the owner of every
pinned widget. Listening for the TaskbarCreated broadcast re-attaches them to the new Progman
with zero polling. The taskbar may be ready before the desktop is: only then it is tried again
every second until there is a desktop.

DesktopPinMixin is what the widgets with a 🖥 button share; the Orca widget draws its own buttons
and calls set_desktop_pin itself.
"""

import ctypes
import tkinter as tk
from ctypes import wintypes
import logger
import win_shell

user32 = ctypes.windll.user32
user32.FindWindowW.restype = wintypes.HWND
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
user32.SetWindowLongPtrW.restype = ctypes.c_void_p
user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
user32.CallWindowProcW.restype = ctypes.c_ssize_t
user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
user32.RegisterWindowMessageW.restype = ctypes.c_uint
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, ctypes.c_uint, ctypes.c_void_p]
user32.SetTimer.restype = ctypes.c_size_t
user32.KillTimer.argtypes = [wintypes.HWND, ctypes.c_size_t]

GWLP_WNDPROC = -4
GWLP_HWNDPARENT = -8  # for a top-level window this is its owner
HWND_BOTTOM = 1
HWND_NOTOPMOST = -2
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WM_NCDESTROY = 0x0082
WM_TIMER = 0x0113
RETRY_TIMER = 0x50494E  # any number that no other timer of the window has
RETRY_MS = 1000

WM_TASKBAR_CREATED = user32.RegisterWindowMessageW("TaskbarCreated")
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM)

# Keeps installed WNDPROC thunks alive: hwnd -> (orig_wndproc, callback)
_taskbar_watchers = {}


def _window(tk_root) -> int:
    return user32.GetParent(tk_root.winfo_id()) or tk_root.winfo_id()


def _attach_to_progman(hwnd: int) -> bool:
    """False while there is no desktop; the window's timer then tries again."""
    progman = user32.FindWindowW("Progman", None)
    if not progman:
        user32.SetTimer(hwnd, RETRY_TIMER, RETRY_MS, None)
        return False
    user32.KillTimer(hwnd, RETRY_TIMER)
    user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, progman)
    user32.SetWindowPos(
        hwnd, HWND_BOTTOM, 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED
    )
    return True


def _watch_taskbar_created(hwnd: int) -> None:
    if hwnd in _taskbar_watchers or not WM_TASKBAR_CREATED:
        return

    def _wndproc(h, msg, wparam, lparam):
        entry = _taskbar_watchers.get(h)
        orig = entry[0] if entry else None
        if msg == WM_TASKBAR_CREATED or (msg == WM_TIMER and wparam == RETRY_TIMER):
            if _attach_to_progman(h):
                logger.info(f"Re-pinned HWND {h} after TaskbarCreated")
            if msg == WM_TIMER:
                return 0
        elif msg == WM_NCDESTROY:
            _unwatch_taskbar_created(h)
        if orig:
            return user32.CallWindowProcW(orig, h, msg, wparam, lparam)
        return 0

    callback = WNDPROC(_wndproc)
    orig = user32.SetWindowLongPtrW(hwnd, GWLP_WNDPROC, ctypes.cast(callback, ctypes.c_void_p))
    if orig:
        _taskbar_watchers[hwnd] = (orig, callback)


def _unwatch_taskbar_created(hwnd: int) -> None:
    user32.KillTimer(hwnd, RETRY_TIMER)
    entry = _taskbar_watchers.pop(hwnd, None)
    if entry:
        orig, _ = entry
        user32.SetWindowLongPtrW(hwnd, GWLP_WNDPROC, orig)


def set_desktop_pin(tk_root, enable: bool) -> bool:
    """Pins or unpins a Tkinter window to the desktop bottom layer with zero polling load."""
    try:
        if enable:
            tk_root.attributes("-topmost", False)
        # Tk may replace the native window when attributes change: apply pending
        # changes first, or the pin lands on a window that no longer exists.
        tk_root.update_idletasks()
        hwnd = _window(tk_root)
        if enable:
            tk_root.bind_all("<FocusIn>", lambda _: win_shell.forget_use(_window(tk_root)))
            ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            new_style = (ex_style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
            attached = _attach_to_progman(hwnd)
            _watch_taskbar_created(hwnd)
            logger.info(f"Pinned HWND {hwnd} to desktop (zero-load HWND_BOTTOM)" if attached
                        else f"No desktop yet to pin HWND {hwnd} to")
            return True
        else:
            _unwatch_taskbar_created(hwnd)
            user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, None)
            user32.SetWindowPos(
                hwnd, HWND_NOTOPMOST, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED
            )
            logger.info(f"Unpinned HWND {hwnd} from desktop bottom layer")
            return True
    except Exception as e:
        logger.error(f"Desktop pin error: {e}")
        return False


class DesktopPinMixin:
    """
    The 🖥 button: a pinned widget stays on the desktop, also in "show desktop" (Win+D) and after a
    restart of explorer.exe.

    The widget provides root, settings (with its defaults filled in), save_settings() and btn_pin, its
    📌 button. It calls _load_pin() before the window is set up and _build_desktop_pin_button() for the header.
    """
    PIN_COLORS = ("#38bdf8", "#94a3b8")  # of the button: pinned, not pinned

    def _load_pin(self):
        self.desktop_pinned = self.settings["desktop_pinned"]
        self.always_on_top = self.settings["always_on_top"] and not self.desktop_pinned

    def _build_desktop_pin_button(self, parent, style: dict, **pack):
        self.btn_desktop_pin = tk.Button(parent, text="🖥", command=self.toggle_desktop_pin, **style)
        self.btn_desktop_pin.config(fg=self.PIN_COLORS[not self.desktop_pinned])
        self.btn_desktop_pin.pack(side="right", **pack)
        if self.desktop_pinned:
            self.root.after(100, lambda: set_desktop_pin(self.root, True))

    def toggle_desktop_pin(self):
        self.desktop_pinned = not self.desktop_pinned
        if self.desktop_pinned and self.always_on_top:
            self.always_on_top = False
            self.root.attributes("-topmost", False)
            self.btn_pin.config(fg=self.PIN_COLORS[1])
        ok = set_desktop_pin(self.root, self.desktop_pinned)
        if not ok and self.desktop_pinned:
            self.desktop_pinned = False
            self._tell_desktop_pin(failed=True)
            return
        self.btn_desktop_pin.config(fg=self.PIN_COLORS[not self.desktop_pinned])
        self._tell_desktop_pin(failed=False)
        self.save_settings()

    def _tell_desktop_pin(self, failed: bool):
        """For a widget that has a line of text to say it in."""
