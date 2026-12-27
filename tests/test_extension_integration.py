"""Loads the real extension into Chromium (needs Playwright and a display) and checks cookies arrive."""

import os
import tempfile
import time

import pytest

from ytlogin.receiver import Receiver

sync_api = pytest.importorskip("playwright.sync_api")
EXT = os.path.join(os.path.dirname(__file__), "..", "extension")


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="needs a display (xvfb-run)")
def test_extension_delivers_cookies_to_receiver():
    rx = Receiver(47890)  # the extension's fixed port
    rx.start()
    try:
        with sync_api.sync_playwright() as p, tempfile.TemporaryDirectory() as prof:
            ctx = p.chromium.launch_persistent_context(
                prof, headless=False,
                args=[f"--disable-extensions-except={os.path.abspath(EXT)}", f"--load-extension={os.path.abspath(EXT)}"])
            try:
                if not ctx.service_workers:
                    ctx.wait_for_event("serviceworker", timeout=15000)
                ctx.add_cookies([
                    {"name": "__Secure-3PAPISID", "value": "fake-sapisid", "domain": ".youtube.com", "path": "/", "secure": True},
                    {"name": "SID", "value": "fake-sid", "domain": ".youtube.com", "path": "/", "secure": True},
                ])
                deadline = time.time() + 20  # the extension waits 5 s after a cookie change
                while not rx.has_session() and time.time() < deadline:
                    time.sleep(0.5)
            finally:
                ctx.close()
        assert rx.header is not None, "extension never delivered cookies"
        assert "__Secure-3PAPISID=fake-sapisid" in rx.header and "SID=fake-sid" in rx.header
    finally:
        rx.stop()
