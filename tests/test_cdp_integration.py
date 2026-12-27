"""Runs against a real Chromium if one can be found; skipped otherwise."""

import glob
import json
import os
import subprocess
import tempfile
import time
import urllib.request

import pytest
import websocket

from ytlogin import cdp
from ytlogin.cookies import build_cookie_header

CANDIDATES = glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome"))
PORT = 19222


@pytest.mark.skipif(not CANDIDATES, reason="no Chromium available")
def test_reads_cookies_from_running_browser():
    with tempfile.TemporaryDirectory() as profile:
        args = [CANDIDATES[0], "--headless=new", "--no-sandbox", "--disable-gpu", "about:blank"]
        # same flags the real helper uses, plus headless so it runs on a server
        args[1:1] = cdp.browser_command(profile, PORT, "about:blank")[:-1]
        proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=1)
                    break
                except OSError:
                    time.sleep(0.2)
            ws = websocket.create_connection(cdp._ws_url(PORT), timeout=5, suppress_origin=True)
            try:
                for i, (n, v) in enumerate([("__Secure-3PAPISID", "fake-sapisid"), ("SID", "fake-sid")], 1):
                    ws.send(json.dumps({"id": i, "method": "Storage.setCookies", "params": {"cookies": [
                        {"name": n, "value": v, "domain": ".youtube.com", "path": "/", "secure": True}]}}))
                    json.loads(ws.recv())
            except websocket.WebSocketTimeoutException:
                # Seen in the sandbox this was written in: Chromium 151 headless never answers
                # any cookie command there, so this path is NOT verified by this test. Check on
                # the real Windows/Edge setup.
                pytest.skip("this Chromium does not answer cookie commands in this environment")
            finally:
                ws.close()
            header = build_cookie_header(cdp.get_all_cookies(PORT))
            assert "__Secure-3PAPISID=fake-sapisid" in header and "SID=fake-sid" in header
        finally:
            proc.terminate()
            proc.wait(timeout=10)


def test_missing_browser_gives_clear_error():
    with pytest.raises(cdp.BrowserNotFound):
        cdp.get_all_cookies(port=1)
