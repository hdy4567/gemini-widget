"""
Reads the address and title of the page a browser window shows.

Chrome, Edge, Whale and their relatives describe their windows to Windows UI Automation, the interface screen
readers use: the page is a "document" element whose value is the full address. The address bar is only the
second source, because it leaves out "https://" and shows whatever the user is typing. Nothing is sent to the
page or the browser, and no extension is needed.
"""

import ctypes
import re
import time
from ctypes import byref, c_int, c_void_p
from typing import Callable, Iterator, Optional
from urllib.parse import unquote

from drop_target import Dragged
from win_shell import GUID, VARIANT, Com, check, create, ole32, process_name, user32, window_class, window_title

BROWSERS = {"chrome.exe", "msedge.exe", "whale.exe", "brave.exe", "vivaldi.exe", "opera.exe", "chromium.exe"}
WINDOW_CLASS = "Chrome_WidgetWin_1"
PATIENCE = 1.2              # seconds; a browser describes its pages only after it was asked for the first time

CLSID_CUIAutomation = GUID("{FF48DBA4-60EF-4201-AA87-54103EEF594E}")
IID_IUIAutomation = GUID("{30CBE57D-D9D0-452A-AB13-7AC5AC4825EE}")
CONTROL_TYPE, NAME, CLASS_NAME, VALUE = 30003, 30005, 30012, 30045      # UI Automation property ids
DOCUMENT = 50030                                                        # control type id
ADDRESS_BAR = "OmniboxViewViews"
VT_I4, VT_BSTR = 3, 8
DESCENDANTS = 4

PAGE = re.compile(r"(https?|file)://", re.IGNORECASE)
SHOWN = re.compile(r"(https?://)?(localhost|[^\s/:@]+\.[^\s/:@]+)(:\d+)?([/?#]\S*)?$", re.IGNORECASE)
LOCAL = re.compile(r"(localhost|[\d.]+)([:/?#]|$)|[^/?#]+:\d", re.IGNORECASE)       # seldom has a certificate
WINDOW_NAME = re.compile(r" [-–—] (Google Chrome|Chrome|Chromium|Microsoft\W*Edge|Whale|Brave|Opera|Vivaldi)"
                         r"( [-–—] [^-–—]*)?$")

oleaut32 = ctypes.WinDLL("oleaut32")
oleaut32.SysAllocString.restype = c_void_p
oleaut32.SysAllocString.argtypes = [ctypes.c_wchar_p]
oleaut32.SysFreeString.argtypes = [c_void_p]


def is_browser(hwnd: int) -> bool:
    return window_class(hwnd) == WINDOW_CLASS and process_name(hwnd) in BROWSERS


def _plain(address: str) -> str:
    """An address the way the address bar shows it."""
    return unquote(re.sub(r"^(https?://(www\.)?|file:///)", "", address.strip(), flags=re.IGNORECASE)).rstrip("/").lower()


def same_address(url: str, shown: str) -> bool:
    return _plain(url) == _plain(re.sub(r"^www\.", "", shown.strip(), flags=re.IGNORECASE))


def address_of(shown: str) -> str:
    """Web address for the text of the address bar, "" if it isn't one."""
    shown = shown.strip()
    if not SHOWN.match(shown):
        return ""
    return shown if PAGE.match(shown) else ("http://" if LOCAL.match(shown) else "https://") + shown


