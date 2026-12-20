import unittest

import _test_env  # noqa: F401  (isolated data dir, must come first)

import orca_render as art
import orca_sky


def luminance(color):
    channels = [c / 255 for c in color]
    return sum(k * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
               for k, c in zip((0.2126, 0.7152, 0.0722), channels))


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


class TestLooks(unittest.TestCase):
    def test_text_can_be_read_at_every_hour(self):
        """4.5 is the WCAG minimum for normal text. Measured on the finished picture, sun and stars included."""
        for hour in range(24):
            now = orca_sky.look(hour)
            for width, lift in ((300, 0), (358, 0), (800, 0), (358, 26), (358, 54), (358, 82)):       # up to three bots
                sky = art._sky(width, 284 + lift, 1.0, hour, lift)
                lines = [(18, [now.ink_soft]), (37, [now.ink, now.alert]), (55, [now.ink_soft, now.alert])]
                for y, colors in lines + ([(70, [now.ink_soft])] if lift else []):
                    strip = sky.crop((art.TEXT_X, y - 8, width - art.TEXT_MARGIN, y + 8))
                    for _, behind in strip.getcolors(strip.size[0] * strip.size[1]):
                        for color in colors:
                            self.assertGreaterEqual(contrast(color, behind), 4.5, (hour, width, y, color, behind))

    def test_bots_can_be_read_at_every_hour(self):
        for hour in range(24):
            for lift in (26, 54, 82):
                sky = art._sky(320, 284 + lift, 1.0, hour, lift)
                behind = sky.crop((10, art.BOT_TOP, 320 - art.BOT_MARGIN, art.BOT_TOP + lift)).convert("RGB")
                for _, color in behind.getcolors(behind.size[0] * behind.size[1]):
                    panel = art.mix(color, art.BOT_PANEL[:3], art.BOT_PANEL[3] / 255)
                    hot = art.mix(panel, (255, 255, 255), 26 / 255)
                    for text in (art.ROW_TEXT, art.ROW_SOFT):
                        self.assertGreaterEqual(contrast(text, hot), 4.5, (hour, lift, color))

    def test_sun_still_rises_and_sets_at_the_horizon_of_a_taller_sky(self):
        for hour in range(6, 19):
            y = orca_sky.look(hour).sun[1]
            self.assertTrue(y <= art._aloft(y, 54) <= y + 54)
        self.assertEqual(art._aloft(orca_sky.look(6).sun[1], 54), orca_sky.look(6).sun[1] + 54)
        self.assertEqual(art._aloft(orca_sky.look(12).sun[1], 54), orca_sky.look(12).sun[1])

    def test_list_can_be_read_at_every_hour(self):
        row = art.LIST_TOP + art.HEAD_H
        for hour in range(24):
            for height in (202, 284, 1000):
                sea = art._sea(320, height, 1.0, hour)
                for y, color, light in ((art.LIST_TOP + 5, art.ROW_TEXT, 0), (row + 8, art.ROW_TEXT, 20),
                                        (row + 8, art.ROW_SOFT, 20), (row + 22, art.ROW_SOFT, 20)):
                    behind = art.mix(sea.getpixel((60, y)), (255, 255, 255), light / 255)
                    self.assertGreaterEqual(contrast(color, behind), 4.5, (hour, height, y))

    def test_hours_without_their_own_colours_lie_between_their_neighbours(self):
        for hour in range(24):
            orca_sky.look(hour)
        seven, (six, eight) = orca_sky.look(7).sky[0][1], (orca_sky.look(h).sky[0][1] for h in (6, 8))
        for value, a, b in zip(seven, six, eight):
            self.assertTrue(min(a, b) <= value <= max(a, b))
        self.assertEqual(orca_sky.look(24), orca_sky.look(0))

    def test_next_button_goes_round_six_pictures_that_clearly_differ(self):
        def colors(hour):
            now = orca_sky.look(hour)
            return [c for _, color in now.sky + now.sea[:2] for c in color]

        scenes = [picture for _, picture in orca_sky.SCENES]
        self.assertEqual([orca_sky.next_scene(hour) for hour in scenes], scenes[1:] + scenes[:1])
        self.assertEqual(len(scenes), 6)
        for hour in range(24):
            after = orca_sky.next_scene(hour)
            change = sum(abs(a - b) for a, b in zip(colors(hour), colors(after))) / 15
            self.assertGreater(change, 15, (hour, after))

    def test_sun_by_day_and_moon_by_night(self):
        sun = [hour for hour in range(24) if orca_sky.look(hour).sun]
        moon = [hour for hour in range(24) if orca_sky.look(hour).moon]
        self.assertEqual(sun, list(range(6, 19)))
        self.assertEqual(moon, [0, 1, 2, 3, 4, 20, 21, 22, 23])
        heights = [orca_sky.look(hour).sun[1] for hour in sun]
        self.assertEqual(min(heights), heights[6])          # highest at noon
        self.assertGreater(heights[-1], art.LOW_SUN)        # low enough to shine on the water


if __name__ == "__main__":
    unittest.main()
