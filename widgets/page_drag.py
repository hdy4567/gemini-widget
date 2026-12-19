"""
Takes a web page that is dragged onto the widget by its tab or window.

Browsers don't offer a tab or window as drag-and-drop data: they just move a window, so a DropTarget never hears
of it. This watches for browser windows being moved. When one is let go with the pointer on the widget, the move is
cancelled, exactly as Esc would do it: the window returns to its place and a tab that was pulled out goes
back into its old window. The page's address is reported as an ordinary DropEvent.

The Esc is posted to the dragged window only, never typed, so it can't end up in another program. The mouse hook
exists only while a browser window is being dragged close to the widget.
"""

import ctypes
import threading
import time
from ctypes import byref, c_int, c_long, c_uint, c_ulong, c_void_p
from ctypes import wintypes
from dataclasses import dataclass, field
from typing import Callable, Optional, Tuple

import browser_page
import logger
import win_shell
from drop_target import Dragged, DropEvent
from win_shell import kernel32, user32

EVENT_CAPTURE_START, EVENT_MOVE_START, EVENT_MOVE_END = 0x0008, 0x000A, 0x000B
WM_TIMER, WM_KEYDOWN, WM_KEYUP, WM_LBUTTONUP, VK_ESCAPE = 0x0113, 0x0100, 0x0101, 0x0202, 0x1B
TICK_MS = 15
NEAR = 160                  # logical pixels around the widget in which the page is read and the mouse button watched
GLIMPSE_SEC = 0.12          # a mouse hook must answer within 0.3 s: this long it may wait for the address
CANCEL_SEC = 0.15           # and this long for the window to let go
SETTLE_SEC = 0.05           # the browser's own part of going back
RESIZE_CURSORS = (32642, 32643, 32644, 32645)

Point = Tuple[int, int]


# ------------------------------------------------------------------ what the screen looks like
def pointer() -> Point:
    point = wintypes.POINT()
    user32.GetCursorPos(byref(point))
    return point.x, point.y


def inside(hwnd: int, point: Point, margin: int = 0) -> bool:
    r = wintypes.RECT()
    return bool(user32.GetWindowRect(hwnd, byref(r))) and (r.left - margin <= point[0] < r.right + margin
                                                          and r.top - margin <= point[1] < r.bottom + margin)


def reaches(widget: int, held: int, point: Point, margin: int = 0) -> bool:
    """Whether the widget is what lies under the window `held` and its popups, with nothing else in between.
    With a margin, a point that close to the widget counts as the nearest one on it."""
    r = wintypes.RECT()
    if not inside(widget, point, margin) or not user32.GetWindowRect(widget, byref(r)):
        return False
    point = max(r.left, min(point[0], r.right - 1)), max(r.top, min(point[1], r.bottom - 1))
    hwnd = user32.GetTopWindow(None)
    while hwnd:
        if hwnd == widget:
            return True
        if win_shell.owner_of_all(hwnd) != held and win_shell.covers(hwnd) and inside(hwnd, point):
            return False
        hwnd = user32.GetWindow(hwnd, 2)                  # GW_HWNDNEXT: the one behind
    return False


def place_of(hwnd: int) -> "Place":
    place = Place(placement=WINDOWPLACEMENT(length=ctypes.sizeof(WINDOWPLACEMENT)))
    user32.GetWindowRect(hwnd, byref(place.rect))
    user32.GetWindowPlacement(hwnd, byref(place.placement))
    return place


def restore(hwnd: int, place: "Place") -> None:
    """Puts a window back where it was, if it isn't there already."""
    now = place_of(hwnd)
    if not user32.IsWindow(hwnd) or bytes(now.rect) == bytes(place.rect):
        return
    if place.placement.showCmd == 3:                      # SW_SHOWMAXIMIZED
        place.placement.flags = 0x4                       # WPF_ASYNCWINDOWPLACEMENT: don't wait for the browser
        user32.SetWindowPlacement(hwnd, byref(place.placement))
    else:
        r = place.rect
        user32.SetWindowPos(hwnd, None, r.left, r.top, r.right - r.left, r.bottom - r.top, 0x4014)     # SWP_NOZORDER,
                                                          # SWP_NOACTIVATE, SWP_ASYNCWINDOWPOS


