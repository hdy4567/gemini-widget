import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import tkinter as tk
import unittest
from unittest import mock

import desktop_pin

GW_OWNER = 4


class TestDesktopPin(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.overrideredirect(True)
        self.root.update()
        self.hwnd = desktop_pin.user32.GetParent(self.root.winfo_id())

    def test_pinned_window_is_owned_by_the_desktop(self):
        """Keeps the widget visible in "show desktop" (Win+D)."""
        user32 = desktop_pin.user32
        self.assertTrue(desktop_pin.set_desktop_pin(self.root, True))
        self.assertEqual(user32.GetWindow(self.hwnd, GW_OWNER), user32.FindWindowW("Progman", None))
        self.assertTrue(desktop_pin.set_desktop_pin(self.root, False))
        self.assertEqual(user32.GetWindow(self.hwnd, GW_OWNER), 0)

    def test_desktop_forgets_a_pinned_window_that_comes_into_use(self):
        """Otherwise the second Win+D doesn't bring the user's windows back."""
        box = tk.Entry(self.root)
        box.pack()
        with mock.patch.object(desktop_pin.win_shell, "forget_use") as forget:
            desktop_pin.set_desktop_pin(self.root, True)
            for widget in (self.root, box):
                forget.reset_mock()
                widget.event_generate("<FocusIn>")
                forget.assert_called_with(self.hwnd)

    def test_repins_on_taskbar_created_only_while_pinned(self):
        """When explorer.exe restarts, TaskbarCreated re-attaches the widget to Progman."""
        user32 = desktop_pin.user32
        progman = user32.FindWindowW("Progman", None)
        self.assertTrue(desktop_pin.set_desktop_pin(self.root, True))

        # Simulate Explorer destroying the old Progman and clearing the owner.
        user32.SetWindowLongPtrW(self.hwnd, desktop_pin.GWLP_HWNDPARENT, None)
        self.assertEqual(user32.GetWindow(self.hwnd, GW_OWNER), 0)

        user32.SendMessageW(self.hwnd, desktop_pin.WM_TASKBAR_CREATED, 0, 0)
        self.assertEqual(user32.GetWindow(self.hwnd, GW_OWNER), progman)

        # Once unpinned, TaskbarCreated must leave the window unowned.
        self.assertTrue(desktop_pin.set_desktop_pin(self.root, False))
        user32.SendMessageW(self.hwnd, desktop_pin.WM_TASKBAR_CREATED, 0, 0)
        self.assertEqual(user32.GetWindow(self.hwnd, GW_OWNER), 0)


if __name__ == "__main__":
    unittest.main()
