"""
OLE drop target for one window (ctypes only, no extra package).

A drop here only hands over addresses. The effect offered to the drag source is always LINK (or COPY)
and never MOVE, so the dropped file or folder stays exactly where it was.

Windows calls the methods on the window's own thread, inside Tk's event dispatch. Calling any Tk method
from there breaks tkinter's thread state and crashes the process, so `notify` must only pass the event
to another thread (see OrcaWidget._relay).
"""

import ctypes
import os
from ctypes import POINTER, byref, c_int, c_long, c_longlong, c_uint, c_ulong, c_ushort, c_void_p, c_wchar, c_wchar_p
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

import logger
from win_shell import GUID, IID_IUnknown, Com, check, create, ole32, shell32, user32

kernel32 = ctypes.WinDLL("kernel32")
kernel32.GlobalAlloc.restype = c_void_p
kernel32.GlobalAlloc.argtypes = [c_uint, ctypes.c_size_t]
for _name in ("GlobalLock", "GlobalFree"):
    getattr(kernel32, _name).restype = c_void_p
    getattr(kernel32, _name).argtypes = [c_void_p]
kernel32.GlobalUnlock.argtypes = [c_void_p]
shell32.DragQueryFileW.argtypes = [c_void_p, c_uint, c_wchar_p, c_uint]
user32.RegisterClipboardFormatW.restype = c_uint

EFFECT_NONE, EFFECT_COPY, EFFECT_LINK = 0, 1, 4
S_OK, E_NOINTERFACE = 0, -2147467262
CF_HDROP = 15
CF_URL = user32.RegisterClipboardFormatW("UniformResourceLocatorW")
CF_FILE_NAMES = user32.RegisterClipboardFormatW("FileGroupDescriptorW")
CF_DESCRIPTION = user32.RegisterClipboardFormatW("DropDescription")
IID_IDropTarget = GUID("{00000122-0000-0000-C000-000000000046}")
CLSID_DragDropHelper = GUID("{4657278A-411B-11D2-839A-00C04FD918D0}")
IID_IDropTargetHelper = GUID("{4657278B-411B-11D2-839A-00C04FD918D0}")


class FORMATETC(ctypes.Structure):
    _fields_ = [("cfFormat", c_ushort), ("ptd", c_void_p), ("dwAspect", c_ulong), ("lindex", c_long),
                ("tymed", c_ulong)]


class STGMEDIUM(ctypes.Structure):
    _fields_ = [("tymed", c_ulong), ("handle", c_void_p), ("owner", c_void_p)]


class DROPDESCRIPTION(ctypes.Structure):
    _fields_ = [("type", c_int), ("message", c_wchar * 260), ("insert", c_wchar * 260)]


@dataclass(frozen=True)
class Dragged:
    """What is being held over the window: files and folders, or a link from a browser."""
    paths: Tuple[str, ...] = ()
    url: str = ""
    title: str = ""

    def __bool__(self):
        return bool(self.paths or self.url)


@dataclass(frozen=True)
class DropEvent:
    kind: str                           # "enter", "leave" or "drop"
    dragged: Dragged = Dragged()
    point: Tuple[int, int] = (0, 0)     # screen pixels
    window: bool = False                # a whole browser window is held, not an icon (see page_drag.py)


# ------------------------------------------------------------------ reading the dragged data
def _format(cf: int) -> FORMATETC:
    return FORMATETC(cf, None, 1, -1, 1)                  # DVASPECT_CONTENT, TYMED_HGLOBAL


def _read(data: Com, cf: int, reader: Callable):
    """reader(handle) of the data in clipboard format `cf`, or None when the source doesn't offer it."""
    medium = STGMEDIUM()
    if data.slot(3, (c_void_p, c_void_p), byref(_format(cf)), byref(medium)) != S_OK:
        return None
    try:
        return reader(medium.handle) if medium.handle else None
    finally:
        ole32.ReleaseStgMedium(byref(medium))


