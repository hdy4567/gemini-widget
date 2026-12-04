import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import unittest
from datetime import datetime, timezone

from PIL import Image

import earth_render as er

KEY = er.TRANSPARENT_KEY[:3]
SEOUL = (37.5665, 126.9780)


def fake_tiles(calls=None):
    """Each tile is a flat colour derived from its x/y so stitching is checkable."""
    def fetch(x, y, z):
        if calls is not None:
            calls.append((x, y, z))
        return Image.new("RGB", (256, 256), ((x * 40) % 250 + 3, (y * 40) % 250 + 3, 100))
    return fetch


class TestGeo(unittest.TestCase):
    def test_haversine_seoul_tokyo(self):
        self.assertAlmostEqual(er.haversine_km(SEOUL, (35.6762, 139.6503)), 1160, delta=15)

    def test_flight_format(self):
        self.assertEqual(er.format_flight(80), "80km · 가까운 곳")
        self.assertEqual(er.format_flight(1160), "1,160km · 약 1시간 55분")
        self.assertTrue(er.format_flight(9814).startswith("9,814km · 약 12시간"))

    def test_coords_format(self):
        self.assertEqual(er.format_coords(-13.1631, -72.545), "13.16°S 72.55°W")

    def test_nearest_timezone(self):
        self.assertEqual(er.nearest_timezone(35.36, 138.73, "JP"), "Asia/Tokyo")
        self.assertEqual(er.nearest_timezone(36.1069, -112.1129, "US"), "America/Phoenix")
        self.assertEqual(er.nearest_timezone(-13.16, -72.55), "America/Lima")

    def test_local_time(self):
        now = datetime(2026, 12, 1, 2, 56, tzinfo=timezone.utc)  # 11:56 in Seoul
        self.assertEqual(er.local_time(35.36, 138.73, "JP", now).strftime("%H:%M"), "11:56")
        self.assertEqual(er.local_time(-13.16, -72.55, "PE", now).strftime("%H:%M"), "21:56")
        self.assertEqual(er.local_time(25.11, 55.14, "AE", now).strftime("%H:%M"), "06:56")

    def test_daytime(self):
        now = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)
        self.assertTrue(er.is_daytime(126.98, now))     # Seoul noon
        self.assertFalse(er.is_daytime(-72.55, now))    # Peru night


class TestMosaic(unittest.TestCase):
    def test_mosaic_is_exact_size_without_stretching(self):
        calls = []
        img = er.fetch_mosaic(35.36, 138.73, 12, 320, 240, fake_tiles(calls))
        self.assertEqual(img.size, (320, 240))
        # a 320x240 window spans at most 3x2 tiles of 256px, depending on alignment
        self.assertTrue(2 <= len(calls) <= 6, len(calls))

    def test_missing_tile_falls_back_to_parent(self):
        calls = []
        base = fake_tiles(calls)

        def fetch(x, y, z):
            if z == 13:
                raise IOError("404")      # no imagery at this zoom
            return base(x, y, z)

        img = er.fetch_mosaic(35.36, 138.73, 13, 320, 240, fetch)
        self.assertEqual(img.size, (320, 240))
        self.assertTrue(all(z == 12 for _, _, z in calls))

    def test_all_tiles_missing_raises(self):
        def fetch(x, y, z):
            raise IOError("404")
        with self.assertRaises(IOError):
            er.fetch_mosaic(35.36, 138.73, 13, 320, 240, fetch)

    def test_mosaic_wraps_antimeridian(self):
        calls = []
        er.fetch_mosaic(0.0, 179.999, 3, 320, 240, fake_tiles(calls))
        xs = {x for x, _, _ in calls}
        self.assertIn(0, xs)      # wrapped to the first column
        self.assertIn(7, xs)      # and the last column


class TestCard(unittest.TestCase):
    def item(self, color=(40, 90, 60), **kw):
        return er.EarthItem("후지산", 35.3606, 138.7274, 12, image=Image.new("RGB", (320, 240), color),
                            country="일본", country_code="JP", **kw)

    def test_card_size_and_round_corners(self):
        card = er.render_card(self.item(), 320, 240, SEOUL)
        self.assertEqual(card.size, (320, 240))
        self.assertEqual(card.getpixel((0, 0))[:3], KEY)
        self.assertNotEqual(card.getpixel((160, 120))[:3], KEY)

    def test_dark_imagery_never_becomes_transparent(self):
        img = Image.new("RGB", (320, 240))
        img.putdata([(0, 0, 0) if (x + y) % 2 else (2, 2, 2) for y in range(240) for x in range(320)])
        card = er.render_card(er.EarthItem("x", 0, 0, 3, image=img), 320, 240, SEOUL).convert("RGB")
        inner = card.crop((30, 30, 290, 210))
        self.assertNotIn(KEY, [c for _, c in inner.getcolors(320 * 240)])

    def test_card_renders_with_and_without_world_map(self):
        world = Image.new("RGB", (512, 512), (30, 60, 120))
        for w in (None, world):
            for size in ((320, 240), (240, 180), (520, 390)):
                with self.subTest(world=w is not None, size=size):
                    card = er.render_card(self.item(unesco=True), size[0], size[1], SEOUL, world=w)
                    self.assertEqual(card.size, size)

    def test_card_without_image_still_renders(self):
        card = er.render_card(er.EarthItem("로딩", 10, 10, 10), 320, 240, SEOUL)
        self.assertEqual(card.size, (320, 240))


    def test_boarding_stub_has_side_notches(self):
        item = er.EarthItem("파리", 48.8566, 2.3522, 12, image=Image.new("RGB", (320, 240), (40, 60, 90)),
                            country="프랑스", country_code="FR", temp_c=12.4)
        out = er.render_card(item, 320, 240, SEOUL)
        out_hover = er.render_card(item, 320, 240, SEOUL, flight_hover=True)
        self.assertEqual(out.size, (320, 240))
        self.assertNotEqual(out.tobytes(), out_hover.tobytes())
        stub_h = max(34, round(44 * (240 / 240.0)))
        photo_h = 240 - stub_h
        self.assertEqual(out.getpixel((0, photo_h))[:3], KEY)
        self.assertEqual(out.getpixel((319, photo_h))[:3], KEY)


    def test_every_stub_style_renders_and_reacts_to_hover(self):
        import earth_stubs
        item = er.EarthItem("파리", 48.8566, 2.3522, 12, image=Image.new("RGB", (320, 284), (40, 60, 90)),
                            country="보스니아 헤르체고비나", country_code="FR", temp_c=12.4)
        stub_h = max(34, round(44 * (284 / 232.0)))
        for style in earth_stubs.STYLE_KEYS:
            with self.subTest(style=style):
                out = er.render_card(item, 320, 284, SEOUL, stub_style=style)
                hover = er.render_card(item, 320, 284, SEOUL, stub_style=style, flight_hover=True)
                self.assertEqual(out.size, (320, 284))
                self.assertNotEqual(out.tobytes(), hover.tobytes())
                self.assertEqual(out.getpixel((0, 284 - stub_h))[:3], KEY)  # side notch survives
        # near home and unknown style both fall back gracefully
        home = er.EarthItem("서울", 37.5665, 126.978, 12, image=Image.new("RGB", (320, 284)))
        for style in earth_stubs.STYLE_KEYS + ["nope"]:
            self.assertEqual(er.render_card(home, 320, 284, SEOUL, stub_style=style).size, (320, 284))


if __name__ == "__main__":
    unittest.main()
