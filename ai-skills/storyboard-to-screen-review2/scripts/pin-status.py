#!/usr/bin/env python3
"""pin-status.py - marks review pins resolved / wontfix / needs-info / open after an @R-003 order. DEV ONLY.

Skill: storyboard-to-screen-review2 v3.0.0. Standard library only (Python 3.7+).

    python pin-status.py --root . --status resolved R-003 R-005
    python pin-status.py --root . --status needs-info R-007 --note "which color?"
    python pin-status.py --root . --list            # show every pin and its status
    python pin-status.py --mentions "@R-003 이거랑 @r-5 고쳐줘"   # prints R-003 R-005 (order parsing helper)

Updates <root>/.review/pins.jsonl (status, updatedAt, note) and the "## R-003 · ... · <status>" heading in
pins.md. Pins are never deleted (they are the record). The web overlay picks the new status up through
review-receiver (/pins/status). Rules: references/spec-labels-and-mentions.md section 4.
"""
import argparse
import datetime
import json
import os
import re
import sys

STATUSES = ("open", "resolved", "wontfix", "needs-info")
MENTION_RE = re.compile(r"@\s*R-?(\d{1,4})\b", re.IGNORECASE)


def norm_id(s):
    m = re.fullmatch(r"@?\s*R-?(\d{1,4})", s.strip(), re.IGNORECASE)
    return f"R-{int(m.group(1)):03d}" if m else None


def mentions(text):
    seen = []
    for m in MENTION_RE.finditer(text or ""):
        pid = f"R-{int(m.group(1)):03d}"
        if pid not in seen:
            seen.append(pid)
    return seen


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def write_atomic(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Set the status of review pins in <root>/.review")
    ap.add_argument("ids", nargs="*", help="pin ids: R-003 R-5 @R-007")
    ap.add_argument("--root", default=os.getcwd())
    ap.add_argument("--status", choices=STATUSES)
    ap.add_argument("--note", help="short reason, stored as 'note' (e.g. for needs-info)")
    ap.add_argument("--list", action="store_true", help="list pins and statuses")
    ap.add_argument("--mentions", metavar="TEXT", help="print the @R-xxx pin ids found in TEXT and exit")
    a = ap.parse_args(argv)
    try:  # Korean comments on a cp949 / ASCII console must not crash the listing
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

    if a.mentions is not None:
        print(" ".join(mentions(a.mentions)))
        return 0

    review = os.path.join(os.path.abspath(a.root), ".review")
    jl = os.path.join(review, "pins.jsonl")
    md = os.path.join(review, "pins.md")
    if not os.path.exists(jl):
        print(f"FAIL: {jl} not found", file=sys.stderr)
        return 1
    with open(jl, encoding="utf-8") as f:
        pins = [json.loads(line) for line in f if line.strip()]

    if a.list:
        for p in pins:
            label = p.get("specLabel")
            print(f"{p.get('pinId')}\t{p.get('status') or 'open'}\t{p.get('specId') or p.get('tag') or '-'}"
                  f"{' (' + label + ')' if label else ''}\t{(p.get('comment') or '').splitlines()[0][:60] if p.get('comment') else ''}")
        return 0

    if not a.status or not a.ids:
        ap.error("give --status and at least one pin id (or use --list / --mentions)")
    wanted = []
    for raw in a.ids:
        pid = norm_id(raw)
        if not pid:
            ap.error(f"not a pin id: {raw}")
        wanted.append(pid)

    stamp = now()
    found = set()
    for p in pins:
        pid = p.get("pinId")
        if pid in wanted:
            p["status"] = a.status
            p["updatedAt"] = stamp
            if a.note:
                p["note"] = a.note
            found.add(pid)
    missing = [w for w in wanted if w not in found]
    if found:
        write_atomic(jl, "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pins))
        if os.path.exists(md):
            with open(md, encoding="utf-8") as f:
                text = f.read()
            for pid in found:
                text = re.sub(r"(?m)^(## " + re.escape(pid) + r" · .*· )(" + "|".join(map(re.escape, STATUSES)) + r")\s*$",
                              lambda m: m.group(1) + a.status, text)
            write_atomic(md, text)
    for pid in wanted:
        print(f"{pid}: {a.status if pid in found else 'NOT FOUND'}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
