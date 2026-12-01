import unittest

from PIL import Image

import craft_frames
import stamp_frames

KEY = stamp_frames.TRANSPARENT_KEY[:3]
W, H = 312, 232  # drawable area of the default 320x240 widget


def solid(color=(200, 30, 30)):
    return Image.new("RGB", (800, 600), color)


class TestPostmarkLayout(unittest.TestCase):
    def test_postmark_margins_at_default_size(self):
        img = stamp_frames.render_postmark(solid(), W, H, date="", value="")
        px = img.load()
        cx, cy = W // 2, H // 2
        red = (200, 30, 30)
        self.assertEqual(px[cx, 14][:3], red)               # top: 13px
        self.assertNotEqual(px[cx, 11][:3], red)
        self.assertEqual(px[14, cy][:3], red)               # left: 13px
        self.assertNotEqual(px[11, cy][:3], red)
        self.assertEqual(px[cx, H - 21][:3], red)           # bottom: 19px
        self.assertNotEqual(px[cx, H - 18][:3], red)

    def test_postmark_layout_differs_from_plain_stamp(self):
        stamp = stamp_frames.render_stamp(solid(), W, H, date="", value="").load()
        post = stamp_frames.render_postmark(solid(), W, H, date="", value="").load()
        # plain stamp's photo runs to y=H-18 (17px bottom), postmark stops at 19px
        self.assertEqual(stamp[W // 2, H - 19][:3], (200, 30, 30))
        self.assertNotEqual(post[W // 2, H - 19][:3], (200, 30, 30))

    def test_postmark_switches_to_white_ink_on_dark_photo(self):
        dark_img = stamp_frames.render_postmark(solid((10, 10, 15)), W, H, date="2026.12.01", value="430")
        # Postmark region near top-left of photo should contain bright white-ink pixels (>150)
        s = min(W, H)
        pad = max(12, round(13 * (s / 232.0)))
        cx = int(pad + s * 0.17)
        cy = int(pad + s * 0.15)
        r = int(s * 0.16)
        region = dark_img.crop((cx - r, cy - r, cx + r, cy + r)).convert("L")
        self.assertGreater(max(getattr(region, "get_flattened_data", region.getdata)()), 150)


class TestCraftFrames(unittest.TestCase):
    def test_all_shapes_render_at_widget_size(self):
        for shape in craft_frames.CRAFT_SHAPES:
            for w, h in ((W, H), (232, 172), (512, 382)):
                with self.subTest(shape=shape, size=(w, h)):
                    img = craft_frames.render(shape, solid(), w, h, path=None, index=3)
                    self.assertEqual(img.size, (w, h))
                    self.assertEqual(img.mode, "RGBA")
                    self.assertNotEqual(img.getpixel((w // 2, h // 2))[:3], KEY)

    def test_cutouts_are_transparent(self):
        tag = craft_frames.render("tag", solid(), W, H)
        self.assertEqual(tag.getpixel((0, 0))[:3], KEY)                   # chamfered corner
        hx = round(38) // 2 + 1
        self.assertEqual(tag.getpixel((hx, H // 2))[:3], KEY)             # string hole

        ticket = craft_frames.render("ticket", solid(), W, H)
        self.assertEqual(ticket.getpixel((W - 40, 1))[:3], KEY)            # top notch

    def test_black_photo_pixels_do_not_become_transparent(self):
        img = craft_frames.render("ticket", solid((1, 1, 1)), W, H)
        self.assertNotEqual(img.getpixel((W // 2, H // 2))[:3], KEY)


if __name__ == "__main__":
    unittest.main()
