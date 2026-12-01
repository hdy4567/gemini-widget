import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timezone

from PIL import Image

import photos_client
import travel_frames
from stamp_frames import TRANSPARENT_KEY

KEY = TRANSPARENT_KEY[:3]
W, H = 312, 232


def make_photo(folder, name, day, color=(30, 120, 200)):
    p = os.path.join(folder, name)
    Image.new("RGB", (640, 480), color).save(p)
    ts = datetime(2026, 11, day, 12).timestamp()
    os.utime(p, (ts, ts))
    return p


class TestTravelFrames(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.paths = [make_photo(self.dir, f"p{i}.jpg", 28 + i) for i in range(3)]

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_all_shapes_render_at_all_sizes(self):
        img = Image.open(self.paths[0])
        for shape in travel_frames.TRAVEL_SHAPES:
            for w, h in ((W, H), (232, 172), (512, 382)):
                with self.subTest(shape=shape, size=(w, h)):
                    out = travel_frames.render(shape, img, w, h, path=self.paths[0], all_paths=self.paths)
                    self.assertEqual(out.size, (w, h))
                    self.assertEqual(out.getpixel((0, 0))[:3], KEY)           # rounded corner cut
                    self.assertNotEqual(out.getpixel((w // 2, h // 3))[:3], KEY)

    def test_trip_day_counts_from_earliest_photo(self):
        self.assertEqual(travel_frames.trip_day(self.paths[0], self.paths), 1)
        self.assertEqual(travel_frames.trip_day(self.paths[2], self.paths), 3)

    def test_near_black_photo_never_produces_key_pixels(self):
        # A 0/2 checkerboard averages to exactly (1,1,1) when resampled.
        p = make_photo(self.dir, "dark.jpg", 28)
        img = Image.new("RGB", (640, 480))
        img.putdata([(0, 0, 0) if (x + y) % 2 else (2, 2, 2) for y in range(480) for x in range(640)])
        for shape in travel_frames.TRAVEL_SHAPES:
            with self.subTest(shape=shape):
                out = travel_frames.render(shape, img, W, H, path=p, all_paths=[p]).convert("RGB")
                inner = out.crop((30, 30, W - 30, H - 30))
                self.assertNotIn(KEY, [c for _, c in inner.getcolors(W * H)])

    def test_boarding_pass_has_side_notches(self):
        out = travel_frames.render("boarding", Image.open(self.paths[0]), W, H, path=self.paths[0])
        stub_top = H - round(62 * min(W, H) / 232)
        self.assertEqual(out.getpixel((1, stub_top))[:3], KEY)
        self.assertEqual(out.getpixel((W - 2, stub_top))[:3], KEY)


class TestCaptureTime(unittest.TestCase):
    def test_parse_create_time(self):
        ts = photos_client.parse_create_time("2026-11-30T08:15:02.123Z")
        self.assertEqual(datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M"), "2026-11-30 08:15")
        self.assertIsNone(photos_client.parse_create_time(None))
        self.assertIsNone(photos_client.parse_create_time("garbage"))

    def test_capture_time_stamped_on_file(self):
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, "x.jpg")
            Image.new("RGB", (10, 10)).save(p)
            photos_client._stamp_capture_time(p, "2025-07-14T03:00:00Z")
            expected = datetime(2025, 7, 14, 3, tzinfo=timezone.utc).timestamp()
            self.assertEqual(int(os.path.getmtime(p)), int(expected))
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
