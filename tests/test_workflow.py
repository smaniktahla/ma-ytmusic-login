"""Workflow against a fake Music Assistant (protocol from the 2.11 server code) and a stubbed browser."""

import asyncio
import json
import threading
import time

import pytest
import websockets

from ytlogin import cdp, workflow
from ytlogin.credentials import SettingsStore
from ytlogin.ma_client import MAClient, MAError, normalize_url

COOKIES = [{"name": "__Secure-3PAPISID", "value": "abc", "domain": ".youtube.com"},
           {"name": "SID", "value": "1", "domain": ".youtube.com"}]


class FakeMA:
    """Just enough server: password 'pw', token checks, a ytmusic provider that heals after submit."""

    def __init__(self, port, configured=True):
        self.port, self.configured = port, configured
        self.seen, self.long_token = [], "long-lived-token"
        self.healthy, self.reject = False, False
        loop = asyncio.new_event_loop()

        async def handler(ws):
            await ws.send(json.dumps({"server_version": "2.11.3"}))
            authed = False
            async for raw in ws:
                m = json.loads(raw); cmd, a = m["command"], m["args"]
                self.seen.append((cmd, a))
                err = None
                if cmd == "auth/login":
                    res = ({"success": True, "access_token": "session", "user": {"username": "user"}} if a.get("password") == "pw"
                           else {"success": False, "error": "Login failed.", "translation_key": "login_failed"})
                elif cmd == "auth":
                    ok = a.get("token") in ("session", self.long_token)
                    authed = ok
                    res, err = ({"ok": True}, None) if ok else (None, "invalid token")
                elif not authed:
                    res, err = None, "auth required"
                elif cmd == "auth/token/create":
                    res = self.long_token
                elif cmd == "config/providers":
                    res = ([{"domain": "ytmusic", "instance_id": "ytmusic--x", "enabled": True,
                             "last_error": None if self.healthy else {"message": "cookies expired"}}]
                           if self.configured else [])
                elif cmd in ("config/providers/reconfigure", "config/providers/setup"):
                    res = {"flow_id": "f1", "type": "form", "entries": [
                        {"key": "username", "value": "me" if self.configured else None},
                        {"key": "cookie"}, {"key": "po_token_server_url", "default_value": "http://p:4416"}]}
                elif cmd == "config/flows/submit":
                    if self.configured and a["values"].get("username") != "me":
                        res = {"type": "form", "errors": {"base": "This is a different account than the one this provider was set up with."}}
                    elif self.reject:
                        res = {"type": "form", "errors": {"base": "bad cookie"}}
                    else:
                        self.healthy, self.configured = True, True
                        res = {"type": "finish"}
                else:
                    res = None
                reply = {"message_id": m["message_id"]}
                reply.update({"error_code": 1, "details": err} if err else {"result": res})
                await ws.send(json.dumps(reply))

        def run():
            asyncio.set_event_loop(loop)
            async def main():
                async with websockets.serve(handler, "127.0.0.1", port):
                    await asyncio.Future()
            try:
                loop.run_until_complete(main())
            except asyncio.CancelledError:
                pass
        threading.Thread(target=run, daemon=True).start()
        time.sleep(0.3)


@pytest.fixture
def store(tmp_path):
    return SettingsStore(tmp_path, use_keyring=False)


def wf(store, port):
    return workflow.Workflow(store, client_factory=MAClient, verify_seconds=3, receiver_port=port + 1000)


def test_normalize_url():
    assert normalize_url("10.10.10.105") == "http://10.10.10.105:8095"
    assert normalize_url("http://h:9000/") == "http://h:9000"
    with pytest.raises(MAError):
        normalize_url("  ")


def test_connect_saves_token_not_password(store):
    FakeMA(18811)
    w = wf(store, 18811)
    r = w.connect("127.0.0.1:18811", "user", "pw")
    assert r.ok, r.message
    assert store.get_token("http://127.0.0.1:18811") == "long-lived-token"
    assert "pw" not in (store._file.read_text())
    assert w.is_connected()


def test_connect_wrong_password(store):
    FakeMA(18812)
    r = wf(store, 18812).connect("127.0.0.1:18812", "user", "nope")
    assert not r.ok and "password" in r.message.lower()


def test_send_pushes_cookie_and_confirms(store, monkeypatch):
    ma = FakeMA(18813)
    w = wf(store, 18813); assert w.connect("127.0.0.1:18813", "user", "pw").ok
    monkeypatch.setattr(cdp, "get_all_cookies", lambda *a, **k: COOKIES)
    r = w.send()
    assert r.ok, r.message
    submit = [a for c, a in ma.seen if c == "config/flows/submit"][0]
    assert submit["values"]["cookie"] == "__Secure-3PAPISID=abc; SID=1"
    assert submit["values"]["username"] == "me" and submit["values"]["po_token_server_url"] == "http://p:4416"


def test_first_time_setup_needs_account_label(store, monkeypatch):
    ma = FakeMA(18814, configured=False)
    w = wf(store, 18814); assert w.connect("127.0.0.1:18814", "user", "pw").ok
    monkeypatch.setattr(cdp, "get_all_cookies", lambda *a, **k: COOKIES)
    assert "account name" in w.send().message
    r = w.send("me@example.com")
    assert r.ok and any(c == "config/providers/setup" for c, _ in ma.seen)


