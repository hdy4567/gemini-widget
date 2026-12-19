"""
Automated unit tests for EarthWidget.
"""

import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import os
import unittest
from unittest.mock import patch
import tkinter as tk

from PIL import Image

import earth_widget
from earth_render import EarthItem


class TestEarthWidget(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        # no network in tests: no prefetch, no world map download, no first slide
        with patch.object(earth_widget.EarthWidget, "next_location"), \
             patch.object(earth_widget.EarthWidget, "_trigger_refill"), \
             patch.object(earth_widget.EarthWidget, "_load_world_map"):
            self.app = earth_widget.EarthWidget(self.root)
        # nor a larger photo: its thread outlives the window and then ends the whole run (Tcl_AsyncDelete)
        larger = patch.object(earth_widget.EarthWidget, "_load_larger_image")
        larger.start()
        self.addCleanup(larger.stop)

    def tearDown(self):
        for path in (earth_widget.SETTINGS_FILE, earth_widget.layout.LAYOUT_FILE):  # size is kept in both
            if os.path.exists(path):
                os.remove(path)
        for timer in (self.app.slide_timer, self.app.clock_timer):
            if timer:
                try:
                    self.root.after_cancel(timer)
                except Exception:
                    pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def test_latlon_to_tile_seoul(self):
        x, y = earth_widget._latlon_to_tile(37.5665, 126.9780, 12)
        self.assertGreater(x, 0)
        self.assertGreater(y, 0)

    @patch("cdp_client.ensure_cdp_browser", return_value=False)
    @patch("cdp_client.is_cdp_available", return_value=False)
    @patch("webbrowser.open_new_tab")
    def test_open_in_earth(self, mock_open, _avail, _ensure):
        import time
        self.app.current_coords = (37.5665, 126.9780)
        self.app.open_in_earth()
        time.sleep(0.15)
        mock_open.assert_called_once()
        self.assertIn("earth.google.com/web/@", mock_open.call_args[0][0])

    def test_show_item_renders_full_bleed_card(self):
        item = EarthItem("후지산", 35.3606, 138.7274, 12, country="일본", country_code="JP",
                         image=Image.new("RGB", (320, 240), (40, 90, 60)))
        self.app._show_item(item)
        self.assertEqual(self.app.current_coords, (35.3606, 138.7274))
        self.assertEqual(self.app.current_photo_ref.width(), earth_widget.WIDGET_WIDTH)
        self.assertEqual(self.app.current_photo_ref.height(), earth_widget.WIDGET_HEIGHT)
        self.assertIsNotNone(self.app.clock_timer)  # clock refresh scheduled

    def test_mouse_drag_on_grip_resizes_unless_pinned(self):
        for pinned in (False, True):
            with self.subTest(pinned=pinned):
                self.app.desktop_pinned = pinned
                self.app.set_size(earth_widget.WIDGET_WIDTH, earth_widget.WIDGET_HEIGHT)
                self.check_grip_drag(0 if pinned else 1)

    def check_grip_drag(self, moved):
        self.app._show_item(EarthItem("후지산", 35.3606, 138.7274, 12, country="일본", country_code="JP",
                                      image=Image.new("RGB", (900, 800))))
        self.root.deiconify()
        self.app._on_hover_enter()
        self.root.update()
        grip = self.app.resize_grip
        self.assertTrue(grip.winfo_ismapped())
        grip.event_generate("<ButtonPress-1>", rootx=100, rooty=100)
        grip.event_generate("<B1-Motion>", rootx=200, rooty=150)
        grip.event_generate("<ButtonRelease-1>", rootx=200, rooty=150)
        self.root.update()
        size = (earth_widget.WIDGET_WIDTH + 100 * moved, earth_widget.WIDGET_HEIGHT + 50 * moved)
        photo = self.app.current_photo_ref
        self.assertEqual((photo.width(), photo.height()), size)
        saved = self.app.load_settings()
        self.assertEqual((saved["width"], saved["height"]), size)

    def test_size_limits(self):
        self.app.set_size(1, 1)
        self.assertEqual((self.app.widget_width, self.app.widget_height), (earth_widget.MIN_W, earth_widget.MIN_H))
        self.app.set_size(9999, 9999)
        self.assertEqual((self.app.widget_width, self.app.widget_height), (earth_widget.MAX_W, earth_widget.MAX_H))

    def test_grip_stays_on_photo_corner(self):
        self.root.deiconify()
        self.app._on_hover_enter()
        for w, h in ((240, 200), (320, 284), (520, 462)):
            self.app.set_size(w, h)
            self.root.update()
            grip = self.app.resize_grip
            photo_h = h - earth_widget.earth_render.stub_height(w, h)
            self.assertEqual(grip.winfo_x() + grip.winfo_width(), w - 8)
            self.assertEqual(grip.winfo_y() + grip.winfo_height(), photo_h - 8)

    def test_flight_stub_follows_size(self):
        for w, h in ((240, 213), (520, 462)):
            self.app.set_size(w, h)
            stub = earth_widget.earth_render.stub_height(w, h)
            self.assertTrue(self.app._in_flight_stub(h - stub))
            self.assertFalse(self.app._in_flight_stub(h - stub - 1))

    @patch("webbrowser.open_new_tab")
    def test_open_flights_includes_current_location(self, mock_open):
        item = EarthItem("산토리니", 36.3932, 25.4615, 13, country="그리스", country_code="GR")
        self.app.current_item = item
        self.app.open_flights()
        mock_open.assert_called_once()
        url = mock_open.call_args[0][0]
        self.assertEqual(url, "https://www.skyscanner.co.kr/transport/flights/sel/gr/")

    def test_curated_item_has_country_code(self):
        item = self.app._curated_item()
        self.assertTrue(item.country_code, f"Missing country_code for {item.name} ({item.country})")

    def test_existing_controls_kept(self):
        for name in ("btn_pin", "btn_desktop_pin"):
            self.assertTrue(hasattr(self.app, name))
        labels = [w.cget("text") for w in self.app.header.winfo_children()]
        for text in ("✕", "—", "📌", "🌐", "🔄", "🖥"):
            self.assertIn(text, labels)

    def test_curated_names_split(self):
        self.assertEqual(earth_widget.split_curated_name("마추픽추, 페루 (UNESCO)"), ("마추픽추", "페루", True))
        self.assertEqual(earth_widget.split_curated_name("후지산, 일본"), ("후지산", "일본", False))
        for label, *_ in earth_widget.CURATED_EARTH_LOCATIONS:
            name, country, _ = earth_widget.split_curated_name(label)
            self.assertTrue(name and country, label)

    def test_clean_wiki_title(self):
        self.assertEqual(earth_widget.clean_wiki_title("애버라본 (영국 의회 선거구)"), "애버라본")
        self.assertEqual(earth_widget.clean_wiki_title("Philloki"), "Philloki")
        self.assertEqual(earth_widget.clean_wiki_title("(only parens)"), "(only parens)")

    @patch("earth_widget.random.random", return_value=0.99)       # take the random-point path
    @patch("earth_widget.earth_render.fetch_mosaic", return_value=Image.new("RGB", (320, 240)))
    @patch("earth_widget.find_wikipedia_landmark", return_value=(None, 0.0, 0.0))
    @patch("earth_widget.reverse_geocode_info",
           return_value={"place": "", "country": "", "country_code": ""})
    def test_ocean_points_fall_back_to_curated(self, mock_geo, *_):
        item = self.app._build_one_item()
        self.assertEqual(mock_geo.call_count, earth_widget.RANDOM_PICK_ATTEMPTS)
        labels = [earth_widget.split_curated_name(c[0])[0] for c in earth_widget.CURATED_EARTH_LOCATIONS]
        self.assertIn(item.name, labels)

    def test_home_defaults_to_seoul(self):
        self.assertEqual(self.app.home_code, "SEL")
        self.assertAlmostEqual(self.app.home[0], 37.5665)


if __name__ == "__main__":
    unittest.main()
