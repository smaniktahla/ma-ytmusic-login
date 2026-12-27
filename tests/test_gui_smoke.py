"""Builds the window under a virtual display and drives it through the fake workflow. Skipped without Tk or a display."""

import gc
import os
import time

import pytest

tk = pytest.importorskip("tkinter")

from ytlogin import cdp  # noqa: E402
from ytlogin.credentials import SettingsStore  # noqa: E402
from ytlogin.workflow import Workflow  # noqa: E402

from tests.test_workflow import COOKIES, FakeMA  # noqa: E402


def _pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no display (run with xvfb-run)")
def test_full_flow_through_the_window(tmp_path, monkeypatch):
    from ytlogin.gui import App

    FakeMA(18831)
    monkeypatch.setattr(cdp, "get_all_cookies", lambda *a, **k: COOKIES)
    app = App(Workflow(SettingsStore(tmp_path, use_keyring=False), verify_seconds=3, receiver_port=19831))
    try:
        app.server_var.set("127.0.0.1:18831"); app.user_var.set("salil"); app.pass_var.set("pw")
        app.connect_btn.invoke(); _pump(app, 2.0)
        assert app.wf.is_connected() and app.pass_var.get() == ""
        assert "Connected" in app.s1_done_label.cget("text")
        _pump(app, 4.0)  # signin poll
        assert "signed in" in app.s2_state.cget("text")
        app.send_btn.invoke(); _pump(app, 3.0)
        assert "loading in Music Assistant" in app.s3_state.cget("text")
    finally:
        app.on_close()
        del app
        gc.collect()


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no display (run with xvfb-run)")
def test_window_shows_chrome_session_from_extension(tmp_path):
    from ytlogin.gui import App

    app = App(Workflow(SettingsStore(tmp_path, use_keyring=False), receiver_port=19832))
    try:
        app.wf.receiver.header, app.wf.receiver.received_at = "__Secure-3PAPISID=a; SID=1", time.time()
        _pump(app, 4.0)
        assert "Chrome is signed in" in app.s2_state.cget("text")
    finally:
        app.on_close()
        del app
        gc.collect()
