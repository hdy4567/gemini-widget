"""
Automated unit tests for GeminiWidget and Observer/Retry Dispatcher.
"""

import unittest
from unittest.mock import patch, MagicMock
import tkinter as tk
import widget
import observer


class TestGeminiWidget(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = widget.GeminiWidget(self.root)

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass

    def test_aspect_ratio_and_dimensions(self):
        """Verify 4:3 aspect ratio."""
        width = widget.WIDGET_WIDTH
        height = widget.WIDGET_HEIGHT
        self.assertEqual(width, 320)
        self.assertEqual(height, 240)
        self.assertAlmostEqual(width / height, 4.0 / 3.0, places=2)

    @patch("observer.dispatch_with_observation")
    def test_submit_prompt_empty(self, mock_dispatch):
        """Empty or placeholder submission should NOT trigger dispatch."""
        self.app.text_input.delete("1.0", "end")
        self.app.submit_prompt()
        mock_dispatch.assert_not_called()

        self.app.text_input.insert("1.0", self.app.placeholder_text)
        self.app.submit_prompt()
        mock_dispatch.assert_not_called()

    @patch("threading.Thread")
    @patch.object(widget.GeminiWidget, "copy_to_clipboard")
    def test_submit_prompt_valid(self, mock_copy, mock_thread):
        """Valid prompt should copy to clipboard and start observer thread."""
        test_text = "오늘 주요 IT 뉴스 요약해줘"
        self.app.text_input.delete("1.0", "end")
        self.app.text_input.insert("1.0", test_text)

        self.app.submit_prompt()

        mock_copy.assert_called_once_with(test_text)
        mock_thread.assert_called_once()

    def test_toggle_pin(self):
        """Pin toggle should flip always_on_top flag."""
        initial = self.app.always_on_top
        self.app.toggle_pin()
        self.assertEqual(self.app.always_on_top, not initial)
        self.app.toggle_pin()
        self.assertEqual(self.app.always_on_top, initial)


class TestObserverLogic(unittest.TestCase):
    @patch("observer.webbrowser.open_new_tab")
    @patch("observer.find_gemini_or_browser_window")
    @patch("observer.force_foreground_window")
    @patch("observer.simulate_paste_and_enter")
    @patch("observer.observe_return")
    def test_dispatch_success_first_try(
        self, mock_return, mock_paste, mock_fg, mock_find, mock_browser
    ):
        """When window is found and return is observed on first attempt."""
        mock_find.return_value = (12345, "Google Gemini - Edge")
        mock_return.return_value = True

        status_logs = []
        result = observer.dispatch_with_observation(
            prompt="테스트 질문",
            status_callback=lambda msg, col: status_logs.append(msg),
            max_retries=1
        )

        self.assertTrue(result)
        mock_fg.assert_called_with(12345)
        mock_paste.assert_called_once()
        self.assertTrue(any("완료" in log for log in status_logs))

    @patch("observer.webbrowser.open_new_tab")
    @patch("observer.find_gemini_or_browser_window")
    @patch("observer.force_foreground_window")
    @patch("observer.simulate_paste_and_enter")
    @patch("observer.observe_return")
    def test_dispatch_retry_on_unobserved(
        self, mock_return, mock_paste, mock_fg, mock_find, mock_browser
    ):
        """When first attempt fails, it must refer to URL and retry."""
        mock_find.return_value = (12345, "Google Gemini - Edge")
        # First attempt fails, second succeeds
        mock_return.side_effect = [False, True]

        status_logs = []
        result = observer.dispatch_with_observation(
            prompt="재시도 테스트",
            status_callback=lambda msg, col: status_logs.append(msg),
            max_retries=1
        )

        self.assertTrue(result)
        # Should have retried by calling open_new_tab
        mock_browser.assert_called_with("https://gemini.google.com/app")
        self.assertEqual(mock_paste.call_count, 2)
        self.assertTrue(any("재전송" in log for log in status_logs))


if __name__ == "__main__":
    unittest.main()
