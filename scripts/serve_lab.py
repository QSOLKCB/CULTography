"""Loopback-only Python laboratory: all engines, no remote execution service."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sys

from build_lab import build, ROOT

sys.path.insert(0, str(ROOT))
from cultography.__main__ import unique_object, reject_number  # noqa: E402
from cultography.lab import execute, verify, MAX_BYTES  # noqa: E402
from cultography.receipt import canonical  # noqa: E402


def handler(page, port):
    origin = f"http://127.0.0.1:{port}"

    class Handler(BaseHTTPRequestHandler):
        def send_data(self, status, data, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def reply(self, status, value):
            self.send_data(status, canonical(value), "application/json")

        def trusted_host(self):
            return self.headers.get("Host") == f"127.0.0.1:{port}"

        def do_GET(self):
            if not self.trusted_host():
                self.reply(403, {"error": "invalid host"})
            elif self.path == "/":
                self.send_data(200, page, "text/html; charset=utf-8")
            elif self.path == "/api/status":
                self.reply(200, {"local_python": True})
            else:
                self.reply(404, {"error": "not found"})

        def do_POST(self):
            if (not self.trusted_host() or self.headers.get("Origin") != origin
                    or self.headers.get("Content-Type") != "application/json"):
                self.reply(403, {"error": "same-origin JSON required"})
                return
            if self.path not in ("/api/run", "/api/verify"):
                self.reply(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "-1"))
                if not 0 <= length <= MAX_BYTES:
                    raise ValueError("invalid input length")
                self.connection.settimeout(10)
                data = self.rfile.read(length)
                if len(data) != length:
                    raise ValueError("truncated input")
                value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                                   parse_float=reject_number, parse_constant=reject_number)
                if self.path == "/api/verify":
                    self.reply(200, {"verified": verify(value)})
                else:
                    if not isinstance(value, dict) or set(value) != {"command", "model", "max_rounds"}:
                        raise ValueError("invalid request")
                    self.reply(200, execute(value["command"], value["model"], value["max_rounds"]))
            except (ValueError, TypeError, RecursionError, OSError) as exc:
                self.reply(400, {"error": str(exc)})

    return Handler


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--out", type=Path, default=ROOT / "site")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("port must be 1024..65535")
    page = build(args.out).read_bytes()
    with HTTPServer(("127.0.0.1", args.port), handler(page, args.port)) as server:
        print(f"Laboratory: http://127.0.0.1:{args.port}/", flush=True)
        server.serve_forever()
