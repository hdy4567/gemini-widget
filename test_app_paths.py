import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import json
import os
import shutil
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

import app_paths


class TestAppPaths(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.code = tempfile.mkdtemp()
        self.env = patch.dict(os.environ, {"GEMINI_WIDGET_DATA_DIR": self.data})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.data, ignore_errors=True)
        shutil.rmtree(self.code, ignore_errors=True)

    def test_same_file_regardless_of_code_folder(self):
        with patch.object(app_paths, "APP_DIR", self.code):
            a = app_paths.data_file("photo_settings.json")
        with patch.object(app_paths, "APP_DIR", tempfile.gettempdir()):
            b = app_paths.data_file("photo_settings.json")
        self.assertEqual(a, b)
        self.assertEqual(os.path.dirname(a), self.data)

    def test_legacy_settings_migrated_once(self):
        legacy = os.path.join(self.code, "photo_settings.json")
        with open(legacy, "w", encoding="utf-8") as f:
            json.dump({"x": 111, "y": 222}, f)
        with patch.object(app_paths, "APP_DIR", self.code):
            path = app_paths.data_file("photo_settings.json")
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["x"], 111)
            # the shared copy wins afterwards; a changed legacy file is ignored
            with open(legacy, "w", encoding="utf-8") as f:
                json.dump({"x": 999, "y": 999}, f)
            with open(app_paths.data_file("photo_settings.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["x"], 111)

    def test_pid_files_are_not_migrated(self):
        open(os.path.join(self.code, "photo_widget.pid"), "w").close()
        with patch.object(app_paths, "APP_DIR", self.code):
            self.assertFalse(os.path.exists(app_paths.data_file("photo_widget.pid", migrate=False)))


class TestPhotoWidgetPositionRestore(unittest.TestCase):
    def test_position_survives_restart(self):
        import photo_widget
        with open(photo_widget.SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"x": 321, "y": 123, "desktop_pinned": False}, f)
        root = tk.Tk()
        try:
            with patch.object(photo_widget.PhotoWidget, "_setup_tray"), \
                 patch.object(photo_widget.PhotoWidget, "_load_initial_images"):
                photo_widget.PhotoWidget(root)
            root.update_idletasks()
            self.assertEqual((root.winfo_x(), root.winfo_y()), (321, 123))
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
