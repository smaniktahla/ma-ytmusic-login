"""Read cookies from a running Chromium-family browser over the DevTools protocol.

The browser must have been started normally (no automation flags, or Google refuses the
sign-in) with --remote-debugging-port and its own --user-data-dir.
"""

from __future__ import annotations

import json
import urllib.request
from typing import Any

import websocket  # websocket-client


class BrowserNotFound(RuntimeError):
    """No browser is listening on the debugging port."""


def _ws_url(port: int) -> str:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=3) as resp:
            return json.load(resp)["webSocketDebuggerUrl"]
    except OSError as err:
        raise BrowserNotFound(
            f"Nothing is listening on debugging port {port}. Is the helper browser window open?"
        ) from err


def get_all_cookies(port: int = 9222, timeout: float = 10.0) -> list[dict[str, Any]]:
    """Return every cookie the browser holds (CDP Storage.getCookies, browser-wide)."""
    ws = websocket.create_connection(_ws_url(port), timeout=timeout, suppress_origin=True)
    try:
        ws.send(json.dumps({"id": 1, "method": "Storage.getCookies"}))
        while True:
            reply = json.loads(ws.recv())
            if reply.get("id") == 1:
                if "error" in reply:
                    raise RuntimeError(f"Browser refused cookie read: {reply['error']}")
                return reply["result"]["cookies"]
    finally:
        ws.close()


def browser_command(profile_dir: str, port: int = 9222, url: str = "https://music.youtube.com") -> list[str]:
    """Command line that starts Edge/Chrome as a plain, non-automated, separate-profile window."""
    return [
        f"--user-data-dir={profile_dir}",
        f"--remote-debugging-port={port}",
        "--no-first-run",
        "--no-default-browser-check",
        url,
    ]
