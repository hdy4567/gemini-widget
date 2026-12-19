import os
import unittest

import _test_env  # noqa: F401  (isolated data dir, must come first)
from PIL import Image, ImageChops

import orca_render as art

ICON = Image.new("RGBA", (33, 33), (255, 200, 0, 255))
ROWS = [art.Row(str(i), f"할 일 {i}", rf"C:\폴더\{i}", ICON) for i in range(7)]


def view(**more):
    return art.View(label="Orca 할 일  7", title="폴더나 바로가기를 놓으세요", detail="원본은 그대로, 주소만 할 일로 가요", **more)


class TestPicture(unittest.TestCase):
    def test_size_follows_card_and_scale(self):
        for width, height, scale in ((320, 284, 1.0), (320, 284, 1.5), (300, 202, 1.25), (800, 600, 2.0)):
            image, _ = art.render(view(width=width, height=height, rows=ROWS, controls=True), scale)
            self.assertEqual(image.size, (round(width * scale), round(height * scale)))

    def test_only_the_corners_are_transparent(self):
        image, _ = art.render(view(rows=ROWS, spy=1.0, splash=0.4, controls=True), 1.5)
        w, h = image.size
        self.assertEqual([image.getpixel(p) for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))], [art.KEY] * 4)
        inside = image.crop((30, 0, w - 30, h))
        self.assertNotIn(art.KEY, [color for _, color in inside.getcolors(inside.size[0] * inside.size[1])])

    def test_every_state_draws(self):
        for more in ({"online": False}, {"spy": 0.4, "lean": -1.0, "nod": 5}, {"spy": 1.0, "lean": 1.0, "splash": 0.99},
                     {"rows": [art.Row("a", "", "", None, "넣는 중이에요", 1.0)]}, {"empty": "할 일이 비어 있어요"},
                     {"rows": [art.Row("a", "x" * 300, "https://" + "y" * 300, ICON, leaving=0.5)], "hot": "done:a"},
                     {"alert": True, "action": "Orca 켜기", "hot": "action"}):
            art.render(view(**more), 1.5)

    def test_orca_is_gone_when_the_app_is_closed(self):
        there, gone = (art.render(view(online=online), 1.0)[0].getpixel((art.WIDTH - art.ORCA_MARGIN, 90))
                       for online in (True, False))
        self.assertLess(sum(there), 120)
        self.assertGreater(sum(gone), 250)

    def test_text_layer_is_reused_until_the_text_changes(self):
        painter, v = art.Painter(), view(rows=ROWS)
        painter.render(v, 1.0)
        layer = painter._layer
        v.phase += 1
        painter.render(v, 1.0)
        self.assertIs(painter._layer, layer)
        v.title = "할 일에 넣었어요"
        painter.render(v, 1.0)
        self.assertIsNot(painter._layer, layer)

    def test_animation_only_redraws_the_upper_part_and_gives_the_same_picture(self):
        painter, v = art.Painter(), view(rows=ROWS, controls=True, spy=0.1, swell=1.0)
        whole, hits = painter.update(v, 1.5)
        self.assertEqual(whole.size, (480, 426))
        v.phase, v.spy, v.splash = 2.0, 0.45, 0.3
        part, same_hits = painter.update(v, 1.5)
        self.assertEqual((part.size, same_hits), ((480, round(art.SCENE_H * 1.5)), hits))
        whole.paste(part, (0, 0))
        self.assertIsNone(ImageChops.difference(whole, art.render(v, 1.5)[0]).getbbox())

    def test_a_new_hour_redraws_the_whole_card(self):
        painter, v = art.Painter(), view(rows=ROWS, hour=17)
        painter.update(v, 1.5)
        v.hour = 18
        image, _ = painter.update(v, 1.5)
        self.assertEqual(image.size, (480, 426))
        self.assertIsNone(ImageChops.difference(image, art.render(v, 1.5)[0]).getbbox())

    def test_every_hour_looks_different_at_every_size(self):
        for width, height, scale in ((300, 202, 1.0), (358, 312, 1.5), (800, 1000, 1.0)):
            pictures = {art.render(view(width=width, height=height, hour=hour), scale)[0].tobytes()
                        for hour in range(24)}
            self.assertEqual(len(pictures), 24)


