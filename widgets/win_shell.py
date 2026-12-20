"""
Windows shell helpers over raw COM (ctypes only, no pywin32/comtypes needed).

- read_shortcut(path)          where a .lnk points
- icon(path, size)             the icon Explorer shows for a path (PIL RGBA)
- desktop_icon_centers(paths)  where those items sit on the desktop, in screen pixels
- animations_enabled()         the user's "show animations in Windows" setting
- screen_scale()
- app_window, top_window, owner_of_all, raise_window, set_passive, yield_focus, forget_use, borrowed_focus
- process_id, process_name, window_class, window_title, covers, lift
- start(path)                  opens it like a double click does

The first three use COM: call com_init() once on every thread that uses them.
"""

import contextlib
import ctypes
import os
from ctypes import POINTER, byref, c_int, c_long, c_longlong, c_ubyte, c_uint, c_ulong, c_ushort, c_void_p, c_wchar_p
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, Optional, Tuple

from PIL import Image

ole32 = ctypes.WinDLL("ole32")
shell32 = ctypes.WinDLL("shell32")
user32 = ctypes.WinDLL("user32")
gdi32 = ctypes.WinDLL("gdi32")
kernel32 = ctypes.WinDLL("kernel32")
dwmapi = ctypes.WinDLL("dwmapi")


class GUID(ctypes.Structure):
    _fields_ = [("d1", c_ulong), ("d2", c_ushort), ("d3", c_ushort), ("d4", c_ubyte * 8)]

    def __init__(self, text: str = ""):
        super().__init__()
        if text:
            ole32.CLSIDFromString(c_wchar_p(text), byref(self))

    def __eq__(self, other):
        return bytes(self) == bytes(other)

    __hash__ = None


IID_IUnknown = GUID("{00000000-0000-0000-C000-000000000046}")
CLSCTX_INPROC = 0x1
CLSCTX_ALL = 0x17


class ComError(OSError):
    pass


def check(hr: int, what: str) -> int:
    if hr < 0:
        raise ComError(f"{what} failed (0x{hr & 0xFFFFFFFF:08X})")
    return hr


def com_init() -> None:
    """Joins this thread to a single-threaded apartment. Safe to call more than once."""
    ole32.CoInitializeEx(None, 0x2)


class Com:
    """Owned COM pointer. slot(index, types, *args) calls the method at that vtable index."""

    def __init__(self, ptr):
        self.ptr = ptr if isinstance(ptr, c_void_p) else c_void_p(ptr)

    def __bool__(self):
        return bool(self.ptr)

    def slot(self, index: int, types: tuple, *args) -> int:
        vtable = ctypes.cast(self.ptr, POINTER(POINTER(c_void_p)))[0]
        return ctypes.WINFUNCTYPE(c_long, c_void_p, *types)(vtable[index])(self.ptr, *args)

    def query(self, iid: GUID) -> "Com":
        out = c_void_p()
        check(self.slot(0, (c_void_p, POINTER(c_void_p)), byref(iid), byref(out)), "QueryInterface")
        return Com(out)

    def release(self):
        if self.ptr:
            self.slot(2, ())
            self.ptr = c_void_p()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()


def create(clsid: GUID, iid: GUID, ctx: int = CLSCTX_INPROC) -> Com:
    out = c_void_p()
    check(ole32.CoCreateInstance(byref(clsid), None, c_ulong(ctx), byref(iid), byref(out)), "CoCreateInstance")
    return Com(out)


# ------------------------------------------------------------------ shortcuts
CLSID_ShellLink = GUID("{00021401-0000-0000-C000-000000000046}")
IID_IShellLinkW = GUID("{000214F9-0000-0000-C000-000000000046}")
IID_IPersistFile = GUID("{0000010B-0000-0000-C000-000000000046}")
SLGP_RAWPATH = 0x4
SIGDN_DESKTOPABSOLUTEPARSING = 0x80028000


