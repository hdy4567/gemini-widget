"""🌱 GitHub 잔디 — last-year contribution calendar + profile bar, via `gh api graphql` (free, uses gh login).
Click the round GitHub cat button (or anywhere on the profile bar) to open the profile."""
import datetime
import io
import json
import webbrowser

import requests
from PIL import Image

from . import base
from .base import DIM, GREEN, LINE, MUTED, TEXT

QUERY = """
query { viewer { login name avatarUrl(size: 96)
  followers { totalCount } repositories(ownerAffiliations: OWNER) { totalCount }
  contributionsCollection { contributionCalendar {
    totalContributions weeks { contributionDays { date contributionCount } } } } } }
"""
LEVELS = [(30, 36, 48), (14, 68, 41), (0, 109, 50), (38, 166, 65), (57, 211, 83)]
GH_BTN_BG, GH_BTN_LINE, GH_BTN_FG = (33, 38, 45), (61, 68, 77), (240, 246, 252)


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
        self._avatar = None
        self._avatar_url = None

    def _load_avatar(self, url):
        if not url or url == self._avatar_url:
            return
        try:
            r = requests.get(url, timeout=8)
            r.raise_for_status()
            self._avatar = Image.open(io.BytesIO(r.content)).convert("RGB")
            self._avatar_url = url
        except Exception:
            self._avatar = None

    def collect(self):
        raw = base.run(["gh", "api", "graphql", "-f", f"query={QUERY}"], timeout=30)
        v = json.loads(raw)["data"]["viewer"]
        cal = v["contributionsCollection"]["contributionCalendar"]
        days = [(dd["date"], dd["contributionCount"]) for wk in cal["weeks"] for dd in wk["contributionDays"]]
        self._load_avatar(v.get("avatarUrl"))
        return {"login": v["login"], "name": v.get("name"), "total": cal["totalContributions"], "days": days,
                "repos": v.get("repositories", {}).get("totalCount"),
                "followers": v.get("followers", {}).get("totalCount"),
                "avatar": self._avatar, "at": datetime.datetime.now()}

    def render(self, w, h, data):
        img, d = base.card(w, h)
        days = data["days"]
        at = data.get("at")
        base.title(d, w, self.label, f"갱신 {at:%H:%M}" if at else "", accent=GREEN)
        cur, longest = streaks(days)
        today = days[-1][1] if days else 0

        # stats
        stats = [("올해", str(data["total"])), ("연속", f"{cur}일"), ("최장", f"{longest}일"), ("오늘", str(today))]
        cw = (w - 28 - 18) / 4
        for i, (lbl, val) in enumerate(stats):
            x0 = 14 + i * (cw + 6)
            d.rounded_rectangle((x0, 36, x0 + cw, 76), radius=9, fill=(24, 30, 44), outline=LINE)
            d.text((x0 + cw / 2, 49), lbl, font=base.ko(9), fill=MUTED, anchor="mm")
            f = base.ko(13, True) if val.endswith("일") else base.num(15, "Bold")
            d.text((x0 + cw / 2, 65), val, font=f, fill=GREEN if i == 1 else TEXT, anchor="mm")

        # calendar fills the width and the space between stats and the profile bar
        bar_h = 46
        cal_top, cal_bottom = 96, h - bar_h - 22
        weeks = [days[i:i + 7] for i in range(0, len(days), 7)]
        gap = 1
        n = max(1, min(len(weeks), int((w - 28 + gap) // (3 + gap))))
        weeks = weeks[-n:]
        cell_w = (w - 28 - (n - 1) * gap) / n
        cell_h = max(3, (cal_bottom - cal_top - 6 * gap) / 7)
        peak = max([c for wk in weeks for _, c in wk] + [1])
        for c, wk in enumerate(weeks):
            x = 14 + c * (cell_w + gap)
            for r, (date, cnt) in enumerate(wk):
                lvl = 0 if cnt == 0 else min(4, 1 + int(3 * cnt / peak))
                y = cal_top + r * (cell_h + gap)
                d.rectangle((x, y, x + cell_w - 0.01, y + cell_h - 0.01), fill=LEVELS[lvl])
            if wk and wk[0][0][8:10] <= "07":           # first week of a month -> month label
                d.text((x, cal_top - 7), str(int(wk[0][0][5:7])), font=base.num(8), fill=DIM, anchor="lm")
        legend_y = cal_bottom + 10
        d.text((14, legend_y), "1년 기여", font=base.ko(8), fill=DIM, anchor="lm")
        for i, col in enumerate(LEVELS):
            x = w - 14 - (5 - i) * 10
            d.rectangle((x, legend_y - 4, x + 8, legend_y + 4), fill=col)
        d.text((w - 14 - 5 * 10 - 4, legend_y), "적음", font=base.ko(8), fill=DIM, anchor="rm")

        # profile bar: avatar · name/@login · repos/followers · [GitHub ↗]
        by0, by1 = h - bar_h - 6, h - 8
        d.rectangle((12, by0, w - 12, by1), fill=(22, 27, 34), outline=LINE)
        av = 30
        ax0, ay0 = 20, (by0 + by1) / 2 - av / 2
        if data.get("avatar") is not None:
            base.paste(img, data["avatar"], (ax0, ay0, ax0 + av, ay0 + av))
        else:
            d.rectangle((ax0, ay0, ax0 + av, ay0 + av), fill=LINE)
            d.text((ax0 + av / 2, ay0 + av / 2), data["login"][:1].upper(), font=base.num(14, "Bold"),
                   fill=TEXT, anchor="mm")
        mark = 30                                # round GitHub cat button (official mark, widgets/assets)
        bx1, bx0 = w - 20, w - 20 - mark
        tx = ax0 + av + 9
        name = data.get("name") or data["login"]
        d.text((tx, by0 + 15), base.fit(d, name, base.ko(11, True), bx0 - tx - 8), font=base.ko(11, True),
               fill=TEXT, anchor="lm")
        meta = f"@{data['login']}"
        if data.get("repos") is not None:
            meta += f" · 저장소 {data['repos']}"
        if data.get("followers"):
            meta += f" · 팔로워 {data['followers']}"
        d.text((tx, by0 + 30), base.fit(d, meta, base.ko(8), bx0 - tx - 8), font=base.ko(8), fill=MUTED,
               anchor="lm")
        bcy = (by0 + by1) / 2
        icon = base.asset("github-mark.png")
        box = (bx0, bcy - mark / 2, bx1, bcy + mark / 2)
        if icon is not None:
            base.paste_icon(img, icon, box, color=GH_BTN_FG)
        else:                                    # asset missing -> plain round button with text
            d.ellipse(box, fill=GH_BTN_BG, outline=GH_BTN_LINE)
            d.text((bx0 + mark / 2, bcy), "GH", font=base.num(9, "Bold"), fill=GH_BTN_FG, anchor="mm")
        self.hits = [((12, by0, w - 12, by1), "open")]
        return base.finish(img)

    def on_click(self, x, y, data):
        if self.hit(x, y) == "open" and data and data.get("login"):
            webbrowser.open(f"https://github.com/{data['login']}")
        return False
