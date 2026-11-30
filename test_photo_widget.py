"""
Automated unit tests for PhotoWidget and GooglePhotosPickerClient.
"""

import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import tkinter as tk
from PIL import Image
import photos_client
import photo_widget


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


if __name__ == "__main__":
    unittest.main()
