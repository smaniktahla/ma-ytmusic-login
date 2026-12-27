"""MAClient against a fake Music Assistant websocket server (protocol from the 2.11 server code)."""

import asyncio
import json
import threading

import pytest
import websockets

from ytlogin.ma_client import MAClient, MAError

STEP = {"flow_id": "f1", "type": "form", "entries": [
    {"key": "username", "value": "old"}, {"key": "cookie", "value": "oldcookie"},
    {"key": "po_token_server_url", "default_value": "http://x:4416"}]}


def _server(submit_reply, port):
    seen = []

    async def handler(ws):
        await ws.send(json.dumps({"server_version": "2.11.3"}))
        async for raw in ws:
            m = json.loads(raw)
            seen.append((m["command"], m["args"]))
            cmd = m["command"]
            result = {"auth": {"ok": True}, "config/providers": [{"domain": "ytmusic", "instance_id": "ytmusic--abc"}],
                      "config/providers/reconfigure": STEP, "config/flows/submit": submit_reply}[cmd]
            await ws.send(json.dumps({"message_id": m["message_id"], "result": result}))

    loop = asyncio.new_event_loop()

    def run():
        asyncio.set_event_loop(loop)
        async def main():
            async with websockets.serve(handler, "127.0.0.1", port):
                await asyncio.Future()
        try:
            loop.run_until_complete(main())
        except asyncio.CancelledError:
            pass

    t = threading.Thread(target=run, daemon=True)
    t.start()
    import time; time.sleep(0.3)
    return seen


def test_push_runs_reconfigure_flow_and_submits_new_cookie():
    seen = _server({"flow_id": "f1", "type": "finish"}, 18801)
    client = MAClient("http://127.0.0.1:18801")
    client.authenticate("tok")
    client.push_ytmusic_cookie("__Secure-3PAPISID=abc", "me@example.com")
    assert seen[0] == ("auth", {"token": "tok"})
    submit = [a for c, a in seen if c == "config/flows/submit"][0]
    # an existing provider keeps its own account name; the label passed in is ignored
    assert submit["values"] == {"username": "old", "cookie": "__Secure-3PAPISID=abc",
                                "po_token_server_url": "http://x:4416"}
    client.close()


def test_rejected_cookie_raises():
    _server({"flow_id": "f1", "type": "form", "errors": {"base": "cookies_expired"}}, 18802)
    client = MAClient("http://127.0.0.1:18802")
    client.authenticate("tok")
    with pytest.raises(MAError, match="rejected"):
        client.push_ytmusic_cookie("c", "u")
