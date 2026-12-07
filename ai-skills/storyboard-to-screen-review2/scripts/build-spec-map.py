#!/usr/bin/env python3
"""build-spec-map.py - turns SCREEN-SPEC.md component tables into <root>/.review/spec-map.tsv. DEV ONLY.

Skill: storyboard-to-screen-review2 v3.0.0. Standard library only (Python 3.7+).

    python build-spec-map.py --spec docs/SCREEN-SPEC.md [--root .] [--out <file>]

Reads every Markdown table whose first header cell is "Spec ID" and writes one line per ID:
    ID <TAB> kind <TAB> label <TAB> behavior <TAB> screen
The review overlays (web, WPF, WinForms, MFC, Tkinter, UIA picker) read this file to show
"SCR01-BTN-SUBMIT · 주문하기" labels on the running app and to add specLabel / specBehavior to pins.
Format: references/spec-labels-and-mentions.md section 1. Run again whenever the spec changes.
"""
import argparse
import datetime
import os
import re
import sys

ID_RE = re.compile(r"(?<![A-Za-z0-9_-])((?:SCR\d{2,3}|CMN)(?:[-_][A-Za-z0-9]+){2,})(?![A-Za-z0-9_-])")
SCREEN_HEAD_RE = re.compile(r"^#{2,4}\s+(SCR\d{2,3})\s*[—–:-]+\s*(.+?)\s*$")


def _cells(line):
    s = line.strip()
    if len(s) < 2 or not (s.startswith("|") and s.endswith("|")):
        return None
    return [p.replace("\\|", "|").strip() for p in re.split(r"(?<!\\)\|", s[1:-1])]


def _clean(text):
    t = re.sub(r"`([^`]*)`", r"\1", text or "")
    t = re.sub(r"\*\*([^*]*)\*\*", r"\1", t)
    t = re.sub(r"<br\s*/?>", " ", t, flags=re.I)
    t = re.sub(r"[\t\r\n]+", " ", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    return "" if t in ("—", "–", "-", "") else t


def _col(headers, *needles):
    for i, h in enumerate(headers):
        hl = h.lower()
        if any(n in hl for n in needles):
            return i
    return -1


def parse(md_text):
    specs = {}
    order = []
    screen = ""
    lines = md_text.splitlines()
    i = 0
    while i < len(lines):
        m = SCREEN_HEAD_RE.match(lines[i])
        if m:
            screen = f"{m.group(1)} {_clean(m.group(2))}"
        head = _cells(lines[i])
        if head and _clean(head[0]).lower() == "spec id" and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            headers = [_clean(h) for h in head]
            c_kind = _col(headers, "종류", "kind", "type")
            c_label = _col(headers, "라벨", "label", "내용")
            c_desc = _col(headers, "설명", "description")
            c_beh = _col(headers, "동작", "behavior", "검증")
            c_nav = _col(headers, "이동", "navigat")
            c_screens = _col(headers, "쓰는 화면", "screens", "used in")
            i += 2
            while i < len(lines):
                row = _cells(lines[i])
                if row is None:
                    break
                m2 = ID_RE.search(row[0]) if row else None
                if m2:
                    sid = m2.group(1).upper().replace("_", "-")
                    get = lambda c: _clean(row[c]) if 0 <= c < len(row) else ""  # noqa: E731
                    label = get(c_label) or get(c_desc)
                    behavior = get(c_beh)
                    nav = get(c_nav)
                    if nav:
                        behavior = (behavior + " " if behavior else "") + f"(→ {nav})"
                    where = get(c_screens) or (screen if sid.startswith("SCR") else "")
                    if sid not in specs:
                        specs[sid] = (get(c_kind), label, behavior, where)
                        order.append(sid)
                i += 1
            continue
        i += 1
    return order, specs


def main(argv=None):
    ap = argparse.ArgumentParser(description="SCREEN-SPEC.md -> .review/spec-map.tsv")
    ap.add_argument("--spec", required=True, help="path to SCREEN-SPEC.md")
    ap.add_argument("--root", default=os.getcwd(), help="project root (default: current folder)")
    ap.add_argument("--out", help="output file (default: <root>/.review/spec-map.tsv)")
    a = ap.parse_args(argv)
    with open(a.spec, encoding="utf-8-sig") as f:
        order, specs = parse(f.read())
    if not order:
        print(f"FAIL: no 'Spec ID' table rows found in {a.spec}", file=sys.stderr)
        return 1
    out = a.out or os.path.join(os.path.abspath(a.root), ".review", "spec-map.tsv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    ignore = os.path.join(os.path.dirname(out), ".gitignore")
    if os.path.basename(os.path.dirname(out)) == ".review" and not os.path.exists(ignore):
        with open(ignore, "w", encoding="utf-8", newline="\n") as f:
            f.write("*\n")
    try:
        src = os.path.relpath(os.path.abspath(a.spec), os.path.abspath(a.root)).replace("\\", "/")
    except ValueError:
        src = ".."
    if src.startswith(".."):  # spec outside the project: keep the absolute path
        src = os.path.abspath(a.spec).replace("\\", "/")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = [f"# spec-map v1\tsource={src}\tgenerated={stamp}"]
    rows += ["\t".join((sid,) + specs[sid]) for sid in order]
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(rows) + "\n")
    os.replace(tmp, out)
    print(f"spec-map: {len(order)} id(s) -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
