import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import tkinter as tk
import unittest

import desktop_pin

GW_OWNER = 4


class TestDesktopPin(unittest.TestCase):
    def test_pinned_window_is_owned_by_the_desktop(self):
        """Keeps the widget visible in "show desktop" (Win+D)."""
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.overrideredirect(True)
        root.update()
        user32 = desktop_pin.user32
        hwnd = user32.GetParent(root.winfo_id())
        self.assertTrue(desktop_pin.set_desktop_pin(root, True))
        self.assertEqual(user32.GetWindow(hwnd, GW_OWNER), user32.FindWindowW("Progman", None))
        self.assertTrue(desktop_pin.set_desktop_pin(root, False))
        self.assertEqual(user32.GetWindow(hwnd, GW_OWNER), 0)


if __name__ == "__main__":
    unittest.main()
