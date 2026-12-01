"""
Automated unit tests for Gemini Window/Object Observation & Retry Dispatcher.
"""

import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import unittest
from unittest.mock import patch, MagicMock, call
import observer


class TestGeminiObserver(unittest.TestCase):
    @patch("cdp_client.dispatch_via_cdp", return_value=False)
    @patch("observer.find_and_focus_gemini_input", return_value=True)
    @patch("observer.focus_web_content_area")
    @patch("observer.find_gemini_or_browser_window")
    @patch("observer.force_foreground_window")
    @patch("observer.simulate_paste_and_enter")
    @patch("observer.observe_return")
    def test_dispatch_success_first_attempt(
        self, mock_observe_return, mock_paste, mock_force_fg, mock_find_win, mock_focus, mock_uia, mock_cdp
    ):
        """Tests successful observation, injection, and return check on first attempt."""
        mock_find_win.return_value = (12345, "Google Gemini - Microsoft Edge")
        mock_force_fg.return_value = True
        mock_observe_return.return_value = True

        status_updates = []
        def status_cb(msg, color):
            status_updates.append((msg, color))

        result = observer.dispatch_with_observation(
            prompt="테스트 프롬프트",
            target_url="https://gemini.google.com/app",
            status_callback=status_cb,
            max_retries=1
        )

        self.assertTrue(result)
        mock_force_fg.assert_called_once_with(12345)
        mock_paste.assert_called_once()
        mock_observe_return.assert_called_once_with(12345, "Google Gemini - Microsoft Edge", poll_seconds=2.0)
        self.assertTrue(any("완료" in s[0] for s in status_updates))

    @patch("cdp_client.dispatch_via_cdp", return_value=False)
    @patch("observer.find_and_focus_gemini_input", return_value=False)
    @patch("observer.focus_web_content_area")
    @patch("webbrowser.open_new_tab")
    @patch("observer.find_gemini_or_browser_window")
    @patch("observer.force_foreground_window")
    @patch("observer.simulate_paste_and_enter")
    @patch("observer.observe_return")
    def test_dispatch_retry_on_unfulfilled(
        self, mock_observe_return, mock_paste, mock_force_fg, mock_find_win, mock_browser_open, mock_focus, mock_uia, mock_cdp
    ):
        """Tests that when return observation fails, it refers to URL and retries."""
        # Attempt 1: window found, but observe_return returns False
        # Attempt 2: observe_return returns True
        mock_find_win.side_effect = [
            (12345, "Google Gemini - Microsoft Edge"),
            (12345, "Google Gemini - Microsoft Edge")
        ]
        mock_force_fg.return_value = True
        mock_observe_return.side_effect = [False, True]

        status_updates = []
        def status_cb(msg, color):
            status_updates.append((msg, color))

        result = observer.dispatch_with_observation(
            prompt="재시도 테스트 프롬프트",
            target_url="https://gemini.google.com/app",
            status_callback=status_cb,
            max_retries=1
        )

        self.assertTrue(result)
        # Should have called paste & enter twice (initial + 1 retry)
        self.assertEqual(mock_paste.call_count, 2)
        # Should contain retry/strategy switch message in status updates
        self.assertTrue(any("재시도" in s[0] or "CLICK_FALLBACK" in s[0] for s in status_updates))


if __name__ == "__main__":
    unittest.main()
