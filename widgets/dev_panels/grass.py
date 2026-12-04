"""🌱 GitHub 잔디 — last-year contribution calendar via `gh api graphql`; click to open the profile."""
import datetime
import json
import webbrowser

from . import base
from .base import DIM, GREEN, LINE, MUTED, TEXT

QUERY = """
query { viewer { login contributionsCollection { contributionCalendar {
  totalContributions weeks { contributionDays { date contributionCount } } } } } }
"""
LEVELS = [(30, 36, 48), (14, 68, 41), (0, 109, 50), (38, 166, 65), (57, 211, 83)]


def streaks(days):
    """(current, longest) consecutive-day streaks. Today without commits doesn't break the current one."""
    longest = run = 0
    for _, n in days:
        run = run + 1 if n > 0 else 0
        longest = max(longest, run)
    cur = 0
    seq = list(days)
    if seq and seq[-1][1] == 0:
        seq = seq[:-1]
    for _, n in reversed(seq):
        if n == 0:
            break
        cur += 1
    return cur, longest


class GrassPanel(base.Panel):
    key = "grass"
    label = "GitHub 잔디"
    interval_ms = 30 * 60_000

    def __init__(self):
        super().__init__()
        self.login = None

    def collect(self):
        raw = base.run(["gh", "api", "graphql", "-f", f"query={QUERY}"], timeout=30)
        v = json.loads(raw)["data"]["viewer"]
        self.login = v["login"]
        cal = v["contributionsCollection"]["contributionCalendar"]
        days = [(dd["date"], dd["contributionCount"]) for wk in cal["weeks"] for dd in wk["contributionDays"]]
        return {"login": v["login"], "total": cal["totalContributions"], "days": days}

    def render(self, w, h, data):
        img, d = base.card(w, h)
        days = data["days"]
        base.title(d, w, self.label, "@" + data["login"], accent=GREEN)
        cur, longest = streaks(days)
        today = days[-1][1] if days else 0

        stats = [("올해", str(data["total"])), ("연속", f"{cur}일"), ("최장", f"{longest}일"), ("오늘", str(today))]
        cw = (w - 28 - 18) / 4
        for i, (lbl, val) in enumerate(stats):
            x0 = 14 + i * (cw + 6)
            d.rounded_rectangle((x0, 32, x0 + cw, 78), radius=9, fill=(24, 30, 44), outline=LINE)
            d.text((x0 + cw / 2, 47), lbl, font=base.ko(9), fill=MUTED, anchor="mm")
            f = base.ko(14, True) if val.endswith("일") else base.num(15, "Bold")
            d.text((x0 + cw / 2, 65), val, font=f, fill=GREEN if i == 1 else TEXT, anchor="mm")

        # calendar: columns = weeks (oldest -> newest), rows = Sun..Sat
        cell, gap = 4, 1
        weeks = []
        for i in range(0, len(days), 7):
            weeks.append(days[i:i + 7])
        max_cols = (w - 28) // (cell + gap)
        weeks = weeks[-max_cols:]
        peak = max([n for wk in weeks for _, n in wk] + [1])
        gx = (w - len(weeks) * (cell + gap)) / 2
        gy = 98
        for c, wk in enumerate(weeks):
            for r, (date, n) in enumerate(wk):
                lvl = 0 if n == 0 else min(4, 1 + int(3 * n / peak))
                x = gx + c * (cell + gap)
                y = gy + r * (cell + gap) * 2
                d.rectangle((x, y, x + cell, y + cell * 2 + gap), fill=LEVELS[lvl])
            if wk and wk[0][0][8:10] <= "07":           # first week of a month -> month label
                month = int(wk[0][0][5:7])
                d.text((gx + c * (cell + gap), gy - 8), f"{month}", font=base.num(8), fill=DIM, anchor="lm")
        legend_y = gy + 7 * (cell + gap) * 2 + 14
        d.text((w - 14 - 5 * 11 - 6, legend_y), "적음", font=base.ko(8), fill=DIM, anchor="rm")
        for i, col in enumerate(LEVELS):
            x = w - 14 - (5 - i) * 11
            d.rectangle((x, legend_y - 4, x + 8, legend_y + 4), fill=col)
        d.text((14, legend_y), f"갱신 {datetime.datetime.now():%H:%M}", font=base.ko(8), fill=DIM, anchor="lm")
        d.text((w / 2, h - 18), "클릭하면 GitHub 프로필 열기", font=base.ko(9), fill=DIM, anchor="mm")
        self.hits = [((0, 0, w, h), "open")]
        return base.finish(img)

    def on_click(self, x, y, data):
        if data and data.get("login"):
            webbrowser.open(f"https://github.com/{data['login']}")
        return False
