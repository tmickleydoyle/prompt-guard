"""Single-user loopback demo. /check reads a draft; nothing is forwarded or stored as text."""

import argparse
import json
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import torch

from guard_model import FLAG_AT, Learner, Watch

WEB = Path(__file__).parent / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.mjs": ("app.mjs", "text/javascript"),
    "/guard.mjs": ("guard.mjs", "text/javascript"),
}
# Only these public prefixes may be trained on. Never train on a draft.
PREFIXES = ("atlas_live_", "orbit_test_")
MAX_BODY = 16384
MAX_TEXT = 2000  # characters of a draft, as the page allows


def make_server(learner: Learner, port: int = 8765) -> ThreadingHTTPServer:
    lock = threading.Lock()
    watch = Watch(learner)

    def learn(payload: dict[str, Any]) -> object:
        if set(payload) != {"prefix"} or payload["prefix"] not in PREFIXES:
            raise ValueError
        return learner.learn(payload["prefix"])

    def check(payload: dict[str, Any]) -> object:
        text = payload.get("text")
        if (
            set(payload) != {"text"}
            or not isinstance(text, str)
            or not 0 < len(text) <= MAX_TEXT
        ):
            raise ValueError
        odd = watch.check(text)
        return {
            "odd": odd,
            "flagged": any(sighting["seen"] >= FLAG_AT for sighting in odd),
            "flag_at": FLAG_AT,
            "saved": len(watch.seen),
        }

    def reset(payload: dict[str, Any]) -> object:
        if payload:
            raise ValueError
        watch.seen.clear()
        return {}

    routes: dict[str, Callable[[dict[str, Any]], object]] = {
        "/learn": learn,
        "/check": check,
        "/reset": reset,
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            # Do not persist request paths, headers or bodies.
            pass

        def reply(
            self, status: int, body: bytes = b"", mime: str = "application/json"
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'; object-src 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.headers.get("Host") != host:
                self.reply(403)
            elif self.path == "/patterns":
                self.reply(200, json.dumps(PREFIXES).encode())
            elif self.path == "/saved":
                self.reply(200, json.dumps(len(watch.seen)).encode())
            elif self.path in ASSETS:
                name, mime = ASSETS[self.path]
                self.reply(200, (WEB / name).read_bytes(), mime)
            else:
                self.reply(404)

        def do_POST(self) -> None:
            if (
                self.headers.get("Host") != host
                or self.headers.get("Origin") != "http://" + host
            ):
                self.reply(403)
                return
            route = routes.get(self.path)
            if route is None:
                self.reply(404)
                return
            if self.headers.get("Content-Type") != "application/json":
                self.reply(415)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BODY:
                    raise ValueError
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError
                with lock:
                    result = route(payload)
            except (ValueError, UnicodeError, RecursionError):
                self.reply(400)
            except RuntimeError:
                self.reply(503)
            else:
                self.reply(200, json.dumps(result).encode())

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    host = f"127.0.0.1:{server.server_port}"
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    torch.set_num_threads(4)
    with make_server(Learner(), args.port) as server:
        print(f"Prompt Guard: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
