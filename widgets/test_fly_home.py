import ctypes
import math
import unittest

import _test_env  # noqa: F401  (isolated data dir, must come first)
from PIL import Image

import fly_home as fh


class TestFlight(unittest.TestCase):
    def setUp(self):
        self.p = fh.Passenger(Image.new("RGBA", (8, 8), (255, 0, 0, 128)), (100, 700), (300, 500), (1500, 90))

    def test_goes_from_the_drop_over_the_nose_to_its_home(self):
        self.assertEqual(fh.flight(self.p, 0), (100, 700, 1.0))
        x, y, _ = fh.flight(self.p, fh.TO_NOSE)
        self.assertLess(math.dist((x, y), self.p.nose), 1)
        *place, opacity = [fh.flight(self.p, t / 1000) for t in range(2000) if fh.flight(self.p, t / 1000)][-1]
        self.assertLess(math.dist(place, self.p.home), 3)
        self.assertLess(opacity, 0.02)
        self.assertIsNone(fh.flight(self.p, 2))

    def test_moves_without_jumps(self):
        places = [fh.flight(self.p, t / 120) for t in range(200)]
        places = [p for p in places if p]
        steps = [math.dist(a[:2], b[:2]) for a, b in zip(places, places[1:])]
        self.assertLess(max(steps), 60)

    def test_is_over_within_a_second_even_across_the_screen(self):
        far = fh.Passenger(self.p.image, (0, 0), (0, 0), (5000, 3000))
        self.assertIsNone(fh.flight(far, 1.05))

    def test_windows_are_closed_afterwards(self):
        off_screen = [fh.Passenger(self.p.image, (-9000, -9000), (-9000, -9000), (-9100, -9000))] * 3
        before = ctypes.windll.user32.GetGuiResources(ctypes.c_void_p(-1), 0)
        for _ in range(2):
            fh.fly(off_screen).join(3)
        self.assertLessEqual(ctypes.windll.user32.GetGuiResources(ctypes.c_void_p(-1), 0), before + 1)


if __name__ == "__main__":
    unittest.main()
