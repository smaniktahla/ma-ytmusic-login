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
        app.server_var.set("127.0.0.1:18831"); app.user_var.set("user"); app.pass_var.set("pw")
        app.connect_btn.invoke(); _pump(app, 2.0)
        assert app.wf.is_connected() and app.pass_var.get() == ""
        assert "Connected" in app.s1_done_label.cget("text")
        _pump(app, 4.0)  # signin poll
        assert "signed in" in app.s2_state.cget("text")
        app.send_btn.invoke(); _pump(app, 3.0)
        assert "loading in Music Assistant" in app.s3_state.cget("text")
    finally:
        app.quit_app()
        del app
        gc.collect()


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no display (run with xvfb-run)")
def test_window_shows_chrome_session_from_extension(tmp_path):
    from ytlogin.gui import App

    app = App(Workflow(SettingsStore(tmp_path, use_keyring=False), receiver_port=19832))
    try:
        app.wf.receiver.header, app.wf.receiver.received_at = "__Secure-3PAPISID=a; SID=1", time.time()
        _pump(app, 4.0)
        assert "Step 2 done" in app.s2_state.cget("text")
        assert "Step 2 done" in app.log_text.get("1.0", "end")
        assert os.path.exists(os.path.join(app.folder_var.get().replace("Extension files: ", ""), "manifest.json"))
    finally:
        app.quit_app()
        del app
        gc.collect()


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no display (run with xvfb-run)")
def test_steps_are_numbered_and_gated_and_setup_copies_the_folder(tmp_path, monkeypatch):
    from ytlogin import browser
    from ytlogin.gui import App

    opened = []
    monkeypatch.setattr(browser, "open_extensions_page", lambda profile=None: opened.append(profile) or True)
    app = App(Workflow(SettingsStore(tmp_path, use_keyring=False), receiver_port=19833))
    try:
        titles = [app.s1.cget("text"), app.s2.cget("text"), app.s3.cget("text")]
        assert [t.split(":")[0] for t in titles] == ["Step 1 of 3", "Step 2 of 3", "Step 3 of 3"]
        app.update()
        assert "disabled" in app.setup_btn.state() and "disabled" in app.send_btn.state()  # nothing before step 1
        app.setup_btn.state(["!disabled"])
        app.setup_btn.invoke(); app.update()
        assert opened and app.clipboard_get().endswith("extension")
        app.on_copy_url(); app.update()
        assert app.clipboard_get() == "chrome://extensions"
        app.on_copy_folder(); app.update()
        assert app.clipboard_get().endswith("extension")
    finally:
        app.quit_app()
        del app
        gc.collect()


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no display (run with xvfb-run)")
def test_first_run_discovers_and_fills_the_address(tmp_path, monkeypatch):
    from ytlogin import discovery
    from ytlogin.gui import App

    srv = discovery.Server("Home MA", "http://192.168.0.20:8095", "2.11.3", "id1", "scan")
    monkeypatch.setattr(discovery, "discover", lambda *a, **k: [srv])
    app = App(Workflow(SettingsStore(tmp_path, use_keyring=False), receiver_port=19834))
    try:
        assert app.server_var.get() == ""            # nothing personal pre-filled
        _pump(app, 2.0)
        assert app.server_var.get() == "http://192.168.0.20:8095"
        assert "Found" in app.s1_state.cget("text") and "Home MA" in app.log_text.get("1.0", "end")
    finally:
        app.quit_app()
        del app
        gc.collect()


class FakeTray:
    started = False
    def __init__(self, on_open, on_quit): self.on_open, self.on_quit, self.stopped = on_open, on_quit, False
    def start(self): FakeTray.started = True; return True
    def notify(self, text): self.note = text
    def stop(self): self.stopped = True


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no display (run with xvfb-run)")
def test_closing_the_window_hides_to_tray_when_auto_updates_are_on(tmp_path):
    from ytlogin.gui import App

    FakeMA(18841)
    app = App(Workflow(SettingsStore(tmp_path, use_keyring=False), receiver_port=19841), tray_factory=FakeTray)
    try:
        app.server_var.set("127.0.0.1:18841"); app.user_var.set("user"); app.pass_var.set("pw")
        app.connect_btn.invoke(); _pump(app, 2.0)
        app._step2_done = True
        app.on_close(); app.update()
        assert FakeTray.started and app._tray is not None and app.state() == "withdrawn"
        assert app.wf.receiver._server is not None            # still listening for the extension
        app._tray.on_open(); _pump(app, 0.5)                   # "Open" from the tray menu
        assert app.state() == "normal" and app._tray is None
        app.auto_var.set(False); app.on_auto_toggle()
        app.on_close()                                         # auto-updates off: just quits
    finally:
        try: app.quit_app()
        except Exception: pass
        gc.collect()
