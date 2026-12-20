import os
import unittest
from unittest import mock

import _test_env  # noqa: F401  (isolated data dir, must come first)
from PIL import Image, ImageChops

import orca_render as art

ICON = Image.new("RGBA", (33, 33), (255, 200, 0, 255))
ROWS = [art.Row(str(i), f"할 일 {i}", rf"C:\폴더\{i}", ICON) for i in range(7)]


def view(rows=(), sections=None, **more):
    """A card with these sections, or with one section that holds `rows`."""
    sections = [art.Section("todo", "할 일", list(rows))] if sections is None else sections
    return art.View(label="Orca 브릿지", title="폴더나 바로가기를 놓으세요", detail="원본은 그대로, 주소만 할 일로 가요",
                    sections=sections, **more)


def board(todo=0, doing=0, done=0, **more):
    """A card with that many rows in each column; the finished ones are folded away."""
    rows = [art.Row(f"{i}", f"카드 {i}", rf"C:\폴더\{i}", ICON) for i in range(todo + doing + done)]
    return view(sections=[art.Section("todo", "할 일", rows[:todo]),
                          art.Section("in-progress", "진행 중", rows[todo:todo + doing]),
                          art.Section("completed", "완료", rows[todo + doing:], folded=True)], **more)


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
        long = art.Row("a", "x" * 300 + " · " + "z" * 300, "https://" + "y" * 300, ICON, leaving=0.5)
        waiting = art.Row("b", "", "", None, "넣는 중이에요", 1.0)
        for more in ({"online": False}, {"spy": 0.4, "lean": -1.0, "nod": 5}, {"spy": 1.0, "lean": 1.0, "splash": 0.99},
                     {"sections": []}, {"rows": [waiting]}, {"rows": [waiting, long, *ROWS]},
                     {"rows": [long], "hot": "done:a"}, {"alert": True, "action": "Orca 켜기", "hot": "action"}):
            art.render(view(**more), 1.5)

    def test_circle_shows_how_far_a_card_is_and_what_a_click_makes_of_it(self):
        def circle(**more):
            image, hits = art.render(view(rows=[art.Row("a", "", "", **more.pop("row", {}))], **more), 2.0)
            return image.crop([round(v * 2) for v in next(box for box, key in hits if key == "done:a")]).tobytes()

        steps = [circle(row={"progress": p}) for p in (0, 0.5, 0.75, 1)]
        self.assertEqual(len(set(steps)), 4)
        hovered = [circle(row={"progress": p}, hot="done:a") for p in (0, 0.5, 0.75, 1)]
        self.assertEqual(len(set(hovered)), 2)              # ticked; a finished one becomes open again

    def test_label_of_a_row_takes_its_room_from_the_name(self):
        def drawn(height, **row):
            with mock.patch.object(art._Face, "draw", autospec=True) as draw:
                art.render(view(rows=[art.Row("a", "이름" * 30, "https://" + "y" * 90, progress=0.5, **row)] * 2,
                                height=height), 1.5)
            return [call.args[4] for call in draw.call_args_list]

        for height in (202, 400):                           # only names, and names with addresses
            bare = next(text for text in drawn(height) if text.startswith("이름"))
            for tone in ("call", *art.DOTS):
                texts = drawn(height, tag="작업 중 2", tone=tone)
                self.assertIn("작업 중 2", texts)
                name = next(text for text in texts if text.startswith("이름"))
                self.assertTrue(name.endswith("…") and len(name) < len(bare), (height, tone, name))

    def test_new_label_is_drawn_at_once(self):
        painter, card = art.Painter(), view(rows=[art.Row("a", "과제", "")])
        pictures = [painter.update(card, 1.0)[0].tobytes()]
        for tag, tone in (("작업 중", "busy"), ("작업 중", "new"), ("답 기다림", "call"), ("", "")):
            card.sections = [art.Section("todo", "할 일", [art.Row("a", "과제", "", tag=tag, tone=tone)])]
            pictures.append(painter.render(card, 1.0)[0].tobytes())
        self.assertEqual(len(set(pictures[1:])), 4)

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