def test_send_when_not_signed_in(store, monkeypatch):
    FakeMA(18815)
    w = wf(store, 18815); assert w.connect("127.0.0.1:18815", "user", "pw").ok
    monkeypatch.setattr(cdp, "get_all_cookies", lambda *a, **k: [{"name": "SID", "value": "1", "domain": ".youtube.com"}])
    r = w.send(); assert not r.ok and "Sign in" in r.message


def test_send_when_window_closed(store, monkeypatch):
    FakeMA(18816)
    w = wf(store, 18816); assert w.connect("127.0.0.1:18816", "user", "pw").ok
    def boom(*a, **k): raise cdp.BrowserNotFound("x")
    monkeypatch.setattr(cdp, "get_all_cookies", boom)
    r = w.send(); assert not r.ok and "extension" in r.message


def test_rejected_cookie_is_reported(store, monkeypatch):
    ma = FakeMA(18817); ma.reject = True
    w = wf(store, 18817); assert w.connect("127.0.0.1:18817", "user", "pw").ok
    monkeypatch.setattr(cdp, "get_all_cookies", lambda *a, **k: COOKIES)
    r = w.send(); assert not r.ok and "rejected" in r.message


def test_revoked_token_asks_to_reconnect_and_forgets_it(store):
    FakeMA(18818)
    w = wf(store, 18818); assert w.connect("127.0.0.1:18818", "user", "pw").ok
    store.set_token("http://127.0.0.1:18818", "revoked")
    r = w.check_status(); assert not r.ok and "Connect again" in r.message
    assert not w.is_connected()


def test_check_status(store):
    ma = FakeMA(18819)
    w = wf(store, 18819); assert w.connect("127.0.0.1:18819", "user", "pw").ok
    assert not w.check_status().ok
    ma.healthy = True
    assert w.check_status().ok


def test_login_reply_uses_access_token_key():
    """Regression: the websocket login reply names the token access_token, not token."""
    FakeMA(18821)
    client = MAClient("127.0.0.1:18821")
    assert client.login("user", "pw") == "session"
    with pytest.raises(MAError, match="Wrong"):
        client.login("user", "bad")


def test_send_uses_cookies_from_the_extension_when_present(store, monkeypatch):
    """The normal path now: Chrome's session arrives through the receiver, no browser window involved."""
    ma = FakeMA(18822)
    w = wf(store, 18822); assert w.connect("127.0.0.1:18822", "user", "pw").ok
    def must_not_run(*a, **k): raise AssertionError("fallback window must not be used")
    monkeypatch.setattr(cdp, "get_all_cookies", must_not_run)
    w.receiver.header, w.receiver.received_at = "__Secure-3PAPISID=fromchrome; SID=9", time.time()
    assert w.signin_state()
    assert w.send().ok
    submit = [a for c, a in ma.seen if c == "config/flows/submit"][0]
    assert submit["values"]["cookie"] == "__Secure-3PAPISID=fromchrome; SID=9"


def test_auto_send_when_extension_reports_a_changed_session(store):
    ma = FakeMA(18823)
    w = wf(store, 18823); assert w.connect("127.0.0.1:18823", "user", "pw").ok
    w.receiver.header, w.receiver.received_at = "__Secure-3PAPISID=rotated; SID=9", time.time()
    w._on_cookie("__Secure-3PAPISID=rotated; SID=9", True)
    for _ in range(50):
        if w.last_auto: break
        time.sleep(0.2)
    assert w.last_auto and w.last_auto.ok
    n = sum(1 for c, _ in ma.seen if c == "config/flows/submit")
    w._on_cookie("__Secure-3PAPISID=rotated; SID=9", True)   # same header again: nothing to do
    time.sleep(0.5)
    assert sum(1 for c, _ in ma.seen if c == "config/flows/submit") == n


def test_extension_folder_is_copied_out(store):
    folder = wf(store, 18824).extension_folder()
    assert (folder / "manifest.json").exists() and (folder / "background.js").exists()


def test_what_the_user_typed_is_sent_and_music_assistant_gets_the_last_word(store, monkeypatch):
    """The app does not second-guess the box: a different name is sent, and Music Assistant's refusal is shown."""
    ma = FakeMA(18825)
    w = wf(store, 18825); assert w.connect("127.0.0.1:18825", "user", "pw").ok
    monkeypatch.setattr(cdp, "get_all_cookies", lambda *a, **k: COOKIES)
    r = w.send("something-else")
    assert not r.ok and "different account" in r.message
    assert [a for c, a in ma.seen if c == "config/flows/submit"][0]["values"]["username"] == "something-else"
    assert w.send("me").ok                      # and the right name works


def test_existing_account_name_is_read_and_the_flow_is_cancelled(store):
    ma = FakeMA(18826)
    w = wf(store, 18826); assert w.connect("127.0.0.1:18826", "user", "pw").ok
    assert w.existing_account_name() == "me"
    assert any(c == "config/flows/abort" for c, _ in ma.seen)
    FakeMA(18827, configured=False)
    w2 = wf(store, 18827); assert w2.connect("127.0.0.1:18827", "user", "pw").ok
    assert w2.existing_account_name() is None
