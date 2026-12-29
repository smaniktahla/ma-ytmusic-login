"""Local listener the Chrome extension posts the signed-in YouTube cookies to (127.0.0.1 only)."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from .cookies import CookieError, build_cookie_header

PORT = 47890
MAX_BODY = 512 * 1024


class Receiver:
    def __init__(self, port: int = PORT, on_cookie: Callable[[str, bool], None] | None = None,
                 on_event: Callable[[str], None] | None = None,
                 on_post: Callable[[bool], None] | None = None) -> None:
        """on_cookie(header, changed) is called for every valid post; changed is False for a repeat."""
        self.port = port
        self.header: str | None = None
        self.received_at: float | None = None
        self._on_cookie = on_cookie
        self._on_event = on_event
        self._on_post = on_post
        self._seen_extension = False
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # keep the console quiet
                pass

            def _reply(self, code: int, body: dict | None = None) -> None:
                payload = json.dumps(body or {}).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def _from_extension(self) -> bool:
                # A web page cannot forge this header; only browser extensions send chrome-extension://
                return (self.headers.get("Origin") or "").startswith("chrome-extension://")

            def do_GET(self):
                self._reply(200, {"app": "ma-ytmusic-login"}) if self.path == "/ping" else self._reply(404)

            def do_POST(self):
                if self.path != "/cookies":
                    return self._reply(404)
                if not self._from_extension():
                    return self._reply(403, {"error": "extension only"})
                length = int(self.headers.get("Content-Length") or 0)
                if length <= 0 or length > MAX_BODY:
                    return self._reply(400, {"error": "bad size"})
                try:
                    data = json.loads(self.rfile.read(length))
                    header = build_cookie_header(data["cookies"])
                except CookieError as err:  # before ValueError: CookieError is a ValueError
                    outer._event("The Chrome extension is connected, but that Chrome profile is not signed in to "
                                 "YouTube. Sign in at music.youtube.com in it.")
                    outer._post(False)
                    return self._reply(200, {"signed_in": False, "message": str(err)})
                except (ValueError, KeyError, TypeError):
                    return self._reply(400, {"error": "bad body"})
                changed = header != outer.header
                if changed:
                    outer._event("The Chrome extension reported a signed-in YouTube session.")
                outer.header, outer.received_at = header, time.time()
                outer._post(True)
                if outer._on_cookie:
                    outer._on_cookie(header, changed)
                self._reply(200, {"signed_in": True})

        self._handler = Handler
        self._server: ThreadingHTTPServer | None = None

    def _post(self, signed_in: bool) -> None:
        if self._on_post:
            self._on_post(signed_in)

    def _event(self, text: str) -> None:
        if self._on_event:
            self._on_event(text)

    def start(self) -> None:
        """Bind 127.0.0.1:port and serve in a background thread. Safe to call twice."""
        if self._server is not None:
            return
        self._server = ThreadingHTTPServer(("127.0.0.1", self.port), self._handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    def has_session(self, max_age_s: float = 6 * 3600) -> bool:
        return bool(self.header and self.received_at and time.time() - self.received_at < max_age_s)
