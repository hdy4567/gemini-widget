import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import json
import os
import shutil
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

import layout

DATA = {"screen": [1707, 1067], "widgets": {
    "gemini": {"x": 1337, "y": 361, "width": 320, "height": 240},
    "earth": {"x": 1344, "y": 40, "width": 320, "height": 284},
    "dev": {"x": 984, "y": 386, "width": 320, "height": 284},
    "photo": {"x": 852, "y": 8, "width": 472, "height": 361},
}}


class TestLayout(unittest.TestCase):
    def place(self, w, h):
        return {k: layout.compute(DATA, k, w, h) for k in DATA["widgets"]}

    def test_same_screen_reproduces_snapshot(self):
        self.assertEqual(self.place(1707, 1067),
                         {k: (i["x"], i["y"]) for k, i in DATA["widgets"].items()})

    def test_other_screens_keep_gaps_and_stay_visible(self):
        for w, h in ((1280, 720), (1366, 768), (1920, 1080), (2560, 1440), (3440, 1440)):
            pos = self.place(w, h)
            for k, (x, y) in pos.items():
                i = DATA["widgets"][k]
                self.assertTrue(0 <= x <= w - i["width"] and 0 <= y <= h - i["height"], (w, h, k))
                self.assertEqual((x - pos["photo"][0], y - pos["photo"][1]), (i["x"] - 852, i["y"] - 8))

    def test_tiny_screen_is_clamped(self):
        for k, (x, y) in self.place(800, 600).items():
            i = DATA["widgets"][k]
            self.assertTrue(0 <= x <= 800 - i["width"] and 0 <= y <= 600 - i["height"], k)

    def test_unknown_widget(self):
        self.assertIsNone(layout.compute(DATA, "nope", 1920, 1080))
        self.assertIsNone(layout.compute({}, "photo", 1920, 1080))


class TestSync(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        for p in (patch.dict(os.environ, {"GEMINI_WIDGET_DATA_DIR": self.dir}),
                  patch.object(layout, "LAYOUT_FILE", os.path.join(self.dir, "default_layout.json"))):
            p.start()
            self.addCleanup(p.stop)
        with open(layout.LAYOUT_FILE, "w", encoding="utf-8") as f:
            json.dump(DATA, f)

    def test_moving_one_widget_on_a_new_computer_keeps_the_others(self):
        before = {k: layout.compute(DATA, k, 1920, 1080) for k in DATA["widgets"]}
        with open(os.path.join(self.dir, "earth_settings.json"), "w", encoding="utf-8") as f:
            json.dump({"x": 1500, "y": 60}, f)
        layout.sync(1920, 1080)
        after = {k: layout.compute(layout.load(), k, 1920, 1080) for k in DATA["widgets"]}
        self.assertEqual(after, {**before, "earth": (1500, 60)})

    def test_widget_save_updates_layout(self):
        import photo_widget
        path = os.path.join(self.dir, "photo_settings.json")
        root = tk.Tk()
        try:
            with patch.object(photo_widget, "SETTINGS_FILE", path), \
                 patch.object(photo_widget.PhotoWidget, "_setup_tray"), \
                 patch.object(photo_widget.PhotoWidget, "_load_initial_images"):
                w = photo_widget.PhotoWidget(root)
                root.geometry("+200+100")
                root.update()
                w.save_settings()
        finally:
            root.destroy()
        item = layout.load()["widgets"]["photo"]
        self.assertEqual((item["x"], item["y"]), (200, 100))


if __name__ == "__main__":
    unittest.main()
