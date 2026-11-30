"""
Automated unit tests for GeminiWidget logic.
"""

import unittest
from unittest.mock import patch, MagicMock
import tkinter as tk
import widget


class TestGeminiWidget(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        # Prevent window from showing during tests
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

    @patch("webbrowser.open_new_tab")
    def test_submit_prompt_empty(self, mock_web_open):
        """Empty or placeholder submission should NOT open browser."""
        self.app.text_input.delete("1.0", "end")
        self.app.submit_prompt()
        mock_web_open.assert_not_called()

        self.app.text_input.insert("1.0", self.app.placeholder_text)
        self.app.submit_prompt()
        mock_web_open.assert_not_called()

    @patch("webbrowser.open_new_tab")
    @patch.object(widget.GeminiWidget, "copy_to_clipboard")
    def test_submit_prompt_valid(self, mock_copy, mock_web_open):
        """Valid prompt should copy to clipboard and open Gemini URL."""
        test_text = "오늘 주요 IT 뉴스 요약해줘"
        self.app.text_input.delete("1.0", "end")
        self.app.text_input.insert("1.0", test_text)

        self.app.submit_prompt()

        mock_copy.assert_called_once_with(test_text)
        mock_web_open.assert_called_once_with("https://gemini.google.com/app")

    def test_toggle_pin(self):
        """Pin toggle should flip always_on_top flag."""
        initial = self.app.always_on_top
        self.app.toggle_pin()
        self.assertEqual(self.app.always_on_top, not initial)
        self.app.toggle_pin()
        self.assertEqual(self.app.always_on_top, initial)


if __name__ == "__main__":
    unittest.main()