class _Automation:
    def __init__(self):
        self._uia = create(CLSID_CUIAutomation, IID_IUIAutomation)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._uia.release()

    def window(self, hwnd: int) -> Optional[Com]:
        out = c_void_p()
        return Com(out) if self._uia.slot(6, (c_void_p, c_void_p), hwnd, byref(out)) >= 0 and out else None

    def _where(self, prop: int, value) -> Com:
        text = oleaut32.SysAllocString(value) if isinstance(value, str) else None
        variant = VARIANT(vt=VT_BSTR, value=text) if text else VARIANT(vt=VT_I4, value=value)
        out = c_void_p()
        try:
            check(self._uia.slot(23, (c_int, VARIANT, c_void_p), prop, variant, byref(out)), "CreatePropertyCondition")
        finally:
            oleaut32.SysFreeString(text)
        return Com(out)

    def first(self, root: Com, prop: int, value) -> Optional[Com]:
        with self._where(prop, value) as condition:
            out = c_void_p()
            found = root.slot(5, (c_int, c_void_p, c_void_p), DESCENDANTS, condition.ptr, byref(out)) >= 0 and out
            return Com(out) if found else None

    def every(self, root: Com, prop: int, value) -> Iterator[Com]:
        with self._where(prop, value) as condition:
            out, count = c_void_p(), c_int()
            if root.slot(6, (c_int, c_void_p, c_void_p), DESCENDANTS, condition.ptr, byref(out)) < 0 or not out:
                return
        with Com(out) as found:
            found.slot(3, (c_void_p,), byref(count))
            for index in range(count.value):
                item = c_void_p()
                if found.slot(4, (c_int, c_void_p), index, byref(item)) >= 0 and item:
                    with Com(item) as element:
                        yield element


def _text(element: Com, prop: int) -> str:
    value = VARIANT()
    if element.slot(10, (c_int, c_void_p), prop, byref(value)) < 0 or value.vt != VT_BSTR or not value.value:
        return ""
    try:
        return ctypes.wstring_at(value.value)
    finally:
        oleaut32.SysFreeString(value.value)


def _document(element: Com) -> Dragged:
    return Dragged(url=_text(element, VALUE).strip(), title=_text(element, NAME).strip())


def _look(uia: _Automation, hwnd: int):
    """(page, text of the address bar). The page is empty while the browser hasn't described it yet."""
    window = uia.window(hwnd)
    if not window:
        return Dragged(), ""
    with window:
        bar = uia.first(window, CLASS_NAME, ADDRESS_BAR)
        shown = ""
        if bar:
            with bar:
                shown = _text(bar, VALUE)
        document = uia.first(window, CONTROL_TYPE, DOCUMENT)
        if not document:
            return Dragged(), shown
        with document:
            page = _document(document)
        if not bar or same_address(page.url, shown):
            return page, shown
        # A side panel, developer tools or the other half of a split view came first.
        pages = [_document(element) for element in uia.every(window, CONTROL_TYPE, DOCUMENT)]
        pages = [p for p in pages if PAGE.match(p.url)]
        return next((p for p in pages if same_address(p.url, shown)), pages[0] if pages else page), shown


def read(hwnd: int, patience: float = PATIENCE, glimpse: Optional[Callable[[Dragged], None]] = None) -> Dragged:
    """The page shown by a browser window; empty when it shows none (a new tab, the settings).
    Takes up to `patience` seconds: call it on a thread that may wait, after join(). What the address bar and the
    title bar say is known sooner and goes to `glimpse`, once, before the rest."""
    end = time.monotonic() + patience
    with _Automation() as uia:
        while True:
            page, shown = _look(uia, hwnd)
            if glimpse:
                address = address_of(shown)
                glimpse(Dragged(url=address, title=WINDOW_NAME.sub("", window_title(hwnd))) if address else Dragged())
                glimpse = None
            if not user32.IsWindow(hwnd):                 # a tab that was put back
                return Dragged()
            if PAGE.match(page.url):
                return page
            if page.url and not address_of(shown):        # the browser's own page
                return Dragged()
            if page.url or time.monotonic() > end:        # an error page, or no description: what the bar says
                return Dragged(url=address_of(shown), title=page.title)
            time.sleep(0.05)


def join() -> None:
    """Prepares this thread for read()."""
    ole32.CoInitializeEx(None, 0x0)                       # multithreaded, as UI Automation wants its callers