@dataclass(frozen=True)
class Shortcut:
    target: str          # "" when the shortcut points at something that is not a file or folder
    arguments: str = ""
    shell_name: str = ""  # parsing name of such a target, e.g. a Store or web app


def read_shortcut(path: str) -> Shortcut:
    """Reads a .lnk without resolving it, so a missing target is reported instead of searched for."""
    with create(CLSID_ShellLink, IID_IShellLinkW) as link:
        with link.query(IID_IPersistFile) as persist:
            check(persist.slot(5, (c_wchar_p, c_ulong), path, 0), "IPersistFile.Load")
        buf = ctypes.create_unicode_buffer(32768)
        link.slot(3, (c_wchar_p, c_int, c_void_p, c_ulong), buf, len(buf), None, SLGP_RAWPATH)
        target = os.path.expandvars(buf.value)
        link.slot(10, (c_wchar_p, c_int), buf, len(buf))
        arguments = buf.value
        shell_name = ""
        if not target:
            pidl = c_void_p()
            if link.slot(4, (POINTER(c_void_p),), byref(pidl)) == 0 and pidl:
                name = c_wchar_p()
                if shell32.SHGetNameFromIDList(pidl, c_int(SIGDN_DESKTOPABSOLUTEPARSING - (1 << 32)), byref(name)) == 0:
                    shell_name = name.value or ""
                    ole32.CoTaskMemFree(name)
                ole32.CoTaskMemFree(pidl)
        return Shortcut(target, arguments, shell_name)


# ------------------------------------------------------------------ icons
IID_IShellItemImageFactory = GUID("{BCC18B79-BA16-442F-80C4-8A59C30C463B}")
SIIGBF_ICONONLY = 0x4     # never a thumbnail: that could download a cloud-only OneDrive file


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", c_ulong), ("biWidth", c_long), ("biHeight", c_long), ("biPlanes", c_ushort),
                ("biBitCount", c_ushort), ("biCompression", c_ulong), ("biSizeImage", c_ulong),
                ("biXPelsPerMeter", c_long), ("biYPelsPerMeter", c_long), ("biClrUsed", c_ulong),
                ("biClrImportant", c_ulong)]


def bitmap_header(width: int, height: int) -> BITMAPINFOHEADER:
    """32-bit top-down DIB header."""
    return BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=width, biHeight=-height,
                            biPlanes=1, biBitCount=32)


def icon(path: str, size: int) -> Optional[Image.Image]:
    """The icon Explorer shows for `path`, or None."""
    factory = c_void_p()
    if shell32.SHCreateItemFromParsingName(c_wchar_p(path), None, byref(IID_IShellItemImageFactory),
                                           byref(factory)) < 0:
        return None
    hbmp = c_void_p()
    with Com(factory) as item:
        packed = size | (size << 32)          # SIZE {cx, cy} passed by value
        if item.slot(3, (c_longlong, c_int, POINTER(c_void_p)), packed, SIIGBF_ICONONLY, byref(hbmp)) < 0:
            return None
    try:
        header = bitmap_header(size, size)
        pixels = ctypes.create_string_buffer(size * size * 4)
        hdc = user32.GetDC(None)
        try:
            lines = gdi32.GetDIBits(c_void_p(hdc), hbmp, 0, size, pixels, byref(header), 0)
        finally:
            user32.ReleaseDC(None, c_void_p(hdc))
        if lines != size:
            return None
        return Image.frombuffer("RGBa", (size, size), pixels.raw, "raw", "BGRa", 0, 1).convert("RGBA")
    finally:
        gdi32.DeleteObject(hbmp)


