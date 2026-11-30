"""
Windows Desktop Pinning Helper.
Uses SetWindowPos(HWND_BOTTOM) to pin widgets cleanly to the desktop layer
(behind all normal windows, visible on desktop) without disappearing on Win11.
"""

import ctypes
import logger

user32 = ctypes.windll.user32
HWND_BOTTOM = 1
HWND_NOTOPMOST = -2
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010


def set_desktop_pin(tk_root, enable: bool) -> bool:
    """Pins or unpins a Tkinter window to the desktop bottom layer."""
    try:
        hwnd = user32.GetParent(tk_root.winfo_id()) or tk_root.winfo_id()
        if enable:
            tk_root.attributes("-topmost", False)
            user32.SetWindowPos(
                hwnd, HWND_BOTTOM, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
            )
            logger.info(f"Pinned HWND {hwnd} to desktop bottom layer (HWND_BOTTOM)")
            return True
        else:
            user32.SetWindowPos(
                hwnd, HWND_NOTOPMOST, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
            )
            logger.info(f"Unpinned HWND {hwnd} from desktop bottom layer")
            return True
    except Exception as e:
        logger.error(f"Desktop pin error: {e}")
        return False
