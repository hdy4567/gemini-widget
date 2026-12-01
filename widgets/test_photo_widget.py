"""
Automated unit tests for PhotoWidget and GooglePhotosPickerClient.
"""

import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import tkinter as tk
from PIL import Image
import photos_client
import photo_widget
import stamp_frames


class TestPhotoWidget(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = photo_widget.PhotoWidget(self.root)

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass
        if os.path.exists(photo_widget.SETTINGS_FILE):
            try:
                os.remove(photo_widget.SETTINGS_FILE)
            except Exception:
                pass

    def test_list_local_images_filters_extensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "a.jpg"), "w").close()
            open(os.path.join(tmp, "b.png"), "w").close()
            open(os.path.join(tmp, "c.txt"), "w").close()
            imgs = photos_client.list_local_images(tmp)
            self.assertEqual(len(imgs), 2)

    def test_next_and_prev_photo_cycles(self):
        with tempfile.TemporaryDirectory() as tmp:
            p1 = os.path.join(tmp, "1.png")
            p2 = os.path.join(tmp, "2.png")
            Image.new("RGB", (100, 100), color="purple").save(p1)
            Image.new("RGB", (100, 100), color="blue").save(p2)

            self.app.image_paths = [p1, p2]
            self.app.current_index = 0
            self.app.next_photo()
            self.assertEqual(self.app.current_index, 1)
            self.app.next_photo()
            self.assertEqual(self.app.current_index, 0)
            self.app.prev_photo()
            self.assertEqual(self.app.current_index, 1)

    @patch("photos_client.requests.post")
    def test_picker_session_error_handled(self, mock_post):
        client = photos_client.GooglePhotosPickerClient()
        client.creds = MagicMock(token="fake_token", valid=True)
        with patch.object(client, "authenticate", return_value=True):
            mock_post.return_value = MagicMock(status_code=403, text="Forbidden")
            res = client.pick_and_download_photos()
            self.assertEqual(res, [])

    def test_all_shapes_render_exact_rgba_dimensions(self):
        img = Image.new("RGB", (200, 150), color=(120, 160, 200))
        shapes = [
            "rounded", "circle", "pill", "polaroid", "flower", "hexagon", "arch", "film",
            *stamp_frames.STAMP_SHAPES,
        ]
        expected_size = (self.app.widget_width - 8, self.app.widget_height - 8)
        for shape in shapes:
            self.app.shape = shape
            out = self.app._apply_shape_mask(img)
            self.assertEqual(out.mode, "RGBA", msg=f"Shape {shape} did not return RGBA")
            self.assertEqual(out.size, expected_size, msg=f"Shape {shape} size mismatch")

    def test_protect_key_color_nudges_pure_1_1_1(self):
        img = Image.new("RGB", (4, 4), color=(1, 1, 1))
        safe = stamp_frames.protect_key_color(img)
        self.assertEqual(safe.getpixel((0, 0)), (2, 2, 2, 255))

    def test_set_shape_and_crossfade_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            p1 = os.path.join(tmp, "1.png")
            p2 = os.path.join(tmp, "2.png")
            Image.new("RGB", (120, 90), color="purple").save(p1)
            Image.new("RGB", (120, 90), color="teal").save(p2)

            self.app.image_paths = [p1, p2]
            self.app.set_shape("postmark")
            self.assertEqual(self.app.shape, "postmark")
            self.assertIsNotNone(self.app._last_rendered_img)
            self.assertIsNotNone(self.app.current_photo_ref)

            self.app.next_photo()
            self.assertEqual(self.app.current_index, 1)
            self.app._cancel_fade()


if __name__ == "__main__":
    unittest.main()
