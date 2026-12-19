"""Windows are tested on a desktop of their own that is never shown, so nothing flashes up beside the user's work."""
import ctypes
import threading
import time
import unittest
from ctypes import c_void_p, wintypes
from types import SimpleNamespace
from unittest import mock

import _test_env  # noqa: F401  (isolated data dir, must come first)
import page_drag as pd
import win_shell
from drop_target import Dragged, DropEvent
from win_shell import user32

WIDGET, BROWSER = 10, 20
PAGE = Dragged(url="https://example.com/a", title="예제")

user32.CreateDesktopW.restype = c_void_p
user32.CreateDesktopW.argtypes = [ctypes.c_wchar_p, c_void_p, c_void_p, ctypes.c_ulong, ctypes.c_ulong, c_void_p]
user32.SetThreadDesktop.argtypes = user32.CloseDesktop.argtypes = [c_void_p]


class HiddenDesktop:
    """run(function) calls it on a fresh thread of a desktop that isn't shown and returns its result."""

    def __enter__(self):
        self.handle = user32.CreateDesktopW(f"widget test {threading.get_ident()}", None, None, 0, 0x10000000, None)
        return self

    def __exit__(self, *exc):
        user32.CloseDesktop(self.handle)

    def start(self, function):
        outcome = []

        def job():
            try:
                assert user32.SetThreadDesktop(self.handle), "no hidden desktop"
                outcome.append((function(), None))
            except BaseException as e:
                outcome.append((None, e))

        thread = threading.Thread(target=job, daemon=True)
        thread.start()

        def result():
            thread.join(10)
            value, error = outcome[0]
            if error:
                raise error
            return value
        return result

    def run(self, function):
        return self.start(function)()


def window(x=0, owner=None, style=0, ex_style=0x80):
    hwnd = user32.CreateWindowExW(ex_style, "Static", None, 0x90000000 | style, x, 0, 100, 100, owner, None, None, None)
    user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x13)     # to the front
    return hwnd


def order(names):
    """The windows `names` from front to back."""
    found, hwnd = [], user32.GetTopWindow(None)
    while hwnd:
        if hwnd in names:
            found.append(names[hwnd])
        hwnd = user32.GetWindow(hwnd, 2)
    return found


