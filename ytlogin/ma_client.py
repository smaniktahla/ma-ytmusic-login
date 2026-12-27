"""Minimal Music Assistant websocket API client for the YouTube Music login workflow.

Protocol (from the server code of Music Assistant 2.11):
  send {"message_id": "...", "command": "<cmd>", "args": {...}}; replies carry "result" or "error_code".
  auth/login (no auth needed) -> {"success": true, "token": ...}; "auth" {"token"} authenticates the socket;
  auth/token/create {"name"} -> long-lived token; config/providers, config/providers/setup,
  config/providers/reconfigure, config/flows/submit, config/flows/abort for the provider.
"""

from __future__ import annotations

import itertools
import json
from typing import Any

import websocket  # websocket-client

DEFAULT_PORT = 8095
TOKEN_NAME = "ytmusic-login helper"


class MAError(RuntimeError):
    """Music Assistant returned an error, or could not be reached."""


def normalize_url(text: str) -> str:
    """'192.168.0.20', '192.168.0.20:8095' or 'http://host:8095/' -> 'http://host:8095'."""
    text = text.strip().rstrip("/")
    if not text:
        raise MAError("Enter the Music Assistant address, for example 192.168.0.20")
    if "://" not in text:
        text = "http://" + text
    scheme, rest = text.split("://", 1)
    if ":" not in rest:
        rest += f":{DEFAULT_PORT}"
    return f"{scheme}://{rest}"


class MAClient:
    def __init__(self, base_url: str, timeout: float = 30.0) -> None:
        self.base_url = normalize_url(base_url)
        ws_url = self.base_url.replace("https://", "wss://").replace("http://", "ws://")
        try:
            self._ws = websocket.create_connection(f"{ws_url}/ws", timeout=timeout)
        except (OSError, websocket.WebSocketException) as err:
            raise MAError(f"Could not reach Music Assistant at {self.base_url}: {err}") from err
        self._ids = itertools.count(1)
        json.loads(self._ws.recv())  # server info banner

    # -- plumbing -------------------------------------------------------------------------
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

    # -- authentication -------------------------------------------------------------------
    def authenticate(self, token: str) -> None:
        try:
            self.call("auth", token=token)
        except MAError as err:
            raise MAError("Music Assistant did not accept the saved token") from err

    def login(self, username: str, password: str) -> str:
        """Sign in with a Music Assistant account. Returns a short-lived session token."""
        result = self.call("auth/login", username=username, password=password, device_name=TOKEN_NAME)
        # Real 2.11 reply: {"success": true, "access_token": ..., "user": {...}} (the HTTP login says "token").
        token = result.get("access_token") or result.get("token") if isinstance(result, dict) else None
        if not isinstance(result, dict) or not result.get("success") or not token:
            raise MAError("Wrong Music Assistant username or password")
        return str(token)

    def create_long_lived_token(self) -> str:
        """Needs an authenticated socket. The password is never needed again after this."""
        return str(self.call("auth/token/create", name=TOKEN_NAME))

    # -- YouTube Music provider -----------------------------------------------------------
    def ytmusic_config(self) -> dict[str, Any] | None:
        for conf in self.call("config/providers"):
            if conf.get("domain") == "ytmusic":
                return conf
        return None

    def ytmusic_status(self) -> dict[str, Any]:
        """{'configured', 'ok', 'problem'} for the YouTube Music provider."""
        conf = self.ytmusic_config()
        if conf is None:
            return {"configured": False, "ok": False, "problem": "YouTube Music is not added to Music Assistant yet"}
        err = conf.get("last_error")
        problem = None
        if err:
            problem = err.get("message") if isinstance(err, dict) else str(err)
        return {"configured": True, "ok": not err and bool(conf.get("enabled", True)), "problem": problem}

    def ytmusic_account_name(self) -> str | None:
        """The account name the provider was set up with, read through its reconfigure form (then cancelled)."""
        conf = self.ytmusic_config()
        if conf is None:
            return None
        step = self.call("config/providers/reconfigure", instance_id=conf["instance_id"])
        try:
            for entry in step.get("entries", []):
                if entry.get("key") == "username":
                    return entry.get("value") or None
        finally:
            self.call("config/flows/abort", flow_id=step["flow_id"])
        return None

    def push_ytmusic_cookie(self, cookie: str, username: str | None = None) -> None:
        """Add (first time) or reconfigure the provider with this cookie."""
        conf = self.ytmusic_config()
        if conf is None:
            step = self.call("config/providers/setup", provider_domain="ytmusic")
        else:
            step = self.call("config/providers/reconfigure", instance_id=conf["instance_id"])
        if step.get("type") != "form":
            raise MAError(f"Unexpected first step from Music Assistant: {step.get('type')}")
        values = {e["key"]: e.get("value", e.get("default_value")) for e in step["entries"]}
        if username:  # whatever the user typed wins; Music Assistant answers if it will not accept it
            values["username"] = username
        if not values.get("username"):
            raise MAError("A YouTube Music account name is needed (any label, for example your Google email)")
        values["cookie"] = cookie
        result = self.call("config/flows/submit", flow_id=step["flow_id"], values=values)
        if result.get("errors"):
            raise MAError(f"Music Assistant rejected the cookie: {result['errors']}")
