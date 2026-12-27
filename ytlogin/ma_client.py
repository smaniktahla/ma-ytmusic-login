"""Minimal Music Assistant websocket API client, just enough to reconfigure the YouTube Music provider.

Protocol (from the server code of Music Assistant 2.11):
  send {"message_id": "...", "command": "auth", "args": {"token": "..."}}
  commands used: config/providers, config/providers/reconfigure, config/flows/submit
"""

from __future__ import annotations

import itertools
import json
from typing import Any

import websocket  # websocket-client


class MAError(RuntimeError):
    """Music Assistant returned an error."""


class MAClient:
    def __init__(self, base_url: str, token: str, timeout: float = 30.0) -> None:
        url = base_url.rstrip("/").replace("https://", "wss://").replace("http://", "ws://")
        self._ws = websocket.create_connection(f"{url}/ws", timeout=timeout)
        self._ids = itertools.count(1)
        json.loads(self._ws.recv())  # server info banner
        self.call("auth", token=token)

    def call(self, command: str, **args: Any) -> Any:
        mid = str(next(self._ids))
        self._ws.send(json.dumps({"message_id": mid, "command": command, "args": args}))
        while True:
            msg = json.loads(self._ws.recv())
            if str(msg.get("message_id")) != mid:
                continue  # event or an unrelated reply
            if "error_code" in msg:
                raise MAError(f"{command}: {msg.get('details') or msg.get('error_code')}")
            return msg.get("result")

    def close(self) -> None:
        self._ws.close()

    def ytmusic_instance_id(self) -> str:
        """Instance id of the configured YouTube Music provider."""
        for conf in self.call("config/providers"):
            if conf.get("domain") == "ytmusic":
                return conf["instance_id"]
        raise MAError("YouTube Music is not set up in Music Assistant yet (add it once first)")

    def push_ytmusic_cookie(self, username: str, cookie: str) -> dict[str, Any]:
        """Run the provider's reconfigure flow with the new cookie. Returns the final step."""
        step = self.call("config/providers/reconfigure", instance_id=self.ytmusic_instance_id())
        if step.get("type") != "form":
            raise MAError(f"Unexpected first step: {step.get('type')}")
        values = {e["key"]: e.get("value", e.get("default_value")) for e in step["entries"]}
        values["username"] = username
        values["cookie"] = cookie
        result = self.call("config/flows/submit", flow_id=step["flow_id"], values=values)
        if result.get("errors"):
            raise MAError(f"Music Assistant rejected the cookie: {result['errors']}")
        return result