def _read_paths(handle) -> Tuple[str, ...]:
    paths = []
    for i in range(shell32.DragQueryFileW(handle, 0xFFFFFFFF, None, 0)):
        buf = ctypes.create_unicode_buffer(shell32.DragQueryFileW(handle, i, None, 0) + 1)
        shell32.DragQueryFileW(handle, i, buf, len(buf))
        paths.append(buf.value)
    return tuple(paths)


def _read_text(handle) -> str:
    address = kernel32.GlobalLock(handle)
    try:
        return ctypes.wstring_at(address) if address else ""
    finally:
        kernel32.GlobalUnlock(handle)


def _read_first_name(handle) -> str:
    """File name a browser proposes for a dragged link: the page title plus .url."""
    address = kernel32.GlobalLock(handle)
    try:
        return ctypes.wstring_at(address + 4 + 72) if address else ""      # cItems, then FILEDESCRIPTORW.cFileName
    finally:
        kernel32.GlobalUnlock(handle)


def read_dragged(data: Com) -> Dragged:
    paths = _read(data, CF_HDROP, _read_paths)
    if paths:
        return Dragged(paths=paths)
    url = _read(data, CF_URL, _read_text)
    if url:
        name = _read(data, CF_FILE_NAMES, _read_first_name) or ""
        return Dragged(url=url.strip(), title=os.path.splitext(name)[0].strip())
    return Dragged()


def _describe(data: Com, kind: int, message: str = "", insert: str = "") -> None:
    """Sets the label Windows shows beside the pointer, e.g. "Orca 할 일에 추가"."""
    handle = kernel32.GlobalAlloc(0x42, ctypes.sizeof(DROPDESCRIPTION))     # GHND: zeroed and movable
    if not handle:
        return
    address = kernel32.GlobalLock(handle)
    ctypes.memmove(address, byref(DROPDESCRIPTION(kind, message, insert)), ctypes.sizeof(DROPDESCRIPTION))
    kernel32.GlobalUnlock(handle)
    medium = STGMEDIUM(1, handle, None)
    if data.slot(7, (c_void_p, c_void_p, c_int), byref(_format(CF_DESCRIPTION)), byref(medium), 1) != S_OK:
        kernel32.GlobalFree(handle)                       # the source refused it, so it is still ours


# ------------------------------------------------------------------ the COM object
def choose_effect(allowed: int) -> int:
    """LINK if the source allows it, else COPY, else nothing. MOVE is never an answer."""
    if allowed & EFFECT_LINK:
        return EFFECT_LINK
    return EFFECT_COPY if allowed & EFFECT_COPY else EFFECT_NONE


_HR = c_long
_METHODS = (
    ctypes.WINFUNCTYPE(_HR, c_void_p, c_void_p, POINTER(c_void_p)),                            # QueryInterface
    ctypes.WINFUNCTYPE(c_ulong, c_void_p),                                                    # AddRef
    ctypes.WINFUNCTYPE(c_ulong, c_void_p),                                                    # Release
    ctypes.WINFUNCTYPE(_HR, c_void_p, c_void_p, c_ulong, c_longlong, POINTER(c_ulong)),        # DragEnter
    ctypes.WINFUNCTYPE(_HR, c_void_p, c_ulong, c_longlong, POINTER(c_ulong)),                  # DragOver
    ctypes.WINFUNCTYPE(_HR, c_void_p),                                                        # DragLeave
    ctypes.WINFUNCTYPE(_HR, c_void_p, c_void_p, c_ulong, c_longlong, POINTER(c_ulong)),        # Drop
)


def _unpack(point: int) -> Tuple[int, int]:
    """POINTL arrives packed in one 64-bit argument."""
    return c_long(point & 0xFFFFFFFF).value, c_long(point >> 32 & 0xFFFFFFFF).value


