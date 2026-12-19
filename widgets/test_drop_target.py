"""Drives the real COM object with the data objects Explorer itself would hand over."""
import ctypes
import os
import shutil
import tempfile
import tkinter as tk
import unittest
from ctypes import byref, c_longlong, c_ulong, c_void_p, c_wchar_p
from unittest import mock

import _test_env  # noqa: F401  (isolated data dir, must come first)
import drop_target as dt
import win_shell
from win_shell import GUID, Com, check, ole32, shell32

BHID_DataObject = GUID("{B8C0BD9F-ED24-455C-83E6-D5390C4FE8C4}")
IID_IDataObject = GUID("{0000010E-0000-0000-C000-000000000046}")
COPY, MOVE, LINK = 1, 2, 4


def data_object(paths) -> Com:
    """What Explorer offers when these files are dragged together."""
    shell32.ILCreateFromPathW.restype = c_void_p
    ids = (c_void_p * len(paths))(*[shell32.ILCreateFromPathW(c_wchar_p(p)) for p in paths])
    array, data = c_void_p(), c_void_p()
    check(shell32.SHCreateShellItemArrayFromIDLists(len(paths), ids, byref(array)), "array")
    with Com(array) as items:
        check(items.slot(3, (c_void_p,) * 4, None, byref(BHID_DataObject), byref(IID_IDataObject), byref(data)), "bind")
    return Com(data)


def empty_data_object() -> Com:
    data = c_void_p()
    check(shell32.SHCreateDataObject(None, 0, None, None, byref(IID_IDataObject), byref(data)), "empty")
    return Com(data)


def put_text(data: Com, cf: int, raw: bytes):
    handle = dt.kernel32.GlobalAlloc(0x42, len(raw))
    ctypes.memmove(dt.kernel32.GlobalLock(handle), raw, len(raw))
    dt.kernel32.GlobalUnlock(handle)
    medium = dt.STGMEDIUM(1, handle, None)
    check(data.slot(7, (c_void_p, c_void_p, ctypes.c_int), byref(dt._format(cf)), byref(medium), 1), "SetData")


def packed(x, y):
    return (x & 0xFFFFFFFF) | (y & 0xFFFFFFFF) << 32


class TestDropTarget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ole32.OleInitialize(None)
        cls.root = tk.Tk()
        cls.root.withdraw()
        cls.root.update_idletasks()
        cls.dir = tempfile.mkdtemp(prefix="orca widget ")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        shutil.rmtree(cls.dir, True)

    def setUp(self):
        self.events = []
        hwnd = dt.user32.GetParent(self.root.winfo_id())
        self.target = dt.DropTarget(hwnd, self.events.append, "Orca 할 일", "%1에 추가")
        self.target.register()
        self.addCleanup(self.target.revoke)
        self.com = Com(self.target.pointer)              # only calls through the vtable, as Windows does

    def folder(self, name):
        path = os.path.join(self.dir, name)
        os.makedirs(path, exist_ok=True)
        return path

    def drag(self, data, allowed, drop=True):
        """One drag over the window; returns the effects answered by DragEnter, DragOver and Drop."""
        pointer = ctypes.POINTER(c_ulong)
        answers = []
        effect = c_ulong(allowed)
        self.assertEqual(self.com.slot(3, (c_void_p, c_ulong, c_longlong, pointer), data.ptr, 1, packed(5, -7), byref(effect)), 0)
        answers.append(effect.value)
        effect = c_ulong(allowed)
        self.com.slot(4, (c_ulong, c_longlong, pointer), 1, packed(6, 8), byref(effect))
        answers.append(effect.value)
        if drop and effect.value:                        # OLE only calls Drop after an accepting DragOver
            effect = c_ulong(allowed)
            self.com.slot(6, (c_void_p, c_ulong, c_longlong, pointer), data.ptr, 0, packed(6, 8), byref(effect))
            answers.append(effect.value)
        else:
            self.com.slot(5, ())
        return answers

    def test_files_are_read_and_never_moved(self):
        paths = (self.folder("자격증 시험"), self.folder("b & c"))
        with data_object(paths) as data:
            for allowed in range(8):
                self.events.clear()
                effects = self.drag(data, allowed)
                self.assertNotIn(MOVE, [e & MOVE for e in effects], allowed)
                expected = LINK if allowed & LINK else COPY if allowed & COPY else 0
                self.assertEqual(set(effects), {expected}, allowed)
                if expected:
                    self.assertEqual([e.kind for e in self.events], ["enter", "drop"])
                    self.assertEqual(self.events[-1].dragged, dt.Dragged(paths=paths))
                    self.assertEqual((self.events[0].point, self.events[1].point), ((5, -7), (6, 8)))
                else:                                    # a source that only allows moving is refused
                    self.assertEqual([e.kind for e in self.events], ["enter", "leave"])
                    self.assertFalse(self.events[0].dragged)
        self.assertTrue(all(os.path.isdir(p) for p in paths))

    def test_leaving_without_a_drop(self):
        with data_object([self.folder("a")]) as data:
            self.drag(data, LINK | COPY | MOVE, drop=False)
        self.assertEqual([e.kind for e in self.events], ["enter", "leave"])

    def test_browser_link_with_title(self):
        with empty_data_object() as data:
            put_text(data, dt.CF_URL, "https://example.com/한글\0".encode("utf-16-le"))
            name = "예제: 페이지.url".encode("utf-16-le").ljust(520, b"\0")
            put_text(data, dt.CF_FILE_NAMES, (1).to_bytes(4, "little") + bytes(72) + name)
            self.drag(data, COPY | LINK)
        self.assertEqual(self.events[-1].dragged, dt.Dragged(url="https://example.com/한글", title="예제: 페이지"))

    def test_things_without_an_address_are_refused(self):
        with empty_data_object() as data:
            self.assertEqual(self.drag(data, COPY | LINK | MOVE), [0, 0])
        self.assertFalse(self.events[0].dragged)

    def test_failing_handler_does_not_reach_windows(self):
        self.target._notify = lambda event: 1 / 0
        with data_object([self.folder("a")]) as data, mock.patch.object(dt.logger, "error") as logged:
            self.assertEqual(self.drag(data, COPY | LINK), [LINK] * 3)
        self.assertTrue(logged.called)

    def test_answers_only_its_own_interfaces(self):
        with self.com.query(win_shell.IID_IUnknown) as unknown:
            self.assertEqual(unknown.ptr.value, self.com.ptr.value)
        with self.assertRaises(win_shell.ComError):
            self.com.query(IID_IDataObject)

    def test_data_object_is_released(self):
        with data_object([self.folder("a")]) as data:
            before = data.slot(1, ()), data.slot(2, ())
            self.drag(data, LINK)
            self.drag(data, LINK, drop=False)
            self.assertEqual((data.slot(1, ()), data.slot(2, ())), before)


if __name__ == "__main__":
    unittest.main()
