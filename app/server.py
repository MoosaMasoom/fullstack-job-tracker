"""HTTP layer: REST API + static frontend, using only http.server.

Auth-lite (DEMO ONLY): write requests (POST/PUT/DELETE) must send header
``X-Demo-Token: demo-token`` (override with env JOB_TRACKER_TOKEN). This is a
shared-secret demo gate to show where auth hooks in — it is NOT production
authentication: no users, no passwords, no hashing, no sessions/JWT, no TLS.
"""
from __future__ import annotations

import json
import mimetypes
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .db import JobStore, ValidationError

STATIC_DIR = Path(__file__).parent / "static"
DEMO_TOKEN = os.environ.get("JOB_TRACKER_TOKEN", "demo-token")


def is_authorized(headers, token: str = DEMO_TOKEN) -> bool:
    """Auth-lite check for write requests. Constant-shape comparison is enough
    for a demo gate; production would use real auth (see README limitations)."""
    supplied = headers.get("X-Demo-Token", "") if hasattr(headers, "get") else ""
    return bool(token) and supplied == token


def make_handler(store: JobStore, token: str = DEMO_TOKEN):
    lock = threading.Lock()  # sqlite connection is shared across handler threads

    class Handler(BaseHTTPRequestHandler):
        server_version = "JobTracker/1.0"

        # -- helpers ------------------------------------------------------
        def _send_json(self, status: int, payload) -> None:
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                raise ValidationError("request body is not valid JSON") from None
            if not isinstance(data, dict):
                raise ValidationError("request body must be a JSON object")
            return data

        def _require_auth(self) -> bool:
            if is_authorized(self.headers, token):
                return True
            self._send_json(401, {"error": "missing or wrong X-Demo-Token header (demo auth-lite)"})
            return False

        def log_message(self, fmt, *args):  # keep test/demo output clean
            pass

        # -- routing --------------------------------------------------------
        def do_GET(self):
            parsed = urlparse(self.path)
            path, query = parsed.path, {k: v[0] for k, v in parse_qs(parsed.query).items()}
            try:
                with lock:
                    if path == "/api/health":
                        return self._send_json(200, {"status": "ok"})
                    if path == "/api/stats":
                        return self._send_json(200, store.stats())
                    if path == "/api/applications":
                        return self._send_json(200, {"applications": store.list(
                            q=query.get("q", ""), status=query.get("status", ""),
                            company=query.get("company", ""))})
                    if path.startswith("/api/applications/"):
                        app = store.get(self._app_id(path))
                        if app is None:
                            return self._send_json(404, {"error": "application not found"})
                        return self._send_json(200, app)
                return self._serve_static(path)
            except ValidationError as exc:
                return self._send_json(400, {"error": str(exc)})

        def do_POST(self):
            if urlparse(self.path).path != "/api/applications":
                return self._send_json(404, {"error": "not found"})
            if not self._require_auth():
                return
            try:
                with lock:
                    created = store.create(self._read_json())
                return self._send_json(201, created)
            except ValidationError as exc:
                return self._send_json(400, {"error": str(exc)})

        def do_PUT(self):
            path = urlparse(self.path).path
            if not path.startswith("/api/applications/"):
                return self._send_json(404, {"error": "not found"})
            if not self._require_auth():
                return
            try:
                with lock:
                    updated = store.update(self._app_id(path), self._read_json())
                if updated is None:
                    return self._send_json(404, {"error": "application not found"})
                return self._send_json(200, updated)
            except ValidationError as exc:
                return self._send_json(400, {"error": str(exc)})

        def do_DELETE(self):
            path = urlparse(self.path).path
            if not path.startswith("/api/applications/"):
                return self._send_json(404, {"error": "not found"})
            if not self._require_auth():
                return
            with lock:
                deleted = store.delete(self._app_id(path))
            if not deleted:
                return self._send_json(404, {"error": "application not found"})
            return self._send_json(200, {"deleted": True})

        @staticmethod
        def _app_id(path: str) -> int:
            tail = path.rstrip("/").rsplit("/", 1)[-1]
            if not tail.isdigit():
                raise ValidationError("application id must be an integer")
            return int(tail)

        def _serve_static(self, path: str):
            name = "index.html" if path in ("/", "") else path.lstrip("/")
            target = (STATIC_DIR / name).resolve()
            if STATIC_DIR.resolve() not in target.parents or not target.is_file():
                return self._send_json(404, {"error": "not found"})
            body = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8000, db_path: str = "jobs.sqlite3") -> None:
    store = JobStore(db_path)
    httpd = ThreadingHTTPServer((host, port), make_handler(store))
    print(f"Job Tracker running at http://{host}:{port}  (db: {db_path}, Ctrl+C to stop)")
    print("Demo auth-lite: writes need header  X-Demo-Token: demo-token  (NOT production auth)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        store.close()
