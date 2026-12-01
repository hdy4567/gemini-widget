"""
Automated unit tests for GeminiWidget logic, settings persistence, and tray behavior.
"""

import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import os
import unittest
from unittest.mock import patch, MagicMock
import tkinter as tk
import widget


class TestGeminiWidget(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        # Mock tray setup to avoid background threads during tests
        with patch.object(widget.GeminiWidget, "_setup_tray"):
            self.app = widget.GeminiWidget(self.root)

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass
        # Clean up test settings file if generated
        if os.path.exists(widget.SETTINGS_FILE):
            try:
                os.remove(widget.SETTINGS_FILE)
            except Exception:
                pass

    def test_aspect_ratio_and_dimensions(self):
        """Verify dimensions and 4:3 aspect ratio."""
        self.assertEqual(widget.WIDGET_WIDTH, 320)
        self.assertEqual(widget.WIDGET_HEIGHT, 240)
        self.assertAlmostEqual(widget.WIDGET_WIDTH / widget.WIDGET_HEIGHT, 4.0 / 3.0, places=2)

    @patch("observer.dispatch_with_observation")
    def test_submit_prompt_empty(self, mock_dispatch):
        """Empty submission should NOT start dispatch."""
        self.app.text_input.delete("1.0", "end")
        self.app.submit_prompt()
        mock_dispatch.assert_not_called()

    @patch("threading.Thread")
    def test_submit_prompt_with_api_key(self, mock_thread):
        """When API key is present, should start Web API request thread."""
        self.app.api_client.api_key = "dummy_test_api_key"
        self.app.text_input.delete("1.0", "end")
        self.app.text_input.insert("1.0", "오늘 할일 알려줘")

        self.app.submit_prompt()

        mock_thread.assert_called_once()

    @patch("threading.Thread")
    @patch.object(widget.GeminiWidget, "copy_to_clipboard")
    def test_submit_prompt_without_api_key_fallback(self, mock_copy, mock_thread):
        """When API key is missing, should copy prompt and start observer thread."""
        self.app.api_client.api_key = ""
        test_text = "오늘 날씨 어때?"
        self.app.text_input.delete("1.0", "end")
        self.app.text_input.insert("1.0", test_text)

        self.app.submit_prompt()

        mock_copy.assert_called_once_with(test_text)
        mock_thread.assert_called_once()

    def test_toggle_pin(self):
        """Pin toggle should flip always_on_top flag and update settings."""
        initial = self.app.always_on_top
        self.app.toggle_pin()
        self.assertEqual(self.app.always_on_top, not initial)
        self.app.toggle_pin()
        self.assertEqual(self.app.always_on_top, initial)

    def test_hide_to_tray_and_restore(self):
        """Hiding to tray should withdraw window without destroying."""
        self.app.hide_to_tray()
        # Window state should be withdrawn
        self.assertEqual(self.root.state(), "withdrawn")

        self.app._restore_window()
        self.assertIn(self.root.state(), ("normal", "iconic"))

    def test_settings_persistence(self):
        """Settings should save to disk and reload properly."""
        self.app.always_on_top = False
        self.app.save_settings()

        loaded = self.app.load_settings()
        self.assertFalse(loaded["always_on_top"])

    def test_tray_icon_generation(self):
        """Dynamic tray icon image should generate with correct dimensions."""
        if widget.HAS_PYSTRAY:
            img = widget.create_tray_icon_image()
            self.assertEqual(img.size, (64, 64))
            self.assertEqual(img.mode, "RGBA")


if __name__ == "__main__":
    unittest.main()
