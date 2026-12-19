import contextlib
import unittest
from types import SimpleNamespace
from unittest import mock

import _test_env  # noqa: F401  (isolated data dir, must come first)
import browser_page as bp
from drop_target import Dragged


class Element(contextlib.nullcontext):
    def __init__(self, value="", name=""):
        super().__init__(self)
        self.texts = {bp.VALUE: value, bp.NAME: name}


class FakeAutomation(contextlib.nullcontext):
    """A browser window with an address bar (None: an app window has none) and its documents in tree order."""

    def __init__(self, bar, *documents):
        super().__init__(self)
        self.bar, self.documents, self.searched_all = bar, [Element(*d) for d in documents], False

    def window(self, hwnd):
        return Element()

    def first(self, root, prop, value):
        if prop == bp.CLASS_NAME:
            return None if self.bar is None else Element(self.bar)
        return self.documents[0] if self.documents else None

    def every(self, root, prop, value):
        self.searched_all = True
        return iter(self.documents)


class TestAddresses(unittest.TestCase):
    def test_address_bar_leaves_out_parts_and_shows_korean(self):
        for url, shown in (("https://www.example.com/", "example.com"),
                           ("https://www.example.com/a", "www.example.com/a"),
                           ("https://ko.wikipedia.org/wiki/%ED%95%9C%EA%B5%AD", "ko.wikipedia.org/wiki/한국"),
                           ("file:///C:/a%20b/x.html", "C:/a b/x.html"),
                           ("http://localhost:3000/#x", "localhost:3000/#x")):
            self.assertTrue(bp.same_address(url, shown), url)
        self.assertFalse(bp.same_address("https://example.com/a", "example.com/b"))

    def test_address_from_the_text_of_the_bar(self):
        for shown, address in (("example.com/a?b=1", "https://example.com/a?b=1"), ("http://a.kr", "http://a.kr"),
                               ("localhost:8000/x", "http://localhost:8000/x"), ("192.168.0.7", "http://192.168.0.7"),
                               ("네이버.한국/글", "https://네이버.한국/글")):
            self.assertEqual(bp.address_of(shown), address)
        for shown in ("", "날씨 서울", "chrome://settings", "python 3.12 새 기능", "메모", "user@example.com"):
            self.assertEqual(bp.address_of(shown), "", shown)


class TestReading(unittest.TestCase):
    PAGE = ("https://example.com/a", "예제")

    def setUp(self):
        self.title, self.open = "예제 - Chrome", True
        for target, name, value in ((bp, "_text", lambda element, prop: element.texts[prop]),
                                    (bp, "window_title", lambda hwnd: self.title),
                                    (bp, "user32", SimpleNamespace(IsWindow=lambda hwnd: self.open)),
                                    (bp.time, "sleep", lambda seconds: None)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def read(self, *looks, patience=0.0, glimpse=None):
        """read() of a window that answers one look after the other."""
        automation = looks[0] if len(looks) == 1 else Looks(looks)
        with mock.patch.object(bp, "_Automation", lambda: automation):
            return bp.read(1, patience, glimpse)

    def test_page_with_its_full_address_and_title(self):
        window = FakeAutomation("example.com/a", self.PAGE, ("about:srcdoc", ""))
        self.assertEqual(self.read(window), Dragged(url="https://example.com/a", title="예제"))
        self.assertFalse(window.searched_all)             # searching a long page takes a while

    def test_window_of_a_web_app_has_no_address_bar(self):
        self.assertEqual(self.read(FakeAutomation(None, self.PAGE)).url, "https://example.com/a")

    def test_developer_tools_beside_the_page(self):
        tools = ("devtools://devtools/bundled/x.html", "DevTools")
        self.assertEqual(self.read(FakeAutomation("example.com/a", tools, self.PAGE)).title, "예제")

    def test_active_half_of_a_split_view(self):
        other = ("https://other.example/", "다른 쪽")
        self.assertEqual(self.read(FakeAutomation("example.com/a", other, self.PAGE)).title, "예제")

    def test_address_bar_the_user_is_typing_in(self):
        self.assertEqual(self.read(FakeAutomation("날씨", self.PAGE)).url, "https://example.com/a")

    def test_pages_of_the_browser_itself_have_no_address(self):
        for bar, url in (("", "chrome://new-tab-page/"), ("chrome://settings", "chrome://settings/"),
                         ("", "about:blank")):
            self.assertFalse(self.read(FakeAutomation(bar, (url, "새 탭")), patience=5))

    def test_page_that_could_not_be_loaded(self):
        failed = FakeAutomation("example.com/a", ("chrome-error://chromewebdata/", "example.com"))
        self.assertEqual(self.read(failed, patience=5).url, "https://example.com/a")

    def test_waits_until_the_browser_describes_its_page(self):
        silent = FakeAutomation("example.com/a")
        self.assertEqual(self.read(silent, silent, FakeAutomation("example.com/a", self.PAGE), patience=5).title, "예제")

    def test_address_bar_must_do_when_the_page_stays_silent(self):
        self.assertEqual(self.read(FakeAutomation("example.com/a")), Dragged(url="https://example.com/a"))
        self.assertFalse(self.read(FakeAutomation("")))


    def test_first_look_already_tells_what_the_bars_say(self):
        glimpses = []
        silent, typing = FakeAutomation("example.com/a"), FakeAutomation("날씨 서울")
        for title in ("예제 - Chrome", "예제 - Google Chrome", "예제 - Chrome – 회사", "예제 - Microsoft\u200b Edge", "예제 - Whale"):
            self.title = title
            self.read(silent, silent, FakeAutomation("example.com/a", self.PAGE), patience=5, glimpse=glimpses.append)
            self.assertEqual(glimpses, [Dragged(url="https://example.com/a", title="예제")], title)     # once
            glimpses.clear()
        self.read(typing, glimpse=glimpses.append)
        self.assertEqual(glimpses, [Dragged()])

    def test_window_that_is_gone_is_not_waited_for(self):
        glimpses = []
        self.open = False
        self.assertFalse(self.read(FakeAutomation("example.com/a"), patience=1e9, glimpse=glimpses.append))
        self.assertTrue(glimpses[0])


class Looks(contextlib.nullcontext):
    """The same window at several moments: every window() is the next one."""

    def __init__(self, moments):
        super().__init__(self)
        self._moments, self._now = iter(moments), None

    def window(self, hwnd):
        self._now = next(self._moments)
        return self._now.window(hwnd)

    def first(self, *args):
        return self._now.first(*args)

    def every(self, *args):
        return self._now.every(*args)


if __name__ == "__main__":
    unittest.main()
