"""
Windows Desktop Pinning Helper.
Uses WS_EX_TOOLWINDOW + SetWindowPos(HWND_BOTTOM) so widgets stay on the desktop
even when Win + D (Show Desktop) is pressed, without disappearing on Win11.
"""

import ctypes
import logger

user32 = ctypes.windll.user32
HWND_BOTTOM = 1
HWND_NOTOPMOST = -2
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000


def set_desktop_pin(tk_root, enable: bool) -> bool:
    """Pins or unpins a Tkinter window to the desktop bottom layer (survives Win+D)."""
    try:
        hwnd = user32.GetParent(tk_root.winfo_id()) or tk_root.winfo_id()
        if enable:
            tk_root.attributes("-topmost", False)
            ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            new_style = (ex_style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
            user32.SetWindowPos(
                hwnd, HWND_BOTTOM, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED
            )
            logger.info(f"Pinned HWND {hwnd} to desktop (WS_EX_TOOLWINDOW + HWND_BOTTOM)")
            return True
        else:
            user32.SetWindowPos(
                hwnd, HWND_NOTOPMOST, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED
            )
            logger.info(f"Unpinned HWND {hwnd} from desktop bottom layer")
            return True
    except Exception as e:
        logger.error(f"Desktop pin error: {e}")
        return False