# ------------------------------------------------------------------ desktop icon positions
CLSID_ShellWindows = GUID("{9BA05972-F6A8-11CF-A442-00A0C90A8F39}")
IID_IShellWindows = GUID("{85CB6900-4D95-11CF-960C-0080C7F4EE85}")
IID_IServiceProvider = GUID("{6D5140C1-7436-11CE-8034-00AA006009FA}")
SID_STopLevelBrowser = GUID("{4C96BE40-915C-11CF-99D3-00AA004AE837}")
IID_IShellBrowser = GUID("{000214E2-0000-0000-C000-000000000046}")
IID_IFolderView2 = GUID("{1AF3A467-214F-4298-908E-06B03E0B39F9}")
SHGDN_FORPARSING = 0x8000


class VARIANT(ctypes.Structure):
    _fields_ = [("vt", c_ushort), ("r1", c_ushort), ("r2", c_ushort), ("r3", c_ushort),
                ("value", c_longlong), ("pad", c_longlong)]


def _desktop_view() -> Com:
    """IFolderView2 of the desktop that Explorer is showing."""
    with create(CLSID_ShellWindows, IID_IShellWindows, CLSCTX_ALL) as windows:
        where, root = VARIANT(vt=3, value=0), VARIANT()           # VT_I4 CSIDL_DESKTOP, VT_EMPTY
        hwnd, dispatch = c_long(), c_void_p()
        hr = windows.slot(15, (POINTER(VARIANT), POINTER(VARIANT), c_int, POINTER(c_long), c_int, POINTER(c_void_p)),
                          byref(where), byref(root), 8, byref(hwnd), 1, byref(dispatch))
        if hr != 0 or not dispatch:
            raise ComError("no desktop window")
    with Com(dispatch) as disp, disp.query(IID_IServiceProvider) as services:
        browser = c_void_p()
        check(services.slot(3, (c_void_p, c_void_p, POINTER(c_void_p)), byref(SID_STopLevelBrowser),
                            byref(IID_IShellBrowser), byref(browser)), "QueryService")
    with Com(browser) as shell_browser:
        view = c_void_p()
        check(shell_browser.slot(15, (POINTER(c_void_p),), byref(view)), "QueryActiveShellView")
    with Com(view) as shell_view:
        return shell_view.query(IID_IFolderView2)


def _desktop_list_window() -> int:
    """The list window that holds the desktop icons; their positions are relative to it."""
    found = []

    @ctypes.WINFUNCTYPE(c_int, c_void_p, c_void_p)
    def visit(hwnd, _):
        view = user32.FindWindowExW(c_void_p(hwnd), None, "SHELLDLL_DefView", None)
        if view:
            found.append(user32.FindWindowExW(c_void_p(view), None, "SysListView32", None))
        return not found

    user32.EnumWindows(visit, None)
    return found[0] if found else 0


def desktop_icon_centers(paths: Optional[Iterable[str]] = None) -> Dict[str, Tuple[int, int]]:
    """{path: (x, y)} screen-pixel centres of desktop icons; only `paths` when given (compared without case)."""
    wanted = None if paths is None else {os.path.normcase(p): p for p in paths}
    centers: Dict[str, Tuple[int, int]] = {}
    list_window = _desktop_list_window()
    desktop = c_void_p()
    if not list_window or shell32.SHGetDesktopFolder(byref(desktop)) < 0:
        return centers
    with Com(desktop) as folder, _desktop_view() as view:
        count, mode, size = c_int(), c_int(), c_int(48)
        check(view.slot(7, (c_uint, POINTER(c_int)), 0x2, byref(count)), "ItemCount")    # SVGIO_ALLVIEW
        view.slot(36, (POINTER(c_int), POINTER(c_int)), byref(mode), byref(size))        # GetViewModeAndIconSize
        scale = screen_scale()
        half, gap = round(size.value * scale / 2), round(3.2 * scale)     # the icon is drawn this far below its position
        for index in range(count.value):
            pidl = c_void_p()
            if view.slot(6, (c_int, POINTER(c_void_p)), index, byref(pidl)) < 0:
                continue
            try:
                strret = ctypes.create_string_buffer(272)
                if folder.slot(11, (c_void_p, c_ulong, c_void_p), pidl, SHGDN_FORPARSING, strret) < 0:
                    continue
                name = ctypes.create_unicode_buffer(1024)
                if ctypes.windll.shlwapi.StrRetToBufW(strret, pidl, name, 1024) < 0:
                    continue
                key = os.path.normcase(name.value)
                if wanted is not None and key not in wanted:
                    continue
                pos = wintypes.POINT()
                if view.slot(11, (c_void_p, POINTER(wintypes.POINT)), pidl, byref(pos)) < 0:
                    continue
                user32.ClientToScreen(c_void_p(list_window), byref(pos))
                centers[wanted[key] if wanted is not None else name.value] = (
                    pos.x + half, pos.y + gap + half)
            finally:
                ole32.CoTaskMemFree(pidl)
    return centers


