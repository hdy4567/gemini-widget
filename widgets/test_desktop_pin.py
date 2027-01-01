import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import contextlib
import importlib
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

    def test_waits_for_a_desktop_that_comes_after_the_taskbar(self):
        """Explorer may announce its taskbar before there is a Progman to attach to."""
        user32 = desktop_pin.user32
        progman = user32.FindWindowW("Progman", None)
        self.assertTrue(desktop_pin.set_desktop_pin(self.root, True))
        user32.SetWindowLongPtrW(self.hwnd, desktop_pin.GWLP_HWNDPARENT, None)
        with mock.patch.object(desktop_pin, "RETRY_MS", 10):
            with mock.patch.object(desktop_pin, "user32", NoDesktop(user32)):
                user32.SendMessageW(self.hwnd, desktop_pin.WM_TASKBAR_CREATED, 0, 0)
                self._run(100)
                self.assertEqual(user32.GetWindow(self.hwnd, GW_OWNER), 0)
            self._run(100)                                        # now there is one
        self.assertEqual(user32.GetWindow(self.hwnd, GW_OWNER), progman)
        self.assertFalse(user32.KillTimer(self.hwnd, desktop_pin.RETRY_TIMER), "goes on trying")

    def test_unpinning_ends_the_wait_for_a_desktop(self):
        user32 = desktop_pin.user32
        with mock.patch.object(desktop_pin, "user32", NoDesktop(user32)):
            self.assertTrue(desktop_pin.set_desktop_pin(self.root, True))
            self.assertTrue(desktop_pin.set_desktop_pin(self.root, False))
        self.assertFalse(user32.KillTimer(self.hwnd, desktop_pin.RETRY_TIMER))

    def _run(self, ms: int):
        done = tk.BooleanVar(self.root)
        self.root.after(ms, done.set, True)
        self.root.wait_variable(done)


class NoDesktop:
    """user32 while explorer.exe is starting."""
    def __init__(self, user32):
        self._user32 = user32

    def __getattr__(self, name):
        return getattr(self._user32, name)

    def FindWindowW(self, *_):
        return None


class TestWidgetsStayOnTheDesktop(unittest.TestCase):
    """Every widget with a 🖥 button, through DesktopPinMixin."""
    WIDGETS = {"GeminiWidget": ("widget", ["_setup_tray"]),       # and what must not run in a test: tray, network
               "EarthWidget": ("earth_widget", ["next_location", "_trigger_refill", "_load_world_map",
                                                "_load_larger_image"]),
               "DevWidget": ("dev_widget", ["refresh"]),
               "PhotoWidget": ("photo_widget", ["_setup_tray"])}

    @contextlib.contextmanager
    def _widget(self, name, **settings):
        module, off = self.WIDGETS[name]
        cls = getattr(importlib.import_module(module), name)
        settings = {**cls.load_settings(None), **settings}
        root = tk.Tk()
        root.withdraw()
        try:
            with mock.patch.multiple(cls, load_settings=lambda _: settings, save_settings=mock.DEFAULT,
                                     **{method: mock.DEFAULT for method in off}) as mocks:
                app = cls(root)
                done = tk.BooleanVar(root)
                root.after(200, done.set, True)                   # the pin is put on a moment after the start
                root.wait_variable(done)
                mocks["save_settings"].reset_mock()
                yield app, mocks["save_settings"]
        finally:
            root.destroy()

    def _owner(self, app) -> int:
        return desktop_pin.user32.GetWindow(desktop_pin._window(app.root), GW_OWNER)

    def test_pinned_widget_is_on_the_desktop_from_the_start(self):
        progman = desktop_pin.user32.FindWindowW("Progman", None)
        for name in self.WIDGETS:
            with self.subTest(name), self._widget(name, desktop_pinned=True, always_on_top=True) as (app, _):
                self.assertEqual(self._owner(app), progman)
                self.assertFalse(app.always_on_top)
                self.assertEqual(str(app.btn_desktop_pin["fg"]), app.PIN_COLORS[0])

    def test_button_pins_and_unpins(self):
        progman = desktop_pin.user32.FindWindowW("Progman", None)
        for name in self.WIDGETS:
            with self.subTest(name), self._widget(name, desktop_pinned=False, always_on_top=True) as (app, save):
                on, off = app.PIN_COLORS
                self.assertEqual((self._owner(app), app.always_on_top), (0, True))
                app.btn_desktop_pin.invoke()
                self.assertEqual((self._owner(app), app.desktop_pinned, app.always_on_top), (progman, True, False))
                self.assertEqual((str(app.btn_desktop_pin["fg"]), str(app.btn_pin["fg"])), (on, off))
                app.btn_desktop_pin.invoke()
                self.assertEqual((self._owner(app), app.desktop_pinned), (0, False))
                self.assertEqual(str(app.btn_desktop_pin["fg"]), off)
                self.assertEqual(save.call_count, 2)

    def test_pin_that_fails_is_taken_back(self):
        for name in self.WIDGETS:
            with self.subTest(name), self._widget(name, desktop_pinned=False) as (app, save):
                with mock.patch.object(desktop_pin, "set_desktop_pin", return_value=False):
                    app.btn_desktop_pin.invoke()
                self.assertFalse(app.desktop_pinned)
                self.assertEqual(str(app.btn_desktop_pin["fg"]), app.PIN_COLORS[1])
                save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
