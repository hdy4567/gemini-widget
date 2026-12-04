import os
import tempfile
import time
import unittest

import dev_panels
from dev_panels import base, ai_meter, grass, worktree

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
    "ai_meter": ai_meter.SAMPLE,
    "tips": {"idx": 0, "tip": ("git", "git switch -c <브랜치>", "새 브랜치를 만들고 바로 그 브랜치로 이동")},
    "clipboard": {"items": [("def foo():\n    return 1", time.time()), ("https://github.com", time.time()),
                            ("그냥 글", time.time())]},
}


class DevPanelsTest(unittest.TestCase):
    def test_registry_matches_fake_data(self):
        self.assertEqual(len(dev_panels.PANELS), 8)
        self.assertEqual(set(dev_panels.PANEL_KEYS), set(FAKE))
        self.assertIn(dev_panels.DEFAULT_PANEL, dev_panels.PANEL_KEYS)

    def test_every_panel_renders_with_rounded_transparent_corners(self):
        for key, _, cls in dev_panels.PANELS:
            with self.subTest(panel=key):
                img = cls().render(W, H, FAKE[key])
                self.assertEqual(img.size, (W, H))
                self.assertEqual(img.getpixel((0, 0))[:3], KEY)
                self.assertNotEqual(img.getpixel((W // 2, H // 2))[:3], KEY)

    def test_empty_states_render(self):
        dev_panels.ClipboardPanel().render(W, H, {"items": []})
        dev_panels.PortsPanel().render(W, H, {"rows": [], "at": time.time()})
        wt = dict(FAKE["worktree"], prs=None)
        dev_panels.WorktreePanel().render(W, H, wt)
        dev_panels.WorktreePanel().render(W, H, dict(FAKE["worktree"], prs=[]))

    def test_error_card(self):
        img = base.error_card(W, H, "x", "boom")
        self.assertEqual(img.getpixel((0, 0))[:3], KEY)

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

    def test_ai_usage_file_is_created_with_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ai_usage.json")
            data = ai_meter.load_usage(path)
            self.assertTrue(os.path.exists(path))
            self.assertTrue(data["sample"])


if __name__ == "__main__":
    unittest.main()