def animations_enabled() -> bool:
    value = c_int(1)
    user32.SystemParametersInfoW(0x1042, 0, byref(value), 0)      # SPI_GETCLIENTAREAANIMATION
    return bool(value.value)


def work_bottom() -> int:
    """Lowest pixel of the main screen that the taskbar leaves free."""
    area = wintypes.RECT()
    user32.SystemParametersInfoW(0x30, 0, byref(area), 0)         # SPI_GETWORKAREA
    return area.bottom


def screen_scale() -> float:
    """1.5 on a screen set to 150 %. Always 1.0 in a process that isn't DPI aware."""
    return user32.GetDpiForSystem() / 96


# ------------------------------------------------------------------ windows
def process_id(hwnd: int) -> int:
    pid = c_ulong()
    user32.GetWindowThreadProcessId(hwnd, byref(pid))
    return pid.value


def process_name(hwnd: int) -> str:
    process = kernel32.OpenProcess(0x1000, False, process_id(hwnd))       # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        return ""
    try:
        buf, size = ctypes.create_unicode_buffer(1024), c_ulong(1024)
        kernel32.QueryFullProcessImageNameW(process, 0, buf, byref(size))
        return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(process)


def app_window(exe_name: str, visible: bool = False) -> int:
    """Main window of an Electron app by its program name ("orca.exe"), or 0."""
    hwnd = user32.FindWindowExW(None, None, "Chrome_WidgetWin_1", None)
    while hwnd:
        if (not visible or user32.IsWindowVisible(hwnd)) and process_name(hwnd) == exe_name:
            return hwnd
        hwnd = user32.FindWindowExW(None, hwnd, "Chrome_WidgetWin_1", None)
    return 0


def window_class(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, len(buf))
    return buf.value


def window_title(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(1024)
    user32.GetWindowTextW(hwnd, buf, len(buf))
    return buf.value


def covers(hwnd: int) -> bool:
    """Whether a window hides what is behind it: not when it is hidden, minimized, on another virtual desktop or
    only a picture that lets clicks through."""
    if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd) or user32.GetWindowLongW(hwnd, -20) & 0x20:
        return False                                              # GWL_EXSTYLE, WS_EX_TRANSPARENT
    cloaked = c_int()
    dwmapi.DwmGetWindowAttribute(hwnd, 14, byref(cloaked), 4)     # DWMWA_CLOAKED
    return not cloaked.value


def lift(hwnd: int) -> Callable[[], None]:
    """Shows a window above all others without making it the active one. The returned function puts it back."""
    def put(where):
        user32.SetWindowPos(hwnd, where, 0, 0, 0, 0, 0x213)       # SWP_NOOWNERZORDER: a pinned widget would bring the
                                                                  # desktop along, in front of all windows

    def topmost(window):
        return bool(user32.GetWindowLongW(window, -20) & 0x8)             # WS_EX_TOPMOST

    if topmost(hwnd):
        return lambda: None
    above = user32.GetWindow(hwnd, 3)                             # GW_HWNDPREV: the window just in front of it
    put(-1)                                                       # HWND_TOPMOST

    def lower():
        put(-2)                                                   # HWND_NOTOPMOST: in front of the ordinary windows
        owner = user32.GetWindow(hwnd, 4)                         # GW_OWNER: the desktop, when pinned to it. Then the
        behind = user32.GetWindow(owner, 3) if owner else above   # place is right in front of that, whatever has moved
        if behind and behind != hwnd and user32.IsWindow(behind) and not topmost(behind):
            put(behind)
    return lower