class DropTarget:
    """Accepts drops on `hwnd` and reports them through notify(DropEvent). Create it on the window's thread."""

    def __init__(self, hwnd: int, notify: Callable[[DropEvent], None], insert: str, message: str):
        self.hwnd, self._hwnd = hwnd, c_void_p(hwnd)
        self._notify = notify
        self._insert, self._message = insert, message      # the label reads `message` with %1 = `insert`
        self._effect = EFFECT_NONE
        self._data: Optional[Com] = None
        self._helper: Optional[Com] = None
        handlers = (self._query_interface, lambda this: 1, lambda this: 1, self._drag_enter, self._drag_over,
                    self._drag_leave, self._drop)
        self._thunks = [method(handler) for method, handler in zip(_METHODS, handlers)]     # kept alive with self
        self._vtable = (c_void_p * len(self._thunks))(*[ctypes.cast(t, c_void_p) for t in self._thunks])
        self._object = c_void_p(ctypes.addressof(self._vtable))
        self.pointer = c_void_p(ctypes.addressof(self._object))

    def register(self) -> None:
        check(ole32.OleInitialize(None), "OleInitialize")
        try:                                              # draws the dragged icon while it is over this window
            self._helper = create(CLSID_DragDropHelper, IID_IDropTargetHelper)
        except OSError as e:
            logger.warn(f"Drag image helper unavailable: {e}")
        check(ole32.RegisterDragDrop(self._hwnd, self.pointer), "RegisterDragDrop")

    def revoke(self) -> None:
        ole32.RevokeDragDrop(self._hwnd)

    # -------------------------------------------------------------- IUnknown
    def _query_interface(self, this, iid, out):
        wanted = ctypes.cast(iid, POINTER(GUID)).contents
        if wanted == IID_IUnknown or wanted == IID_IDropTarget:
            out[0] = this
            return S_OK
        out[0] = None
        return E_NOINTERFACE

    # -------------------------------------------------------------- IDropTarget
    def _safely(self, what: str, action: Callable) -> None:
        """An exception must not escape into the drag source's process."""
        try:
            action()
        except Exception as e:
            logger.error(f"Drop target {what} failed: {e!r}")

    def _drag_enter(self, this, data_ptr, keys, point, effect):
        def enter():
            self._effect = EFFECT_NONE
            data = Com(data_ptr)
            dragged = read_dragged(data)
            if dragged:
                self._effect = choose_effect(effect[0])
            data.slot(1, ())                              # AddRef: DragLeave needs it to clear the label
            self._data = data
            if self._effect:
                _describe(data, self._effect, self._message, self._insert)
            if self._helper:
                pt = wintypes.POINT(*_unpack(point))
                self._helper.slot(3, (c_void_p, c_void_p, c_void_p, c_ulong), self._hwnd, data.ptr, byref(pt),
                                  self._effect)
            self._notify(DropEvent("enter", dragged if self._effect else Dragged(), _unpack(point)))
        self._safely("enter", enter)
        effect[0] = self._effect
        return S_OK

    def _drag_over(self, this, keys, point, effect):
        def over():
            if self._helper:
                pt = wintypes.POINT(*_unpack(point))
                self._helper.slot(5, (c_void_p, c_ulong), byref(pt), self._effect)
        self._safely("over", over)
        effect[0] = self._effect
        return S_OK

    def _forget_data(self):
        if self._data:
            self._data.release()
            self._data = None

    def _drag_leave(self, this):
        def leave():
            if self._helper:
                self._helper.slot(4, ())
            if self._data and self._effect:
                _describe(self._data, -1)                 # DROPIMAGE_INVALID: give the label back
            self._notify(DropEvent("leave"))
        self._safely("leave", leave)
        self._forget_data()
        return S_OK

    def _drop(self, this, data_ptr, keys, point, effect):
        def drop():
            data = Com(data_ptr)
            if self._helper:
                pt = wintypes.POINT(*_unpack(point))
                self._helper.slot(6, (c_void_p, c_void_p, c_ulong), data.ptr, byref(pt), self._effect)
            dragged = read_dragged(data) if self._effect else Dragged()
            self._notify(DropEvent("drop", dragged, _unpack(point)) if dragged else DropEvent("leave"))
        self._safely("drop", drop)
        effect[0] = self._effect
        self._effect = EFFECT_NONE
        self._forget_data()
        return S_OK


ole32.OleInitialize.restype = c_long
ole32.OleInitialize.argtypes = [c_void_p]
ole32.RegisterDragDrop.restype = c_long
ole32.RegisterDragDrop.argtypes = [c_void_p, c_void_p]
ole32.RevokeDragDrop.argtypes = [c_void_p]