def button_down() -> bool:
    return any(user32.GetAsyncKeyState(button) & 0x8000 for button in (1, 2))      # either one may be the main button


def moving(hwnd: int) -> bool:
    """Whether the user is holding this window by its title bar, a tab or an edge."""
    info = GUITHREADINFO(cbSize=ctypes.sizeof(GUITHREADINFO))
    thread = user32.GetWindowThreadProcessId(hwnd, None)
    return bool(thread and user32.GetGUIThreadInfo(thread, byref(info)) and info.flags & 0x2)     # GUI_INMOVESIZE


def resizing() -> bool:
    """Windows reports pulling an edge as a move too; only the pointer's shape tells them apart."""
    info = CURSORINFO(cbSize=ctypes.sizeof(CURSORINFO))
    user32.GetCursorInfo(byref(info))
    return bool(info.hCursor) and info.hCursor in [user32.LoadCursorW(None, shape) for shape in RESIZE_CURSORS]


def send_back(hwnd: int) -> bool:
    """Cancels the move of a window and waits until it is over."""
    user32.PostMessageW(hwnd, WM_KEYDOWN, VK_ESCAPE, 0x00010001)
    user32.PostMessageW(hwnd, WM_KEYUP, VK_ESCAPE, 0xC0010001)
    end = time.perf_counter() + CANCEL_SEC
    while moving(hwnd):
        if time.perf_counter() > end:
            return False
        time.sleep(0.002)
    return True


# ------------------------------------------------------------------ reading the page
class Reading:
    """Reads the page of a window on a thread of its own."""

    def __init__(self, hwnd: int):
        self.page: Optional[Dragged] = None               # None until it is known
        self.glimpse = Dragged()                          # its address bar and title, known sooner
        self.seen = threading.Event()                     # either of them was looked at
        self._hwnd = hwnd
        self._thread = threading.Thread(target=self._run, name="page-address", daemon=True)
        self._thread.start()

    def _run(self):
        page = Dragged()
        browser_page.join()
        try:
            page = browser_page.read(self._hwnd, glimpse=self._on_glimpse)
        except OSError as e:
            logger.warn(f"Could not read the page of a browser window: {e}")
        finally:
            self.page = page
            self.seen.set()

    def _on_glimpse(self, page: Dragged):
        self.glimpse = page
        self.seen.set()

    @property
    def known(self) -> Dragged:
        return self.page or self.glimpse

    @property
    def nothing(self) -> bool:
        """The window turned out to show no page."""
        return self.page is not None and not self.known

    def result(self) -> Dragged:
        """Waits until the reading is over, so not for the thread with the hooks. A window that was sent back can
        still be read. A pulled out tab's window is gone then, and the glimpse has to do: the window the tab
        returned to shows the tab that was in front before, not this one."""
        self._thread.join(browser_page.PATIENCE + 1)
        return self.known