def top_window(hwnd: int) -> int:
    """Outermost window that contains `hwnd`."""
    return user32.GetAncestor(hwnd, 2)                            # GA_ROOT


def owner_of_all(hwnd: int) -> int:
    """The window a popup belongs to, also through other popups; an ordinary window is its own."""
    return user32.GetAncestor(hwnd, 3)                            # GA_ROOTOWNER


def raise_window(hwnd: int) -> None:
    """Brings a window to the front. Windows allows it right after the user clicked in this process."""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)                                # SW_RESTORE
    user32.SetForegroundWindow(hwnd)


def set_passive(hwnd: int, passive: bool) -> None:
    """A passive window still takes clicks, but they neither raise it nor take the keyboard from the window in use."""
    style = user32.GetWindowLongW(hwnd, -20)                      # GWL_EXSTYLE; the bit is WS_EX_NOACTIVATE
    user32.SetWindowLongW(hwnd, -20, style | 0x8000000 if passive else style & ~0x8000000)


def yield_focus(hwnd: int) -> None:
    """Makes the desktop the active window again in place of `hwnd`, a window pinned to it, i.e. owned by it.
    Windows remembers the owned window used last, even while another program is in use. If that isn't the desktop
    itself, the next Win+D focuses the remembered window, and the Win+D after it doesn't bring the user's windows
    back."""
    owner = user32.GetWindow(hwnd, 4)                             # GW_OWNER; both windows share one input queue
    if owner and user32.GetActiveWindow() == hwnd:                # active in that queue, not always on the screen
        user32.SetActiveWindow(owner)


def forget_use(hwnd: int) -> None:
    """The other way for a window that needs the focus: it stays in use, but the desktop doesn't remember it."""
    desktop = user32.GetWindow(hwnd, 4)                           # GW_OWNER
    if not desktop or user32.GetLastActivePopup(desktop) != hwnd:
        return
    active, focus = user32.GetActiveWindow(), user32.GetFocus()
    # an invisible window is remembered instead, until it is destroyed: the desktop itself never takes the focus
    other = user32.CreateWindowExW(0x80, "Static", None, 0x80000000, 0, 0, 0, 0, desktop, None, None, None)
    user32.SetActiveWindow(other)
    if active:
        user32.SetWindowLongPtrW(hwnd, -8, None)                  # GWLP_HWNDPARENT: while it has no owner, becoming
        user32.SetActiveWindow(active)                            # active isn't remembered
        if focus:
            user32.SetFocus(focus)
        user32.SetWindowLongPtrW(hwnd, -8, desktop)
    user32.DestroyWindow(other)


@contextlib.contextmanager
def borrowed_focus():
    """Around a popup menu: without the focus it would stay open on a click elsewhere, and keys such as Esc would go
    to the window in use. An invisible window takes the focus, so no other window changes its place, and returns it."""
    before = user32.GetForegroundWindow()
    host = user32.CreateWindowExW(0x80, "Static", None, 0x80000000, 0, 0, 0, 0, None, None, None, None)
    user32.SetForegroundWindow(host)
    try:
        yield
    finally:
        if before and user32.GetForegroundWindow() == host:       # otherwise another window was clicked meanwhile
            user32.SetForegroundWindow(before)
        user32.DestroyWindow(host)