class TestHits(unittest.TestCase):
    def test_visible_rows_have_a_row_and_a_circle(self):
        _, hits = art.render(view(rows=ROWS, scroll=2), 1.5)
        self.assertEqual([k for _, k in hits], [f"{kind}:{i}" for i in range(2, 6) for kind in ("row", "done")])
        self.assertEqual(art.hit(hits, 60, art.LIST_TOP + 5), "row:2")
        self.assertEqual(art.hit(hits, art.WIDTH - 28, art.LIST_TOP + art.ROW_H + 5), "done:3")
        self.assertEqual(art.hit(hits, 60, 20), "")

    def test_waiting_rows_cannot_be_ticked_off(self):
        _, hits = art.render(view(rows=[art.Row("wait:x", "a", "b", note="넣는 중이에요")]), 1.0)
        self.assertEqual([k for _, k in hits], ["row:wait:x"])

    def test_resize_grip_never_covers_a_row(self):
        for height in range(art.MIN_H, 500, 7):
            v = view(rows=ROWS, controls=True, height=height)
            _, hits = art.render(v, 1.0)
            rows = [box for box, key in hits if key.startswith("row:")]
            grips = [box for box, key in hits if key == "grip"]
            self.assertEqual(len(rows), min(len(ROWS), art.visible_rows(height)))
            for x0, y0, x1, y1 in rows:
                for a0, b0, a1, b1 in grips:
                    self.assertFalse(x0 < a1 and a0 < x1 and y0 < b1 and b0 < y1, height)

    def test_controls_and_action(self):
        _, hits = art.render(view(controls=True, action="되돌리기"), 1.5)
        self.assertEqual({k for _, k in hits}, {"action", "pin", "next", "top", "close", "grip"})
        _, hits = art.render(view(controls=True, pinned=True), 1.5)
        self.assertEqual({k for _, k in hits}, {"pin", "next", "top", "close"})
        self.assertEqual([k for _, k in hits][:2], ["pin", "next"])
        _, hits = art.render(view(controls=True, action="되돌리기", spy=1.0), 1.5)      # the orca's head is there
        self.assertEqual({k for _, k in hits}, {"action"})


class TestText(unittest.TestCase):
    @staticmethod
    def fit(text, width):
        return art.fit_address(text, len, width)

    def test_path_loses_whole_folders_from_the_middle(self):
        path = r"~\STM32CubeIDE\workspace_2.2.0\IamTest\gemini-widget"
        self.assertEqual(self.fit(path, 99), path)
        self.assertEqual(self.fit(path, 45), r"~\…\workspace_2.2.0\IamTest\gemini-widget")
        self.assertEqual(self.fit(path, 20), r"~\…\gemini-widget")
        self.assertEqual(self.fit(path, 8), "gemini-…")

    def test_web_address_loses_its_end(self):
        self.assertEqual(self.fit("saramin.co.kr/zf_user/jobs", 16), "saramin.co.kr/z…")

    def test_address_without_the_obvious_parts(self):
        self.assertEqual(art.short_address("https://www.youtube.com/"), "youtube.com")
        self.assertEqual(art.short_address(os.path.join(os.path.expanduser("~"), "작업")), r"~\작업")
        self.assertEqual(art.short_address(r"D:\작업"), r"D:\작업")

    def test_backslash_is_not_drawn_as_a_won_sign(self):
        face = art._Face(9, 1.5)
        self.assertEqual([font is face.latin for _, font in face._runs(r"C:\한글")], [False, True, False])


if __name__ == "__main__":
    unittest.main()
