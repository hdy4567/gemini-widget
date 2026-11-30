"""
Windows WorkerW Desktop Pinning Helper.
Allows widgets to be embedded into the Windows Desktop (WorkerW) so they stay
pinned on the desktop even when Win+D is pressed, and detached back anytime.
"""

import ctypes
import logger

user32 = ctypes.windll.user32
WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def find_workerw_hwnd() -> int:
    """Finds the Windows Desktop WorkerW handle."""
    progman = user32.FindWindowW("Progman", None)
    if progman:
        # Spawn WorkerW behind desktop icons
        result = ctypes.c_ulong()
        user32.SendMessageTimeoutW(progman, 0x052C, 0, 0, 0, 1000, ctypes.byref(result))

    workerw = 0

    def enum_cb(hwnd, _):
        nonlocal workerw
        shell_view = user32.FindWindowExW(hwnd, 0, "SHELLDLL_DefView", None)
        if shell_view:
            # The WorkerW behind SHELLDLL_DefView
            next_w = user32.FindWindowExW(0, hwnd, "WorkerW", None)
            workerw = next_w if next_w else hwnd
            return False
        return True

    user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    return workerw


def set_desktop_pin(tk_root, enable: bool) -> bool:
    """Attaches or detaches a Tkinter window to/from the Windows Desktop WorkerW."""
    try:
        hwnd = user32.GetParent(tk_root.winfo_id()) or tk_root.winfo_id()
        if enable:
            workerw = find_workerw_hwnd()
            if not workerw:
                logger.warn("WorkerW handle not found")
                return False
            tk_root.attributes("-topmost", False)
            user32.SetParent(hwnd, workerw)
            logger.info(f"Pinned HWND {hwnd} to WorkerW {workerw}")
            return True
        else:
            user32.SetParent(hwnd, 0)
            logger.info(f"Detached HWND {hwnd} from WorkerW")
            return True
    except Exception as e:
        logger.error(f"WorkerW pin error: {e}")
        return False
