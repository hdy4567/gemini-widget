#!/usr/bin/env python3
"""review-receiver.py - saves VisualReviewOverlay pins into <root>/.review. DEV ONLY, localhost only.

Skill: storyboard-to-screen-review2 v3.0.0. Standard library only (Python 3.7+).

    python review-receiver.py --root <project folder> [--port 5179]

Then point the web overlay at it:

    initVisualReview({ endpoint: 'http://127.0.0.1:5179/pins' })

Every change in the overlay POSTs all pins; this server rewrites
    <root>/.review/pins.md     (open pins, "# Visual UI Review Feedback" Markdown, for the AI)
    <root>/.review/pins.jsonl  (all pins, one JSON object per line)
    <root>/.review/.gitignore  ("*", so pins are never committed)
Only localhost pages may post (Origin / Host checks, JSON only, 2 MB cap).

v3 additions (references/spec-labels-and-mentions.md):
    GET /spec-map      -> <root>/.review/spec-map.tsv (from build-spec-map.py) for the overlay's label view
    GET /pins/status   -> {"R-003": {"status": "resolved", "updatedAt": "..."}} so the overlay picks up
                          statuses set by pin-status.py after an @R-003 order
    POST /pins keeps a status that is newer on disk (pin-status.py) instead of the browser's older one.
"""
import argparse
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

VERSION = "3.0.0"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
MAX_BODY = 2 * 1024 * 1024


def _host_of(value):
    if not value:
        return None
    try:
        return urlparse(value if "//" in value else "//" + value).hostname
    except ValueError:
        return None


def _disk_pins(review_dir):
    """pinId -> pin from <review>/pins.jsonl (empty when missing or unreadable)."""
    out = {}
    try:
        with open(os.path.join(review_dir, "pins.jsonl"), encoding="utf-8") as f:
            for line in f:
                try:
                    p = json.loads(line)
                except ValueError:
                    continue
                if isinstance(p, dict) and p.get("pinId"):
                    out[p["pinId"]] = p
    except OSError:
        pass
    return out


def _drop_sections(markdown, pin_ids):
    """Removes '## R-xxx · ...' sections of the given pins from the overlay's open-pins Markdown."""
    parts = re.split(r"(?m)^(?=## )", markdown)
    keep = [s for s in parts if not any(s.startswith("## " + pid + " ") for pid in pin_ids)]
    return "".join(keep)


def _write_atomic(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


class Handler(BaseHTTPRequestHandler):
    server_version = "review-receiver/" + VERSION

    def _origin_ok(self):
        origin = self.headers.get("Origin")
        if origin is None:
            return True  # not a browser page (curl, scripts on this machine)
        return _host_of(origin) in LOCAL_HOSTS

    def _host_ok(self):
        return _host_of(self.headers.get("Host")) in LOCAL_HOSTS  # blocks DNS-rebinding hosts

    def _cors(self):
        origin = self.headers.get("Origin")
        if origin and _host_of(origin) in LOCAL_HOSTS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")

    def _reply(self, code, text="", ctype="text/plain; charset=utf-8"):
        body = text.encode("utf-8")
        self.send_response(code)
        self._cors()
        if code == 200 and ctype != "text/plain; charset=utf-8":
            self.send_header("Cache-Control", "no-store")
        if body:
            self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_OPTIONS(self):
        if not self._host_ok() or not self._origin_ok():
            return self._reply(403, "forbidden")
        self._reply(204)

    def do_GET(self):
        if not self._host_ok() or not self._origin_ok():
            return self._reply(403, "forbidden")
        path = urlparse(self.path).path
        if path == "/spec-map":
            f = os.path.join(self.server.review_dir, "spec-map.tsv")
            if not os.path.exists(f):
                return self._reply(404, "no .review/spec-map.tsv - run build-spec-map.py")
            with open(f, encoding="utf-8") as fh:
                return self._reply(200, fh.read(), "text/tab-separated-values; charset=utf-8")
        if path == "/pins/status":
            out = {pid: {"status": p.get("status") or "open", "updatedAt": p.get("updatedAt") or p.get("createdAt")}
                   for pid, p in _disk_pins(self.server.review_dir).items()}
            return self._reply(200, json.dumps(out, ensure_ascii=False), "application/json; charset=utf-8")
        if path not in ("/", "/pins"):
            return self._reply(404, "not found")
        self._reply(200, f"review-receiver {VERSION}: POST pins to /pins -> {self.server.review_dir}\n")

    def do_POST(self):
        if urlparse(self.path).path != "/pins":
            return self._reply(404, "not found")
        if not self._host_ok() or not self._origin_ok():
            return self._reply(403, "forbidden: only localhost pages may post pins")
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            return self._reply(415, "Content-Type must be application/json")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length <= 0 or length > MAX_BODY:
            self.close_connection = True
            if 0 < length <= 16 * MAX_BODY:  # drain it, or Windows resets the socket before the 413 arrives
                left = length
                while left > 0:
                    chunk = self.rfile.read(min(65536, left))
                    if not chunk:
                        break
                    left -= len(chunk)
            return self._reply(413, "body missing or larger than 2 MB")
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return self._reply(400, f"invalid JSON: {exc}")
        pins = data.get("pins") if isinstance(data, dict) else None
        markdown = data.get("markdown") if isinstance(data, dict) else None
        if not isinstance(pins, list) or not isinstance(markdown, str):
            return self._reply(400, 'expected {"pins": [...], "markdown": "..."}')
        review = self.server.review_dir
        # a status set later on disk (pin-status.py after an @R-003 order) wins over the browser's older copy
        disk = _disk_pins(review)
        closed = set()
        for p in pins:
            if not isinstance(p, dict):
                continue
            d = disk.get(p.get("pinId"))
            if d and (d.get("updatedAt") or "") > (p.get("updatedAt") or ""):
                for k in ("status", "updatedAt", "note"):
                    if k in d:
                        p[k] = d[k]
            if (p.get("status") or "open") != "open":
                closed.add(p.get("pinId"))
        if closed:
            markdown = _drop_sections(markdown, closed)
        os.makedirs(review, exist_ok=True)
        ignore = os.path.join(review, ".gitignore")
        if not os.path.exists(ignore):
            _write_atomic(ignore, "*\n")
        _write_atomic(os.path.join(review, "pins.md"), markdown)
        _write_atomic(os.path.join(review, "pins.jsonl"),
                      "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pins if isinstance(p, dict)))
        open_count = sum(1 for p in pins if isinstance(p, dict) and (p.get("status") or "open") == "open")
        print(f"saved {len(pins)} pin(s), {open_count} open -> {review}")
        self._reply(204)

    def log_message(self, fmt, *args):  # keep the console quiet; do_POST prints a summary
        if self.command != "POST":
            return
        if args and str(args[1] if len(args) > 1 else "").startswith(("4", "5")):
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Save VisualReviewOverlay pins into <root>/.review (localhost only).")
    ap.add_argument("--root", default=os.getcwd(), help="project folder (default: current folder)")
    ap.add_argument("--port", type=int, default=5179, help="port on 127.0.0.1 (default 5179)")
    args = ap.parse_args(argv)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.review_dir = os.path.join(os.path.abspath(args.root), ".review")
    print(f"review-receiver {VERSION}: http://127.0.0.1:{args.port}/pins -> {server.review_dir}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
