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


def _connected_app(tmp_path, ma_port, rx_port):
    from ytlogin.gui import App

    FakeMA(ma_port)
    app = App(Workflow(SettingsStore(tmp_path, use_keyring=False), receiver_port=rx_port), tray_factory=FakeTray)
    app.server_var.set(f"127.0.0.1:{ma_port}"); app.user_var.set("user"); app.pass_var.set("pw")
    app.connect_btn.invoke(); _pump(app, 2.0)
    app._step2_done = True
    return app


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no display (run with xvfb-run)")
def test_closing_quits_by_default_and_hides_to_tray_only_when_the_option_is_on(tmp_path):
    FakeTray.started = False
    (tmp_path / "a").mkdir()
    app = _connected_app(tmp_path / "a", 18841, 19841)
    assert app.tray_var.get() is False                      # off by default
    app.on_close()                                          # quits: nothing hidden, no tray
    assert app._tray is None and not FakeTray.started

    (tmp_path / "b").mkdir()
    app = _connected_app(tmp_path / "b", 18843, 19843)
    try:
        app.tray_var.set(True); app.on_tray_toggle()
        app.on_close(); app.update()
        assert FakeTray.started and app._tray is not None and app.state() == "withdrawn"
        assert app.wf.receiver._server is not None          # still listening for the extension
        app._tray.on_open(); _pump(app, 0.5)                # "Open" from the tray menu
        assert app.state() == "normal" and app._tray is None
    finally:
        try: app.quit_app()
        except Exception: pass
        gc.collect()


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no display (run with xvfb-run)")
def test_account_name_is_filled_in_but_never_overwrites_the_user(tmp_path):
    from ytlogin.gui import App

    FakeMA(18871)
    app = App(Workflow(SettingsStore(tmp_path, use_keyring=False), receiver_port=19871), tray_factory=FakeTray)
    try:
        assert app.label_row.winfo_manager() == "pack"              # the box is always there
        app.server_var.set("127.0.0.1:18871"); app.user_var.set("user"); app.pass_var.set("pw")
        app.connect_btn.invoke(); _pump(app, 2.5)
        assert app.label_var.get() == "me"                           # discovered and filled in
        app.label_var.set("my own choice"); app.autofill_account(); _pump(app, 1.5)
        assert app.label_var.get() == "my own choice"                # what the user typed is never replaced
        assert app.label_row.winfo_manager() == "pack"
    finally:
        app.quit_app(); del app; gc.collect()


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no display (run with xvfb-run)")
def test_every_log_line_names_its_step(tmp_path):
    from ytlogin.gui import App

    FakeMA(18872)
    app = App(Workflow(SettingsStore(tmp_path, use_keyring=False), receiver_port=19872), tray_factory=FakeTray)
    try:
        app.server_var.set("127.0.0.1:18872"); app.user_var.set("user"); app.pass_var.set("pw")
        app.connect_btn.invoke(); _pump(app, 2.5)
        app.wf.receiver.header, app.wf.receiver.received_at = "__Secure-3PAPISID=a; SID=1", time.time()
        _pump(app, 4.0)
        app.send_btn.invoke(); _pump(app, 3.0)
        lines = [l for l in app.log_text.get("1.0", "end").splitlines() if l.strip()]
        assert all(l[8:10] == "  " and l[10:16] in ("STEP 1", "STEP 2", "STEP 3", "APP   ") and l[16:18] == "  " for l in lines), lines
        text = "\n".join(lines)
        assert "STEP 1  Signing in to Music Assistant" in text
        assert "STEP 2  Chrome is linked" in text
        assert "STEP 3  Sending your YouTube session" in text
        assert "APP     Ready." in text
    finally:
        app.quit_app(); del app; gc.collect()