class TestList(unittest.TestCase):
    """Which lines of the list are shown, and how high the rows are."""

    def shown(self, v):
        return [key for _, key in art.render(v, 1.0)[1] if key.startswith(("row:", "head:"))]

    def test_whole_board_fits_the_usual_card(self):
        v = board(doing=5, done=1, width=358, height=312)
        self.assertEqual(art.last_scroll(v), 0)
        self.assertEqual(self.shown(v), ["head:in-progress", *(f"row:{i}" for i in range(5)), "head:completed"])

    def test_rows_lose_their_address_before_the_list_has_to_scroll(self):
        heights = [art.row_height(board(doing=n, height=312)) for n in range(12)]
        self.assertEqual(heights[:4], [art.ROW_H] * 4)
        self.assertEqual(heights[4], art.SLIM_H[1])
        self.assertEqual(heights[4:], sorted(heights[4:], reverse=True))
        self.assertEqual(heights[-1], art.SLIM_H[0])

    def test_folded_rows_are_counted_but_not_listed(self):
        v = board(todo=1, done=3)
        self.assertEqual([row.key for row in v.rows], ["0"])
        self.assertEqual(self.shown(v), ["head:todo", "row:0", "head:completed"])
        v.sections[2].folded = False
        self.assertEqual(len(v.rows), 4)

    def test_last_scroll_position_shows_the_end_and_wastes_no_line(self):
        for height in range(art.MIN_H, 500, 7):
            for rows in (0, 1, 5, 9, 30):
                v = board(todo=2, doing=rows, done=1, height=height)
                v.scroll = art.last_scroll(v)
                self.assertEqual(self.shown(v)[-1], "head:completed", (height, rows))
                if v.scroll:
                    v.scroll -= 1
                    self.assertNotIn("head:completed", self.shown(v), (height, rows))

    def test_scrolling_to_a_line_moves_no_further_than_needed(self):
        v = board(todo=2, doing=9, done=1)
        for key, start in (("4", 0), ("10", 0), ("1", 9), ("in-progress", 9), ("completed", 3), ("missing", 4)):
            v.scroll = start
            v.scroll = art.scroll_to(v, key)
            kind = "head:" if key in ("in-progress", "completed") else "row:"
            self.assertTrue(key == "missing" or kind + key in self.shown(v), key)
            if key in ("4", "missing"):
                self.assertEqual(v.scroll, start)          # was visible already, or is nowhere


    def test_scrollbar_is_there_only_when_needed_and_stays_in_the_margin(self):
        self.assertIsNone(art.bar_span(board(doing=3, height=312)))
        for height in range(art.MIN_H, 500, 7):
            v = board(todo=2, doing=30, done=1, height=height, controls=True)
            for v.scroll in (0, art.last_scroll(v)):
                top, length, travel = art.bar_span(v)
                self.assertGreaterEqual(length, 26)
                self.assertAlmostEqual(top, art.LIST_TOP + (travel if v.scroll else 0))
                _, hits = art.render(v, 1.0)
                bar = next(box for box, key in hits if key == "bar")
                self.assertGreaterEqual(bar[0], max(box[2] for box, key in hits if key.startswith("row:")))
                self.assertLessEqual(bar[3], min(box[1] for box, key in hits if key == "grip"))


class TestHits(unittest.TestCase):
    def test_visible_rows_have_a_row_and_a_circle(self):
        _, hits = art.render(view(rows=ROWS, scroll=3, height=202), 1.5)
        self.assertEqual([k for _, k in hits], [f"{kind}:{i}" for i in range(2, 5) for kind in ("row", "done")] + ["bar"])
        self.assertEqual(art.hit(hits, 60, art.LIST_TOP + 5), "row:2")
        self.assertEqual(art.hit(hits, art.WIDTH - 28, art.LIST_TOP + art.SLIM_H[0] + 5), "done:3")
        self.assertEqual(art.hit(hits, 60, 20), "")

    def test_heading_can_be_clicked_when_there_is_something_to_fold(self):
        _, hits = art.render(board(doing=2, done=1), 1.5)
        self.assertEqual([k for _, k in hits if k.startswith("head:")], ["head:in-progress", "head:completed"])
        self.assertEqual(art.hit(hits, 200, art.LIST_TOP + art.HEAD_H + 5), "head:in-progress")

    def test_waiting_rows_cannot_be_ticked_off(self):
        for others in ([], ROWS):
            _, hits = art.render(view(rows=[art.Row("wait:x", "a", "b", note="넣는 중이에요"), *others]), 1.0)
            self.assertIn("row:wait:x", [k for _, k in hits])
            self.assertNotIn("done:wait:x", [k for _, k in hits])

    def test_resize_grip_never_covers_the_list(self):
        for height in range(art.MIN_H, 500, 7):
            for doing in (1, 3, 5, 12):
                v = board(todo=1, doing=doing, done=1, controls=True, height=height)
                v.scroll = art.last_scroll(v)
                _, hits = art.render(v, 1.0)
                lines = [box for box, key in hits if key.startswith(("row:", "done:", "head:"))]
                grips = [box for box, key in hits if key == "grip"]
                self.assertTrue(lines and grips)
                for x0, y0, x1, y1 in lines:
                    for a0, b0, a1, b1 in grips:
                        self.assertFalse(x0 < a1 and a0 < x1 and y0 < b1 and b0 < y1, (height, doing))

    def test_controls_and_action(self):
        _, hits = art.render(view(controls=True, action="되돌리기"), 1.5)
        self.assertEqual({k for _, k in hits}, {"action", "pin", "next", "top", "close", "grip"})
        _, hits = art.render(view(controls=True, pinned=True), 1.5)
        self.assertEqual({k for _, k in hits}, {"pin", "next", "top", "close"})
        self.assertEqual([k for _, k in hits][:2], ["pin", "next"])
        _, hits = art.render(view(controls=True, action="되돌리기", spy=1.0), 1.5)      # the orca's head is there
        self.assertEqual({k for _, k in hits}, {"action"})


