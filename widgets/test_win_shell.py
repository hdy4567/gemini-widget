import os
import sys
import time
import unittest

import _test_env  # noqa: F401  (isolated data dir, must come first)
import win_shell
from test_orca_bridge import TempCase, make_shortcut


class TestWinShell(unittest.TestCase):
    """Reading shortcuts is covered by test_orca_bridge."""

    @classmethod
    def setUpClass(cls):
        win_shell.com_init()

    def test_icon_has_the_requested_size_and_transparency(self):
        for size in (22, 33, 72):
            image = win_shell.icon(os.environ["WINDIR"], size)
            self.assertEqual((image.size, image.mode), ((size, size), "RGBA"))
            low, high = image.getchannel("A").getextrema()
            self.assertEqual((low, high > 250), (0, True))

    def test_icon_of_nothing(self):
        self.assertIsNone(win_shell.icon(r"C:\없는 폴더\x", 32))

    def test_desktop_positions_only_for_what_was_asked(self):
        try:
            everything = win_shell.desktop_icon_centers()
        except win_shell.ComError:
            self.skipTest("no desktop in this session")
        if not everything:
            self.skipTest("empty desktop")
        path, place = next(iter(everything.items()))
        self.assertEqual(win_shell.desktop_icon_centers([path.upper(), r"C:\없음"]), {path.upper(): place})

    def test_window_of_an_unknown_app(self):
        self.assertEqual(win_shell.app_window("no-such-program.exe"), 0)

    def window(self, owner=None, inside=None):
        style = 0x40000000 if inside else 0x80000000                # WS_CHILD, WS_POPUP
        hwnd = win_shell.user32.CreateWindowExW(0x80, "Static", None, style, 0, 0, 0, 0, inside or owner, None, None,
                                                None)
        self.addCleanup(win_shell.user32.DestroyWindow, hwnd)
        return hwnd

    def test_pinned_window_passes_the_focus_to_its_owner(self):
        user32 = win_shell.user32
        desktop, other = self.window(), self.window()
        pinned = self.window(desktop)
        user32.SetActiveWindow(pinned)
        self.assertEqual(user32.GetActiveWindow(), pinned)
        win_shell.yield_focus(pinned)
        self.assertEqual(user32.GetActiveWindow(), desktop)
        user32.SetActiveWindow(other)
        win_shell.yield_focus(pinned)          # not the active one: nothing to pass on
        win_shell.yield_focus(other)           # not pinned: keeps the focus
        self.assertEqual(user32.GetActiveWindow(), other)

    def test_desktop_forgets_a_pinned_window_that_keeps_the_focus(self):
        user32 = win_shell.user32
        desktop, other = self.window(), self.window()
        pinned = self.window(desktop)
        text_box = self.window(inside=pinned)

        def state():
            return (user32.GetLastActivePopup(desktop), user32.GetActiveWindow(), user32.GetFocus(),
                    user32.GetWindow(pinned, 4))
        for in_use, keyboard in ((pinned, text_box), (other, other)):
            for hwnd in (other, pinned, in_use):
                user32.SetActiveWindow(hwnd)
            user32.SetFocus(keyboard)
            self.assertEqual(state(), (pinned, in_use, keyboard, desktop))
            win_shell.forget_use(pinned)
            self.assertEqual(state(), (desktop, in_use, keyboard, desktop))
            win_shell.forget_use(pinned)       # nothing left to forget
            win_shell.forget_use(other)        # not pinned
            self.assertEqual(state(), (desktop, in_use, keyboard, desktop))


class TestStart(TempCase):
    def test_opened_program_does_not_inherit_the_low_priority_of_the_widgets(self):
        kernel32, low, normal = win_shell.kernel32, 0x4000, 0x20
        process = kernel32.GetCurrentProcess()
        self.addCleanup(kernel32.SetPriorityClass, process, kernel32.GetPriorityClass(process))
        kernel32.SetPriorityClass(process, low)
        script = self.file("script.py", "import ctypes, os\n"
                           "kernel32 = ctypes.WinDLL('kernel32')\n"
                           "kernel32.GetCurrentProcess.restype = ctypes.c_void_p\n"
                           "kernel32.GetPriorityClass.argtypes = [ctypes.c_void_p]\n"
                           "os.chdir(os.path.dirname(os.path.abspath(__file__)))\n"
                           "with open('answer.tmp', 'w') as f:\n"
                           "    f.write(str(kernel32.GetPriorityClass(kernel32.GetCurrentProcess())))\n"
                           "os.rename('answer.tmp', 'answer')\n")
        pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        win_shell.start(make_shortcut(self.path("프로그램.lnk"), pythonw, f'"{script}"'))
        self.assertEqual(kernel32.GetPriorityClass(process), low)
        end = time.time() + 15
        while not os.path.exists(self.path("answer")) and time.time() < end:
            time.sleep(0.05)
        with open(self.path("answer")) as f:
            self.assertEqual(int(f.read()), normal)


if __name__ == "__main__":
    unittest.main()
