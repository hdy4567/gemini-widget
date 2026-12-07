#!/usr/bin/env python3
"""review-receiver.py - saves VisualReviewOverlay pins into <root>/.review. DEV ONLY, localhost only.

Skill: storyboard-to-screen-review v2.0.0. Standard library only (Python 3.7+).

    python review-receiver.py --root <project folder> [--port 5179]

Then point the web overlay at it:

    initVisualReview({ endpoint: 'http://127.0.0.1:5179/pins' })

Every change in the overlay POSTs all pins; this server rewrites
    <root>/.review/pins.md     (open pins, "# Visual UI Review Feedback" Markdown, for the AI)
    <root>/.review/pins.jsonl  (all pins, one JSON object per line)
    <root>/.review/.gitignore  ("*", so pins are never committed)
Only localhost pages may post (Origin / Host checks, JSON only, 2 MB cap).
"""
import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

VERSION = "2.0.0"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
MAX_BODY = 2 * 1024 * 1024


def _host_of(value):
    if not value:
        return None
    try:
        return urlparse(value if "//" in value else "//" + value).hostname
    except ValueError:
        return None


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

    def _reply(self, code, text=""):
        body = text.encode("utf-8")
        self.send_response(code)
        self._cors()
        if body:
            self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_OPTIONS(self):
        if not self._host_ok() or not self._origin_ok():
            return self._reply(403, "forbidden")
        self._reply(204)

    def do_GET(self):
        if not self._host_ok():
            return self._reply(403, "forbidden")
        if urlparse(self.path).path not in ("/", "/pins"):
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
