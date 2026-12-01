"""
Automated unit tests for EarthWidget.
"""

import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import unittest
from unittest.mock import patch
import tkinter as tk
import earth_widget


class TestEarthWidget(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        with patch.object(earth_widget.EarthWidget, "next_location"):
            self.app = earth_widget.EarthWidget(self.root)

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass

    def test_latlon_to_tile_seoul(self):
        x, y = earth_widget._latlon_to_tile(37.5665, 126.9780, 12)
        self.assertGreater(x, 0)
        self.assertGreater(y, 0)

    @patch("earth_widget.requests.get", side_effect=Exception("No CDP"))
    @patch("webbrowser.open_new_tab")
    def test_open_in_earth(self, mock_open, mock_get):
        import time
        self.app.current_coords = (37.5665, 126.9780)
        self.app.open_in_earth()
        time.sleep(0.15)
        mock_open.assert_called_once()
        self.assertIn("earth.google.com/web/@", mock_open.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