class TestWindows(unittest.TestCase):
    def test_pinned_widget_comes_forward_without_the_desktop_and_goes_back(self):
        def check():
            desktop = window()
            pinned = window(owner=desktop)
            user32.SetWindowPos(pinned, 1, 0, 0, 0, 0, 0x13)
            names = {desktop: "desktop", pinned: "widget", window(): "Word", window(): "Chrome"}
            at_rest = order(names)
            lower = win_shell.lift(pinned)
            lifted = order(names)
            lower()
            return at_rest, lifted, order(names)
        with HiddenDesktop() as hidden:
            at_rest, lifted, lowered = hidden.run(check)
        self.assertEqual(at_rest, ["Chrome", "Word", "widget", "desktop"])
        self.assertEqual(lifted, ["widget", "Chrome", "Word", "desktop"])
        self.assertEqual(lowered, at_rest)

    def test_ordinary_widget_returns_between_the_same_windows(self):
        def check():
            names = {window(): "Word", window(): "widget", window(): "Chrome"}
            widget = next(hwnd for hwnd, name in names.items() if name == "widget")
            before = order(names)
            lower = win_shell.lift(widget)
            lifted = order(names)
            lower()
            return before, lifted, order(names), user32.GetWindowLongW(widget, -20) & 8
        with HiddenDesktop() as hidden:
            before, lifted, after, topmost = hidden.run(check)
        self.assertEqual((before, lifted[0], after, topmost), (["Chrome", "widget", "Word"], "widget", before, 0))

    def test_widget_that_is_always_on_top_stays_there(self):
        def check():
            widget = window(ex_style=0x88)
            win_shell.lift(widget)()
            return user32.GetWindowLongW(widget, -20) & 8
        with HiddenDesktop() as hidden:
            self.assertTrue(hidden.run(check))

    def test_only_a_widget_in_sight_is_reached(self):
        def check():
            widget, held = window(), window()
            answers = [pd.reaches(widget, held, (50, 50)), pd.reaches(widget, held, (150, 50))]
            window(x=40, ex_style=0x80020)                # lets clicks through
            hidden = window(x=40)
            user32.ShowWindow(hidden, 0)
            window(x=40, owner=held)                      # a popup of the held window moves along with it
            answers.append(pd.reaches(widget, held, (50, 50)))
            window(x=40)                                  # in between, over the right part of the widget
            answers += [pd.reaches(widget, held, (50, 50)), pd.reaches(widget, held, (20, 50))]
            # from the side that is in sight, from the covered one, from too far away
            return answers + [pd.reaches(widget, held, point, 30) for point in ((-20, 50), (120, 50), (-40, 50))]
        with HiddenDesktop() as hidden:
            self.assertEqual(hidden.run(check), [True, False, True, False, True, True, False, False])

    def test_moved_and_maximized_windows_are_put_back(self):
        def check():
            hwnd = user32.CreateWindowExW(0x80, "Static", None, 0x90CF0000, 30, 40, 300, 200, None, None, None, None)

            def rect():
                r = pd.place_of(hwnd).rect
                return r.left, r.top, r.right, r.bottom
            places, results = [pd.place_of(hwnd)], [rect()]
            user32.SetWindowPos(hwnd, None, 90, 90, 250, 150, 0x14)
            pd.restore(hwnd, places[0])
            results.append(rect())
            user32.ShowWindow(hwnd, 3)                    # maximized, then made smaller elsewhere, as by pulling it
            maximized = pd.place_of(hwnd)
            user32.ShowWindow(hwnd, 9)
            user32.SetWindowPos(hwnd, None, 90, 90, 250, 150, 0x14)
            pd.restore(hwnd, maximized)
            again = pd.place_of(hwnd)
            user32.ShowWindow(hwnd, 9)
            return results + [rect()], bytes(again.rect) == bytes(maximized.rect), again.placement.showCmd
        with HiddenDesktop() as hidden:
            self.assertEqual(hidden.run(check), ([(30, 40, 330, 240)] * 3, True, 3))

    def test_move_is_cancelled_and_the_window_is_back(self):
        """A real window in Windows' own move loop."""
        made, handle = threading.Event(), []

        def own_thread():
            hwnd = user32.CreateWindowExW(0x80, "Static", None, 0x90C80000, 30, 40, 300, 200, None, None, None, None)
            handle.append(hwnd)
            made.set()
            user32.SendMessageW(c_void_p(hwnd), 0x112, c_void_p(0xF010), None)      # SC_MOVE: returns when it is over
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            return r.left, r.top

        def other_thread():
            made.wait(5)
            end = time.time() + 5
            while not pd.moving(handle[0]) and time.time() < end:
                time.sleep(0.005)
            return pd.moving(handle[0]), pd.send_back(handle[0]), pd.moving(handle[0])

        with HiddenDesktop() as hidden:
            place = hidden.start(own_thread)
            self.assertEqual(hidden.run(other_thread), (True, True, False))
            self.assertEqual(place(), (30, 40))


def fake_reading(page, glimpse=Dragged(), later=Dragged()):
    """Stands in for Reading: what is known while the window is held, and afterwards."""
    return lambda hwnd: SimpleNamespace(page=page, known=page or glimpse, nothing=page is not None and not (page or glimpse),
                                        seen=mock.Mock(), result=lambda: page or glimpse or later)


