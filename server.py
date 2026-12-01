"""Run the local dispatch demo with Python's standard library."""

import argparse
import json
import math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from demo import build_plan, find_path, improve_plan, load_scenario, preset_events
from simulator import evaluate_plan, simulate


STATIC = Path(__file__).resolve().parent / "static"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}


def run_demo(request):
    if not isinstance(request, dict):
        raise ValueError("Expected a JSON object.")
    preset = request.get("preset", "detour")
    method = request.get("method", "baseline")
    if preset not in ("normal", "detour", "unreachable"):
        raise ValueError("Unknown demo scenario.")
    if method not in ("baseline", "improved"):
        raise ValueError("Unknown planning method.")

    scenario = load_scenario()
    closures = preset_events(preset)
    known = {event["id"]: event for event in closures}
    manual_events = request.get("events", [])
    if not isinstance(manual_events, list):
        raise ValueError("Expected a list of closure events.")
    for event in manual_events:
        if not isinstance(event, dict):
            raise ValueError("Expected an object for each closure.")
        event_id = event.get("id")
        minute = event.get("minute")
        edges = event.get("edges")
        if not isinstance(event_id, str) or not event_id:
            raise ValueError("A closure needs an event ID.")
        if type(minute) not in (int, float) or not math.isfinite(minute) or minute < 0:
            raise ValueError("A closure needs a valid simulation minute.")
        if not isinstance(edges, list) or not edges or any(
            not isinstance(edge, str) or edge not in scenario["graph"]["edges"] for edge in edges
        ):
            raise ValueError("Select an existing directed road.")
        if event_id in known:
            if known[event_id] != event:
                raise ValueError("This closure ID is already in use.")
            continue
        closures.append(event)
        known[event_id] = event

    plan = build_plan(scenario, find_path)
    if method == "improved":
        plan = improve_plan(scenario, plan, find_path, evaluate_plan)
    result = simulate(scenario, plan, find_path, closures)
    return dict(scenario=scenario, method=method, plan=plan, events=closures, result=result)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, payload):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        asset = ASSETS.get(urlsplit(self.path).path)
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