def start(path: str) -> None:
    """Opens a program, file, folder or address like a double click does. OSError if it can't be opened."""
    process = kernel32.GetCurrentProcess()
    own = kernel32.GetPriorityClass(process)
    kernel32.SetPriorityClass(process, 0x20)                      # NORMAL: the opened program would inherit the low
    try:                                                          # priority that launch_widgets.py gives the widgets
        os.startfile(path)
    finally:
        kernel32.SetPriorityClass(process, own)


# SHGetNameFromIDList / CoTaskMemFree take pointers: declare them so 64-bit values are not cut short.
shell32.SHGetNameFromIDList.argtypes = [c_void_p, c_int, POINTER(c_wchar_p)]
shell32.SHGetNameFromIDList.restype = c_long
shell32.SHCreateItemFromParsingName.restype = c_long
shell32.SHGetDesktopFolder.restype = c_long
ole32.CoTaskMemFree.argtypes = [c_void_p]
ole32.CoTaskMemFree.restype = None
ole32.CoCreateInstance.restype = c_long
user32.GetDC.restype = c_void_p
user32.FindWindowExW.argtypes = [c_void_p, c_void_p, c_wchar_p, c_wchar_p]
user32.FindWindowExW.restype = c_void_p
gdi32.GetDIBits.argtypes = [c_void_p, c_void_p, c_uint, c_uint, c_void_p, c_void_p, c_uint]
gdi32.DeleteObject.argtypes = [c_void_p]
user32.GetWindowThreadProcessId.argtypes = [c_void_p, c_void_p]
user32.IsWindowVisible.argtypes = user32.IsIconic.argtypes = user32.SetForegroundWindow.argtypes = [c_void_p]
user32.IsWindow.argtypes = [c_void_p]
user32.GetClassNameW.argtypes = user32.GetWindowTextW.argtypes = [c_void_p, c_wchar_p, c_int]
user32.SetWindowPos.argtypes = [c_void_p, c_void_p, c_int, c_int, c_int, c_int, c_uint]
dwmapi.DwmGetWindowAttribute.argtypes = [c_void_p, c_ulong, c_void_p, c_ulong]
user32.ShowWindow.argtypes = [c_void_p, c_int]
user32.GetForegroundWindow.restype = c_void_p
user32.GetWindow.argtypes = [c_void_p, c_uint]
user32.GetWindow.restype = c_void_p
user32.GetActiveWindow.restype = user32.SetActiveWindow.restype = c_void_p
user32.SetActiveWindow.argtypes = user32.SetFocus.argtypes = user32.GetLastActivePopup.argtypes = [c_void_p]
user32.GetFocus.restype = user32.SetFocus.restype = user32.GetLastActivePopup.restype = c_void_p
user32.SetWindowLongPtrW.argtypes = [c_void_p, c_int, c_void_p]
user32.SetWindowLongPtrW.restype = c_void_p
user32.CreateWindowExW.restype = c_void_p
user32.CreateWindowExW.argtypes = [c_ulong, c_wchar_p, c_wchar_p, c_ulong, c_int, c_int, c_int, c_int, c_void_p,
                                   c_void_p, c_void_p, c_void_p]
user32.DestroyWindow.argtypes = [c_void_p]
user32.GetAncestor.argtypes = [c_void_p, c_uint]
user32.GetAncestor.restype = c_void_p
user32.GetWindowLongW.argtypes = [c_void_p, c_int]
user32.SetWindowLongW.argtypes = [c_void_p, c_int, c_long]
kernel32.OpenProcess.argtypes = [c_ulong, c_int, c_ulong]
kernel32.OpenProcess.restype = c_void_p
kernel32.CloseHandle.argtypes = [c_void_p]
kernel32.QueryFullProcessImageNameW.argtypes = [c_void_p, c_ulong, c_wchar_p, POINTER(c_ulong)]
kernel32.GetCurrentProcess.restype = c_void_p
kernel32.GetPriorityClass.argtypes = [c_void_p]
kernel32.SetPriorityClass.argtypes = [c_void_p, c_ulong]