# ------------------------------------------------------------------ watching
class PageDrag:
    """Reports pages dragged over the window `hwnd` through notify(DropEvent), from threads of its own."""

    def __init__(self, hwnd: int, notify: Callable[[DropEvent], None]):
        self.hwnd = hwnd                                  # to be updated when Tk replaces the window
        self._notify = notify
        self._held = 0                                    # browser window in the user's hand
        self._pressed = 0                                 # browser window the mouse button went down on,
        self._place: Optional[Place] = None               # and where it was then
        self._reading: Optional[Reading] = None
        self._entered = self._dropped = False
        self._timer = 0
        self._mouse_hook = None
        self._on_event_thunk, self._on_mouse_thunk = WINEVENTPROC(self._on_event), HOOKPROC(self._on_mouse)
        self._thread_id = 0

    def start(self) -> None:
        threading.Thread(target=self._run, name="page-drag", daemon=True).start()

    def stop(self) -> None:
        user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)          # WM_QUIT

    def _run(self):
        self._thread_id = kernel32.GetCurrentThreadId()
        # The widgets run at low priority, but the mouse has to wait for this thread while it is hooked.
        kernel32.SetThreadPriority(kernel32.GetCurrentThread(), 15)       # THREAD_PRIORITY_TIME_CRITICAL
        hook = user32.SetWinEventHook(EVENT_CAPTURE_START, EVENT_MOVE_END, None, self._on_event_thunk, 0, 0,
                                      0x2)                                # WINEVENT_SKIPOWNPROCESS
        if not hook:
            logger.warn("Browser windows can't be watched; pages can still be dropped as links")
            return
        message = wintypes.MSG()
        while user32.GetMessageW(byref(message), None, 0, 0) > 0:
            if message.message == WM_TIMER:
                self._safely(self._tick)
            user32.DispatchMessageW(byref(message))
        self._release()
        user32.UnhookWinEvent(hook)

    @staticmethod
    def _safely(action: Callable, *args):
        """An exception in a callback would be lost, and with it the rest of the drag."""
        try:
            return action(*args)
        except Exception as e:
            logger.error(f"Watching a dragged page failed: {e!r}")

    def _on_event(self, hook, event, hwnd, object_id, child_id, thread, when):
        step = {EVENT_CAPTURE_START: self._press, EVENT_MOVE_START: self._begin, EVENT_MOVE_END: self._end}.get(event)
        if step and object_id == 0 and hwnd:              # the window itself, not something in it
            self._safely(step, hwnd)

    def _on_mouse(self, code, message, data):
        if code == 0 and message == WM_LBUTTONUP and self._held:
            self._safely(self._let_go)
        return user32.CallNextHookEx(None, code, message, data)

    # -------------------------------------------------------------- one drag
    def _press(self, hwnd: int):
        """Chrome moves a window with a single tab a little before Windows takes over, which reports another press.
        So the place to return to is the one the window had at the first press since the button went down."""
        if not self._pressed and browser_page.is_browser(hwnd):
            self._pressed, self._place = hwnd, place_of(hwnd)
            self._timer = self._timer or user32.SetTimer(None, 0, TICK_MS, None)

    def _begin(self, hwnd: int):
        if self._held:                                    # its end went unnoticed
            self._release()
        if browser_page.is_browser(hwnd):
            if hwnd != self._pressed:                     # a pulled out tab, in a window of its own
                self._pressed, self._place = hwnd, place_of(hwnd)
            self._held = hwnd
            self._timer = self._timer or user32.SetTimer(None, 0, TICK_MS, None)

    def _tick(self):
        if not self._held:
            return None if button_down() else self._release()
        if not moving(self._held):                        # its end went unnoticed, e.g. the browser was closed
            return self._release()
        point = pointer()
        near = (reaches(self.hwnd, self._held, point, round(NEAR * win_shell.screen_scale())) and not resizing())
        self._watch_button(near)
        if near and not self._reading:
            self._reading = Reading(self._held)
        over = near and inside(self.hwnd, point)
        if over and not self._entered and self._reading.known:
            self._entered = True
            self._notify(DropEvent("enter", self._reading.known, point, window=True))
        elif self._entered and not over:
            self._leave()

    def _watch_button(self, watch: bool):
        if watch and not self._mouse_hook:
            self._mouse_hook = user32.SetWindowsHookExW(14, self._on_mouse_thunk, kernel32.GetModuleHandleW(None), 0)
        elif not watch and self._mouse_hook:
            user32.UnhookWindowsHookEx(self._mouse_hook)
            self._mouse_hook = None

    def _let_go(self):
        """The button went up, but the browser doesn't know yet: the last moment to cancel the move."""
        held, point = self._held, pointer()
        if not reaches(self.hwnd, held, point) or resizing() or not moving(held):
            return
        reading = self._reading or Reading(held)
        reading.seen.wait(GLIMPSE_SEC)                    # a pulled out tab can't be read after it went back
        if reading.nothing:
            return                                        # an ordinary move of a window
        self._dropped = True
        if not send_back(held):
            logger.warn("The browser took long to cancel a move")
        threading.Thread(target=self._safely, args=(self._hand_over, reading, held, self._place, point),
                         name="page-drop", daemon=True).start()

    def _hand_over(self, reading: Reading, held: int, place: "Place", point: Point):
        time.sleep(SETTLE_SEC)
        restore(held, place)
        self._notify(DropEvent("drop", reading.result(), point, window=True))

    def _leave(self):
        if self._entered and not self._dropped:
            self._notify(DropEvent("leave", window=True))
        self._entered = False

    def _end(self, hwnd: int):
        if hwnd == self._held:
            self._release()

    def _release(self):
        self._leave()
        self._watch_button(False)
        if self._timer:
            user32.KillTimer(None, self._timer)
        self._held = self._pressed = self._timer = 0
        self._reading, self._dropped = None, False


class WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [("length", c_uint), ("flags", c_uint), ("showCmd", c_uint), ("minimized", wintypes.POINT),
                ("maximized", wintypes.POINT), ("normal", wintypes.RECT)]


@dataclass
class Place:
    placement: WINDOWPLACEMENT
    rect: wintypes.RECT = field(default_factory=wintypes.RECT)


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", c_ulong), ("flags", c_ulong), ("hwndActive", c_void_p), ("hwndFocus", c_void_p),
                ("hwndCapture", c_void_p), ("hwndMenuOwner", c_void_p), ("hwndMoveSize", c_void_p),
                ("hwndCaret", c_void_p), ("rcCaret", wintypes.RECT)]


class CURSORINFO(ctypes.Structure):
    _fields_ = [("cbSize", c_ulong), ("flags", c_ulong), ("hCursor", c_void_p), ("point", wintypes.POINT)]


WINEVENTPROC = ctypes.WINFUNCTYPE(None, c_void_p, c_ulong, c_void_p, c_long, c_long, c_ulong, c_ulong)
HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, c_int, ctypes.c_size_t, ctypes.c_ssize_t)

user32.GetCursorPos.argtypes = user32.GetCursorInfo.argtypes = [c_void_p]
user32.GetWindowRect.argtypes = [c_void_p, c_void_p]
user32.GetTopWindow.argtypes = [c_void_p]
user32.GetTopWindow.restype = c_void_p
user32.GetGUIThreadInfo.argtypes = [c_ulong, c_void_p]
user32.LoadCursorW.argtypes = [c_void_p, c_void_p]
user32.LoadCursorW.restype = c_void_p
user32.PostMessageW.argtypes = [c_void_p, c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
user32.PostThreadMessageW.argtypes = [c_ulong, c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
user32.GetMessageW.argtypes = [c_void_p, c_void_p, c_uint, c_uint]
user32.DispatchMessageW.argtypes = [c_void_p]
user32.SetTimer.argtypes = [c_void_p, ctypes.c_size_t, c_uint, c_void_p]
user32.SetTimer.restype = ctypes.c_size_t
user32.KillTimer.argtypes = [c_void_p, ctypes.c_size_t]
user32.GetWindowPlacement.argtypes = user32.SetWindowPlacement.argtypes = [c_void_p, c_void_p]
user32.SetWinEventHook.argtypes = [c_uint, c_uint, c_void_p, WINEVENTPROC, c_ulong, c_ulong, c_uint]
user32.SetWinEventHook.restype = c_void_p
user32.UnhookWinEvent.argtypes = user32.UnhookWindowsHookEx.argtypes = [c_void_p]
user32.SetWindowsHookExW.argtypes = [c_int, HOOKPROC, c_void_p, c_ulong]
user32.SetWindowsHookExW.restype = c_void_p
user32.CallNextHookEx.argtypes = [c_void_p, c_int, ctypes.c_size_t, ctypes.c_ssize_t]
user32.CallNextHookEx.restype = ctypes.c_ssize_t
kernel32.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
kernel32.GetModuleHandleW.restype = c_void_p
kernel32.GetCurrentThread.restype = c_void_p
kernel32.SetThreadPriority.argtypes = [c_void_p, c_int]