class TestBots(unittest.TestCase):
    BOTS = [art.Bot("a", "기획 봇", "답 기다림", "call", 0), art.Bot("b", "아주 긴 이름을 가진 개발 봇", "쉬는 중", "", 1),
            art.Bot("more", "외 3개")]

    def test_list_keeps_its_room_and_moves_down_with_the_water(self):
        for count in range(4):
            bare, more = view(rows=ROWS), view(rows=ROWS, bots=self.BOTS[:count])
            more.height += more.lift
            (_, hits), (image, moved) = art.render(bare, 1.5), art.render(more, 1.5)
            self.assertEqual(image.size, (480, round((284 + more.lift) * 1.5)))
            rows = [(box, key) for box, key in moved if not key.startswith("bot:")]
            self.assertEqual([((x0, y0 - more.lift, x1, y1 - more.lift), key) for (x0, y0, x1, y1), key in rows], hits)
            self.assertEqual(art.nose_position(more)[1] - more.lift, art.nose_position(bare)[1])

    def test_bots_stand_between_the_message_and_the_water(self):
        for width in (art.MIN_W, 366, art.MAX_W):
            v = view(bots=self.BOTS, width=width, height=400, action="되돌리기")
            boxes = [box for box, key in art.render(v, 1.0)[1] if key == "action" or key.startswith("bot:")]
            self.assertEqual(len(boxes), 4)
            for above, below in zip(boxes, boxes[1:]):
                self.assertLess(above[3], below[1])
            self.assertLess(boxes[-1][3], v.water_y - 4)

    def test_name_makes_room_for_the_label(self):
        with mock.patch.object(art._Face, "draw", autospec=True) as draw:
            art.render(view(bots=self.BOTS, width=art.MIN_W, height=400), 1.0)
        texts = [call.args[4] for call in draw.call_args_list]
        self.assertTrue({"기획 봇", "답 기다림", "쉬는 중", "외 3개"} <= set(texts))
        self.assertTrue(any(text.startswith("아주") and text.endswith("…") for text in texts))

    def test_animation_gives_the_same_picture_under_a_taller_sky(self):
        painter, v = art.Painter(), view(rows=ROWS, bots=self.BOTS, height=366, hour=18, swell=1.0)
        whole, _ = painter.update(v, 1.5)
        v.phase, v.spy, v.splash = 2.0, 0.45, 0.3
        part, _ = painter.update(v, 1.5)
        self.assertEqual(part.size, (480, round((art.SCENE_H + v.lift) * 1.5)))
        whole.paste(part, (0, 0))
        self.assertIsNone(ImageChops.difference(whole, art.render(v, 1.5)[0]).getbbox())

    def test_everything_about_a_bot_is_drawn_at_once(self):
        painter, v = art.Painter(), view(bots=[art.Bot("a", "봇", "쉬는 중", "", 0)], height=340)
        pictures = [painter.render(v, 1.0)[0].tobytes()]
        for change in ({"tag": "작업 중"}, {"tone": "busy"}, {"name": "새 봇"}, {"robot": 1}):
            vars(v.bots[0]).update(change)
            pictures.append(painter.render(v, 1.0)[0].tobytes())
        v.hot = "bot:a"
        pictures.append(painter.render(v, 1.0)[0].tobytes())
        v.sections = [art.Section("todo", "할 일", [art.Row("r", "일", "")])]
        for robot in (-1, 0):
            v.sections[0].rows = [art.Row("r", "일", "", robot=robot)]
            pictures.append(painter.render(v, 1.0)[0].tobytes())
        self.assertEqual(len(set(pictures)), len(pictures))

    def test_what_a_bot_said_may_take_two_lines(self):
        for text, width, lines in (("짧은 말", 5, ["짧은 말"]), ("하나 둘 셋 넷", 5, ["하나 둘", "셋 넷"]),
                                   ("하나 둘 셋 넷다섯여섯", 5, ["하나 둘", "셋 넷다…"]), ("띄어쓰기없는긴말", 5, ["띄어쓰기…"]),
                                   ("", 5, [""])):
            self.assertEqual(art.two_lines(text, len, width), lines)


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

    def test_project_and_workspace_both_stay_recognisable(self):
        def drawn(name, width):
            with mock.patch.object(art._Face, "draw", autospec=True) as draw:
                art.render(view(rows=[art.Row("a", name, "")], width=width), 1.0)
            return [call.args[4] for call in draw.call_args_list]

        self.assertIn("WarehouseDashboard", drawn("WarehouseDashboard · seedlings", 358))
        self.assertIn(" · seedlings", drawn("WarehouseDashboard · seedlings", 358))
        texts = drawn("아주아주 긴 프로젝트 이름이 들어가는 저장소 · seedlings", 300)
        self.assertTrue(any(text.startswith("아주아주 긴") and text.endswith("…") for text in texts))
        self.assertIn(" · seedlings", texts)

    def test_backslash_is_not_drawn_as_a_won_sign(self):
        face = art._Face(9, 1.5)
        self.assertEqual([font is face.latin for _, font in face._runs(r"C:\한글")], [False, True, False])


if __name__ == "__main__":
    unittest.main()
