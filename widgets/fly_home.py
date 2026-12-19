"""
Shows a dropped icon going back to where it came from.

The dropped file itself never moves; this is only a picture of its icon: from the drop point to the
orca's nose, then in an arc to its place on the desktop. It is drawn in a click-through window above
everything else on a thread of its own, in step with the screen's refresh.
"""

import ctypes
import math
import threading
import time
from ctypes import POINTER, byref, c_long, c_ubyte, c_uint, c_ulong, c_void_p
from ctypes import wintypes
from dataclasses import dataclass
from typing import List, Optional, Tuple

from PIL import Image

import logger
from win_shell import bitmap_header, gdi32, user32

TO_NOSE = 0.16          # seconds from the drop to the nose
STAGGER = 0.07          # seconds between two icons dropped together
FADE = 0.25             # last part of the way home, where the picture melts into the real icon

Point = Tuple[float, float]


@dataclass(frozen=True)
class Passenger:
    image: Image.Image
    start: Point        # where it was dropped, screen pixels like all points here
    nose: Point
    home: Point


def flight(p: Passenger, t: float) -> Optional[Tuple[float, float, float]]:
    """(x, y, opacity) t seconds after the drop, None once it is home."""
    if t < TO_NOSE:
        f = (max(0.0, t) / TO_NOSE) ** 2
        return p.start[0] + (p.nose[0] - p.start[0]) * f, p.start[1] + (p.nose[1] - p.start[1]) * f, 1.0
    distance = math.dist(p.nose, p.home)
    f = (t - TO_NOSE) / min(0.85, 0.45 + distance / 4500)
    if f >= 1:
        return None
    ease = f * f * (3 - 2 * f)
    lift = min(170.0, 50 + distance * 0.16) * 4 * f * (1 - f)
    return (p.nose[0] + (p.home[0] - p.nose[0]) * ease, p.nose[1] + (p.home[1] - p.nose[1]) * ease - lift,
            min(1.0, (1 - f) / FADE))


# ------------------------------------------------------------------ the picture
class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("op", c_ubyte), ("flags", c_ubyte), ("alpha", c_ubyte), ("format", c_ubyte)]


EX_STYLE = 0x80000 | 0x20 | 0x80 | 0x8 | 0x8000000      # layered, click-through, no taskbar button, topmost, no focus


class _Picture:
    """A borderless window that shows one image with real transparency."""

    def __init__(self, image: Image.Image):
        self.w, self.h = image.size
        self._hwnd = user32.CreateWindowExW(EX_STYLE, "Static", None, 0x80000000, 0, 0, self.w, self.h,
                                            None, None, None, None)
        screen = user32.GetDC(None)
        bits = c_void_p()
        self._dc = gdi32.CreateCompatibleDC(screen)
        self._bitmap = gdi32.CreateDIBSection(screen, byref(bitmap_header(self.w, self.h)), 0, byref(bits), None, 0)
        user32.ReleaseDC(None, screen)
        if not (self._hwnd and bits):
            self.close()
            raise OSError("cannot create the picture window")
        pixels = image.convert("RGBa").tobytes("raw", "BGRa")
        ctypes.memmove(bits, pixels, len(pixels))
        self._previous = gdi32.SelectObject(self._dc, self._bitmap)
        self._shown = False

    def show(self, x: float, y: float, opacity: float):
        """Centres the image on a screen pixel."""
        user32.UpdateLayeredWindow(
            self._hwnd, None, byref(wintypes.POINT(round(x - self.w / 2), round(y - self.h / 2))),
            byref(wintypes.SIZE(self.w, self.h)), self._dc, byref(wintypes.POINT(0, 0)), 0,
            byref(BLENDFUNCTION(0, 0, round(255 * opacity), 1)), 2)
        if not self._shown:
            user32.ShowWindow(self._hwnd, 8)              # SW_SHOWNA
            self._shown = True

    def close(self):
        if getattr(self, "_previous", None):
            gdi32.SelectObject(self._dc, self._previous)
        gdi32.DeleteObject(self._bitmap)
        gdi32.DeleteDC(self._dc)
        user32.DestroyWindow(self._hwnd)


def _run(passengers: List[Passenger]):
    pictures = []
    try:
        for p in passengers:
            pictures.append(_Picture(p.image))
        flying, start, message = set(range(len(passengers))), time.perf_counter(), wintypes.MSG()
        while flying:
            now = time.perf_counter() - start
            for i in sorted(flying):
                place = flight(passengers[i], now - i * STAGGER)
                if place is None:
                    flying.discard(i)
                    place = (*passengers[i].home, 0.0)
                pictures[i].show(*place)
            while user32.PeekMessageW(byref(message), None, 0, 0, 1):
                user32.DispatchMessageW(byref(message))
            if ctypes.windll.dwmapi.DwmFlush() != 0:      # waits for the next screen refresh
                time.sleep(0.01)
    except OSError as e:
        logger.warn(f"Fly-home picture failed: {e}")
    finally:
        for picture in pictures:
            picture.close()


def fly(passengers: List[Passenger]) -> threading.Thread:
    """Sends the icons home, one shortly after the other. Returns at once."""
    thread = threading.Thread(target=_run, args=(list(passengers),), name="fly-home", daemon=True)
    thread.start()
    return thread


user32.ReleaseDC.argtypes = [c_void_p, c_void_p]
user32.UpdateLayeredWindow.argtypes = [c_void_p, c_void_p, c_void_p, c_void_p, c_void_p, c_void_p, c_ulong, c_void_p,
                                       c_ulong]
user32.PeekMessageW.argtypes = [c_void_p, c_void_p, c_uint, c_uint, c_uint]
user32.DispatchMessageW.argtypes = [c_void_p]
gdi32.CreateCompatibleDC.restype = c_void_p
gdi32.CreateCompatibleDC.argtypes = [c_void_p]
gdi32.CreateDIBSection.restype = c_void_p
gdi32.CreateDIBSection.argtypes = [c_void_p, c_void_p, c_uint, POINTER(c_void_p), c_void_p, c_ulong]
gdi32.SelectObject.restype = c_void_p
gdi32.SelectObject.argtypes = [c_void_p, c_void_p]
gdi32.DeleteDC.argtypes = [c_void_p]
ctypes.windll.dwmapi.DwmFlush.restype = c_long
