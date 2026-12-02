"""Run the local dispatch demo with Python's standard library."""

import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from backend.dispatch import run_demo


STATIC = Path(__file__).resolve().parent / "frontend"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/innopolis.html": ("innopolis.html", "text/html"),
    "/benchmark/style.css": ("benchmark/style.css", "text/css"),
    "/benchmark/duel.css": ("benchmark/duel.css", "text/css"),
    "/benchmark/duel.js": ("benchmark/duel.js", "text/javascript"),
    "/benchmarks/cde789e-shards.json": ("benchmarks/cde789e-shards.json", "application/json"),
    "/benchmark/app.js": ("benchmark/app.js", "text/javascript"),
    "/benchmark/map.js": ("benchmark/map.js", "text/javascript"),
    "/benchmarks/cde789e.json": ("benchmarks/cde789e.json", "application/json"),
    "/benchmarks/index.json": ("benchmarks/index.json", "application/json"),
    "/language.js": ("language.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/transport.js": ("transport.js", "text/javascript"),
    "/innopolis.js": ("innopolis.js", "text/javascript"),
    "/app.js": ("app.js", "text/javascript"),
}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, payload):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlsplit(self.path).path
        asset = ASSETS.get(path)
        # A running server must also see shards published after startup.
        if re.fullmatch(r"/benchmarks/[a-z0-9-]+[.]bin", path) and (STATIC / path[1:]).is_file():
            asset = path[1:], "application/octet-stream"
        if asset is None:
            self.send_error(404)
            return
        filename, mime = asset
        self.respond(200, mime, (STATIC / filename).read_bytes())

    def do_POST(self):
        if self.path != "/api/run":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 128_000:
                raise ValueError("Expected a JSON request smaller than 128 KB.")
            result = run_demo(json.loads(self.rfile.read(length)))
        except ValueError as exc:
            self.respond(400, "application/json", json.dumps({"error": str(exc)}).encode())
            return
        self.respond(200, "application/json", json.dumps(result, allow_nan=False).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"Dispatch demo: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
