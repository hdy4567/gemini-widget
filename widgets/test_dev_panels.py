import time
import unittest

import dev_panels
from dev_panels import base, grass, worktree

W, H = 320, 284
KEY = base.KEY[:3]

FAKE = {
    "worktree": {"at": time.time(), "trees": [
        {"path": r"C:\Users\me\Desktop\gemini-widget", "branch": "main", "main": True, "dirty": 0, "behind": 0, "ahead": 0},
        {"path": r"C:\ws\arowana", "branch": "feat/dev-widget", "main": False, "dirty": 3, "behind": 2, "ahead": 5},
        {"path": r"C:\ws\jarvis", "branch": "docs/jarvis", "main": False, "dirty": None, "behind": None, "ahead": None},
    ], "prs": [{"number": 15, "title": "feat(earth) [안 A]: 풀블리드", "headRefName": "x", "isDraft": False,
                "url": "https://example.com/15"}]},
    "grass": {"login": "someone", "total": 321,
              "days": [(f"2026-{1 + i // 31:02d}-{1 + i % 28:02d}", (i * 7) % 5) for i in range(364)]},
    "sysmon": {"cpu": [10.0] * 60, "mem": [50.0] * 60, "down": [1000.0] * 60, "up": [200.0] * 60,
               "mem_used": 8 * 1024 ** 3, "mem_total": 16 * 1024 ** 3, "cores": 8, "uptime": 90000},
    "ports": {"at": time.time(), "rows": [
        {"port": 3000, "name": "node.exe", "pid": 1, "local": True, "kind": "dev", "since": time.time()},
        {"port": 8080, "name": "java.exe", "pid": 2, "local": False, "kind": "dev", "since": time.time() - 4000},
    ]},
    "pomodoro": {"mode": "focus", "remaining": 1500, "length": 1500, "running": False, "rounds": 2, "commits": 7},
    "tips": {"idx": 0, "tip": ("git", "git switch -c <브랜치>", "새 브랜치를 만들고 바로 그 브랜치로 이동")},
    "clipboard": {"items": [("def foo():\n    return 1", time.time()), ("https://github.com", time.time()),
                            ("그냥 글", time.time())]},
}


