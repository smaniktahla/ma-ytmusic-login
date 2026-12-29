import json
import urllib.error
import urllib.request

import pytest

from ytlogin.receiver import Receiver

C = [{"name": "__Secure-3PAPISID", "value": "abc", "domain": ".youtube.com"},
     {"name": "SID", "value": "1", "domain": ".youtube.com"}]


def post(port, body, origin="chrome-extension://abcdef", path="/cookies"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **({"Origin": origin} if origin else {})})
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, {}


@pytest.fixture
def rx():
    seen = []
    r = Receiver(18851, on_cookie=lambda h, ch: seen.append((h, ch)))
    r.start(); r.seen = seen
    yield r
    r.stop()


def test_accepts_extension_post_and_reports_changes(rx):
    assert post(18851, {"cookies": C}) == (200, {"signed_in": True})
    assert rx.has_session() and rx.header == "__Secure-3PAPISID=abc; SID=1"
    post(18851, {"cookies": C})
    assert [ch for _, ch in rx.seen] == [True, False]


def test_rejects_web_pages_and_missing_origin(rx):
    assert post(18851, {"cookies": C}, origin="https://evil.example")[0] == 403
    assert post(18851, {"cookies": C}, origin=None)[0] == 403
    assert not rx.has_session()


def test_signed_out_cookies_are_not_a_session(rx):
    code, body = post(18851, {"cookies": [{"name": "SID", "value": "1", "domain": ".youtube.com"}]})
    assert code == 200 and body["signed_in"] is False and not rx.has_session()


def test_garbage_is_rejected(rx):
    assert post(18851, {"nope": 1})[0] == 400
    assert post(18851, {"cookies": C}, path="/other")[0] == 404


def test_ping(rx):
    with urllib.request.urlopen("http://127.0.0.1:18851/ping", timeout=3) as r:
        assert json.load(r)["app"] == "ma-ytmusic-login"


def test_events_report_signed_out_and_signed_in():
    ev = []
    r = Receiver(18852, on_event=ev.append); r.start()
    try:
        post(18852, {"cookies": [{"name": "SID", "value": "1", "domain": ".youtube.com"}]})
        post(18852, {"cookies": C})
        post(18852, {"cookies": C})  # repeat: no new event
    finally:
        r.stop()
    assert len(ev) == 2 and "not signed in" in ev[0] and "signed-in" in ev[1]


def test_every_post_is_reported_with_whether_chrome_was_signed_in():
    posts = []
    r = Receiver(18852, on_post=posts.append)
    r.start()
    try:
        post(18852, {"cookies": C})
        post(18852, {"cookies": [{"name": "PREF", "value": "x", "domain": ".youtube.com"}]})
        post(18852, {"cookies": C}, origin="https://evil.example")  # a web page: not reported
    finally:
        r.stop()
    assert posts == [True, False]