class TestDrag(unittest.TestCase):
    """The steps of a drag, with the screen replaced."""

    def setUp(self):
        self.over = self.resizing = False
        self.read = fake_reading(PAGE)
        self.near = self.moving = self.button = True
        self.events, self.sent_back = [], []
        self.user32 = mock.Mock()
        self.place, self.restored = "at rest", []
        for name, value in (("user32", self.user32), ("Reading", lambda hwnd: self.read(hwnd)), ("pointer", lambda: (5, 6)),
                            ("inside", lambda hwnd, point: self.over),
                            ("reaches", lambda widget, held, point, margin=0:
                                (self.over or margin and self.near) and (widget, held) == (WIDGET, BROWSER)),
                            ("resizing", lambda: self.resizing),
                            ("button_down", lambda: self.button), ("moving", lambda hwnd: self.moving),
                            ("send_back", self.send_back), ("SETTLE_SEC", 0), ("place_of", lambda hwnd: self.place),
                            ("restore", lambda hwnd, place: self.restored.append((hwnd, place)))):
            patcher = mock.patch.object(pd, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(pd.browser_page, "is_browser", lambda hwnd: hwnd == BROWSER)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.drag = pd.PageDrag(WIDGET, self.events.append)

    def send_back(self, hwnd):
        self.moving = False
        self.sent_back.append(hwnd)
        return True

    def event(self, kind, hwnd=BROWSER, object_id=0):
        self.drag._on_event(None, kind, hwnd, object_id, 0, 0, 0)

    def let_go(self):
        self.drag._on_mouse(0, pd.WM_LBUTTONUP, 0)
        self.event(pd.EVENT_MOVE_END)

    def hover(self):
        self.event(pd.EVENT_MOVE_START)
        self.over = True
        self.drag._tick()

    def kinds(self):
        return [e.kind for e in self.events]

    def wait(self, count):
        end = time.time() + 3
        while len(self.events) < count and time.time() < end:
            time.sleep(0.002)

    def test_page_is_reported_and_its_window_sent_back(self):
        self.hover()
        self.assertEqual(self.events, [DropEvent("enter", PAGE, (5, 6), window=True)])
        self.let_go()
        self.wait(2)
        self.assertEqual(self.events[1:], [DropEvent("drop", PAGE, (5, 6), window=True)])
        self.assertEqual(self.sent_back, [BROWSER])

    def test_every_button_event_is_passed_on(self):
        self.hover()
        self.user32.CallNextHookEx.return_value = 77
        self.assertEqual(self.drag._on_mouse(0, pd.WM_LBUTTONUP, 1234), 77)
        self.user32.CallNextHookEx.assert_called_once_with(None, 0, pd.WM_LBUTTONUP, 1234)

    def test_dropped_before_the_address_was_known(self):
        self.read = fake_reading(None, later=PAGE)
        self.hover()
        self.assertEqual(self.events, [])
        self.let_go()
        self.wait(1)
        self.assertEqual((self.kinds(), self.events[0].dragged, self.sent_back), (["drop"], PAGE, [BROWSER]))

    def test_address_bar_is_enough_to_show_that_it_works(self):
        self.read = fake_reading(None, glimpse=PAGE)
        self.hover()
        self.assertEqual([(e.kind, e.dragged) for e in self.events], [("enter", PAGE)])

    def test_reading_starts_before_the_pointer_is_there(self):
        self.read = mock.Mock(side_effect=self.read)
        self.event(pd.EVENT_MOVE_START)
        self.drag._tick()
        self.read.assert_called_once_with(BROWSER)
        self.assertEqual(self.events, [])

    def test_dropped_before_the_first_look(self):
        self.event(pd.EVENT_MOVE_START)
        self.over = True
        self.let_go()
        self.wait(1)
        self.assertEqual(self.kinds(), ["drop"])

    def test_window_without_a_page_can_be_put_down_here(self):
        self.read = fake_reading(Dragged())
        self.hover()
        self.let_go()
        self.assertEqual((self.events, self.sent_back), ([], []))

    def test_window_put_down_elsewhere_stays_there(self):
        self.hover()
        self.over = False
        self.drag._tick()
        self.let_go()
        self.assertEqual((self.kinds(), self.sent_back), (["enter", "leave"], []))

    def test_esc_by_the_user(self):
        self.hover()
        self.event(pd.EVENT_MOVE_END)
        self.assertEqual((self.kinds(), self.sent_back), (["enter", "leave"], []))

    def test_pulling_an_edge_over_the_widget_is_left_alone(self):
        self.resizing = True
        self.hover()
        self.let_go()
        self.assertEqual((self.events, self.sent_back), ([], []))

    def test_other_windows_are_ignored(self):
        self.event(pd.EVENT_MOVE_START, hwnd=99)
        self.event(pd.EVENT_MOVE_START, object_id=-9)
        self.over = True
        self.let_go()
        self.assertEqual((self.events, self.sent_back), ([], []))
        self.user32.SetTimer.assert_not_called()

    def test_window_returns_to_where_it_was_when_the_button_went_down(self):
        self.event(pd.EVENT_CAPTURE_START)
        self.place = "moved by the browser"
        self.hover()
        self.event(pd.EVENT_CAPTURE_START)                # Windows' own, while it moves
        self.let_go()
        self.wait(2)
        self.assertEqual(self.restored, [(BROWSER, "at rest")])

    def test_press_by_the_browser_itself_before_the_move(self):
        self.event(pd.EVENT_CAPTURE_START)
        self.drag._tick()
        self.place = "moved by the browser"
        self.event(pd.EVENT_CAPTURE_START)
        self.hover()
        self.let_go()
        self.wait(2)
        self.assertEqual(self.restored, [(BROWSER, "at rest")])

    def test_earlier_click_says_nothing_about_the_place(self):
        self.place = "long ago"
        self.event(pd.EVENT_CAPTURE_START)
        self.button = False
        self.drag._tick()
        self.assertEqual(self.drag._timer, 0)             # nothing runs while the mouse is free
        self.button, self.place = True, "at rest"
        self.event(pd.EVENT_CAPTURE_START)
        self.hover()
        self.let_go()
        self.wait(2)
        self.assertEqual(self.restored, [(BROWSER, "at rest")])

    def test_window_whose_button_press_was_not_noticed(self):
        self.event(pd.EVENT_CAPTURE_START, hwnd=99)
        self.hover()
        self.let_go()
        self.wait(2)
        self.assertEqual(self.restored, [(BROWSER, "at rest")])

    def test_mouse_is_hooked_only_near_the_widget(self):
        self.near = False
        self.event(pd.EVENT_MOVE_START)
        self.drag._tick()
        self.user32.SetWindowsHookExW.assert_not_called()
        self.near = True
        self.drag._tick()
        self.drag._tick()
        self.user32.SetWindowsHookExW.assert_called_once()
        self.near = False
        self.drag._tick()
        self.user32.UnhookWindowsHookEx.assert_called_once()
        self.near = True
        self.drag._tick()
        self.event(pd.EVENT_MOVE_END)
        self.assertEqual(self.user32.UnhookWindowsHookEx.call_count, 2)

    def test_browser_that_disappears_while_it_is_held(self):
        self.hover()
        self.moving = False
        self.drag._tick()
        self.assertEqual((self.kinds(), self.drag._held, self.drag._timer), (["enter", "leave"], 0, 0))


class TestReading(unittest.TestCase):
    def read(self, page, glimpse):
        def read(hwnd, glimpse):
            glimpse(first)
            if isinstance(page, Exception):
                raise page
            return page
        first = glimpse
        with mock.patch.object(pd.browser_page, "read", read), mock.patch.object(pd.logger, "warn"):
            reading = pd.Reading(BROWSER)
            return reading.result(), reading.nothing, reading.seen.is_set()

    def test_tab_that_went_back_too_soon_is_known_by_its_address_bar(self):
        bar = Dragged(url="https://example.com/a", title="예제 (주소창)")
        self.assertEqual(self.read(PAGE, bar), (PAGE, False, True))
        self.assertEqual(self.read(Dragged(), bar), (bar, False, True))
        self.assertEqual(self.read(OSError("gone"), bar), (bar, False, True))

    def test_window_without_a_page(self):
        self.assertEqual(self.read(Dragged(), Dragged()), (Dragged(), True, True))


if __name__ == "__main__":
    unittest.main()
