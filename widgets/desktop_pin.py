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
"""

import ctypes
from ctypes import wintypes
import logger
import win_shell

user32 = ctypes.windll.user32
user32.FindWindowW.restype = wintypes.HWND
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
user32.SetWindowLongPtrW.restype = ctypes.c_void_p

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


def _window(tk_root) -> int:
    return user32.GetParent(tk_root.winfo_id()) or tk_root.winfo_id()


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
            user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, user32.FindWindowW("Progman", None))
            user32.SetWindowPos(
                hwnd, HWND_BOTTOM, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED
            )
            logger.info(f"Pinned HWND {hwnd} to desktop (zero-load HWND_BOTTOM)")
            return True
        else:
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