class DevPanelsTest(unittest.TestCase):
    def test_registry_matches_fake_data(self):
        self.assertEqual(len(dev_panels.PANELS), 7)
        self.assertEqual(set(dev_panels.PANEL_KEYS), set(FAKE))
        self.assertIn(dev_panels.DEFAULT_PANEL, dev_panels.PANEL_KEYS)

    def test_every_panel_renders_at_any_size(self):
        sizes = [(220, 180), (320, 284), (480, 284), (560, 497), (1200, 900)]
        for key, _, cls in dev_panels.PANELS:
            for size in sizes:
                with self.subTest(panel=key, size=size):
                    img, s = base.render_panel(cls(), size[0], size[1], FAKE[key])
                    self.assertEqual(img.size, size)
                    self.assertNotEqual(img.getpixel((size[0] // 2, size[1] // 2))[:3], KEY)
        self.assertEqual(base.SCALE, 1.0)            # scale is reset after each render

    def test_corner_styles(self):
        old = base.ANGULAR
        try:
            base.ANGULAR = True
            img, _ = base.render_panel(dev_panels.TipsPanel(), W, H, FAKE["tips"])
            self.assertNotEqual(img.getpixel((0, 0))[:3], KEY)     # square corner is painted
            base.ANGULAR = False
            img, _ = base.render_panel(dev_panels.TipsPanel(), W, H, FAKE["tips"])
            self.assertEqual(img.getpixel((0, 0))[:3], KEY)        # rounded corner is see-through
        finally:
            base.ANGULAR = old

    def test_scale_and_hit_boxes_stay_logical(self):
        self.assertEqual(base.scale_for(320, 284), 1.0)
        self.assertEqual(base.scale_for(640, 568), 2.0)
        self.assertEqual(base.scale_for(10000, 10000), base.MAX_SCALE)
        p = dev_panels.PomodoroPanel()
        _, s = base.render_panel(p, 640, 568, FAKE["pomodoro"])
        # the ↺ button sits bottom-right in logical units regardless of physical size
        self.assertEqual(p.hit((640 - 60) / s, (568 - 56) / s), "reset")

    def test_empty_states_render(self):
        dev_panels.ClipboardPanel().render(W, H, {"items": []})
        dev_panels.PortsPanel().render(W, H, {"rows": [], "at": time.time()})
        wt = dict(FAKE["worktree"], prs=None)
        dev_panels.WorktreePanel().render(W, H, wt)
        dev_panels.WorktreePanel().render(W, H, dict(FAKE["worktree"], prs=[]))

    def test_long_lists_scroll(self):
        now = time.time()
        rows = [{"port": 3000 + i, "name": f"p{i}.exe", "pid": i, "local": True, "kind": "dev", "since": now}
                for i in range(40)]
        p = dev_panels.PortsPanel()
        p.render(W, H, {"rows": rows, "at": now})
        first = [hp for _, hp in p.hits]
        self.assertEqual(first[0], 3000)
        self.assertLess(len(first), 40)                       # only a window is drawn
        box = p.scroll_boxes["ports"]
        self.assertTrue(p.on_scroll(W / 2, box[1] + 5, 3))   # wheel down 3 rows
        p.render(W, H, {"rows": rows, "at": now})
        self.assertEqual(p.hits[0][1], 3003)
        p.on_scroll(W / 2, box[1] + 5, 999)                  # clamps at the end
        p.render(W, H, {"rows": rows, "at": now})
        self.assertEqual(p.hits[-1][1], 3039)
        self.assertFalse(p.on_scroll(W / 2, 10, 1))           # header area does not scroll

        wt = dict(FAKE["worktree"], trees=FAKE["worktree"]["trees"] * 5, prs=FAKE["worktree"]["prs"] * 12)
        p = dev_panels.WorktreePanel()
        p.render(W, H, wt)
        self.assertIn("trees", p.scroll_boxes)
        self.assertIn("prs", p.scroll_boxes)

        clips = dev_panels.ClipboardPanel()
        clips.items = [(f"item {i}", now) for i in range(30)]
        clips.render(W, H, {"items": clips.items})
        clips.on_scroll(W / 2, clips.scroll_boxes["clips"][1] + 5, 5)
        clips.render(W, H, {"items": clips.items})
        self.assertEqual(clips.hits[0][1], 5)                  # hit payload = absolute index

    def test_github_mark_asset_ships_and_is_used(self):
        icon = base.asset("github-mark.png")
        self.assertIsNotNone(icon)
        self.assertEqual(icon.size, (256, 256))
        self.assertGreater(icon.getchannel("A").getextrema()[1], 200)   # has an opaque shape
        img, s = base.render_panel(dev_panels.GrassPanel(), 640, 568, FAKE["grass"])
        # the round button spans logical x 270..300 at the bar centre: white ring on the left edge,
        # the cat itself is a see-through cut-out in the middle (dark bar shows through)
        cy = round((284 - 8 - 23) * s)
        ring = img.getpixel((round(273 * s), cy))[:3]
        middle = img.getpixel((round(285 * s), cy))[:3]
        self.assertGreater(min(ring), 200)
        self.assertLess(max(middle), 80)

    def test_error_card(self):
        img = base.error_card(W, H, "x", "boom")
        self.assertEqual(img.size, (W, H))
        self.assertNotEqual(img.getpixel((W // 2, H // 2))[:3], KEY)

    def test_local_collectors(self):
        for cls in (dev_panels.TipsPanel, dev_panels.SysmonPanel, dev_panels.PortsPanel):
            with self.subTest(panel=cls.key):
                p = cls()
                p.render(W, H, p.collect())

    def test_tips_click_advances(self):
        p = dev_panels.TipsPanel()
        first = p.collect()["idx"]
        p.on_click(1, 1, None)
        self.assertEqual(p.collect()["idx"], (first + 1) % len(dev_panels.tips.TIPS))

    def test_pomodoro_toggle_and_reset(self):
        p = dev_panels.PomodoroPanel()
        p.render(W, H, FAKE["pomodoro"])
        p.on_click(10, 10, None)                       # toggle -> running
        self.assertTrue(p.running)
        p.on_click(W - 30, H - 25, None)               # ↺ reset
        self.assertFalse(p.running)
        self.assertEqual(p.remaining, 25 * 60)

    def test_streaks(self):
        days = [("d", n) for n in (1, 1, 0, 1, 1, 1, 0)]  # today = 0 does not break the current streak
        self.assertEqual(grass.streaks(days), (3, 3))

    def test_parse_worktrees(self):
        text = "worktree C:/a\nHEAD 1\nbranch refs/heads/main\n\nworktree C:/b\nHEAD 2\ndetached\n"
        self.assertEqual(worktree.parse_worktrees(text),
                         [{"path": "C:/a", "branch": "main"}, {"path": "C:/b", "branch": "(detached)"}])

    def test_clipboard_masks_secrets(self):
        from dev_panels import clipboard
        self.assertTrue(clipboard.looks_secret("ghp_abcdefghijklmnop1234567890"))
        self.assertTrue(clipboard.looks_secret("Xk29fLq0Zr8vB3nW7tY1aa"))
        self.assertFalse(clipboard.looks_secret("git status -sb"))
        self.assertFalse(clipboard.looks_secret("https://github.com/hdy4567/gemini-widget/pull/21"))
        self.assertEqual(clipboard.kind_of("sk-123456789012345678901234"), "secret")

    def test_translucent_fills_blend(self):
        img, d = base.card(40, 40)
        d.rectangle((0, 0, 40, 40), fill=(255, 0, 0, 40))
        r, g, b = img.getpixel((20, 20))[:3]
        self.assertLess(r, 120)          # blended, not solid red


if __name__ == "__main__":
    unittest.main()
