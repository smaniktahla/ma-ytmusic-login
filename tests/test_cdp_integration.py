"""Reads cookies from a real Chromium launched by Playwright. Skipped when Playwright is missing."""

import tempfile

import pytest

from ytlogin import cdp
from ytlogin.cookies import build_cookie_header

sync_api = pytest.importorskip("playwright.sync_api")
PORT = 19444


def test_reads_cookies_from_running_browser():
    with sync_api.sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
        ctx = p.chromium.launch_persistent_context(
            profile, headless=True, args=[f"--remote-debugging-port={PORT}"]
        )
        try:
            ctx.add_cookies([
                {"name": "__Secure-3PAPISID", "value": "fake-sapisid", "domain": ".youtube.com", "path": "/", "secure": True},
                {"name": "SID", "value": "fake-sid", "domain": ".youtube.com", "path": "/", "secure": True},
                {"name": "NID", "value": "n", "domain": ".google.com", "path": "/", "secure": True},
            ])
            cookies = cdp.get_all_cookies(PORT)
        finally:
            ctx.close()
    assert build_cookie_header(cookies) == "__Secure-3PAPISID=fake-sapisid; SID=fake-sid"


def test_missing_browser_gives_clear_error():
    with pytest.raises(cdp.BrowserNotFound):
        cdp.get_all_cookies(port=1)
