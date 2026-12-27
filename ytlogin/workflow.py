"""The whole workflow, GUI-free so it can be tested: connect, sign in, send, check.

Step 1  connect()           sign in to Music Assistant once; mints and saves its own token
Step 2  open_signin_window  start the browser; signin_state() tells when you are signed in
Step 3  send()              read the cookies, give them to Music Assistant, confirm it loads
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from . import browser, cdp
from .cookies import CookieError, build_cookie_header, has_session
from .credentials import SettingsStore
from .ma_client import MAClient, MAError, normalize_url


class NeedsLogin(MAError):
    """No saved token, or Music Assistant no longer accepts it: sign in to Music Assistant again."""


@dataclass
class Result:
    ok: bool
    message: str


class Workflow:
    def __init__(self, store: SettingsStore | None = None, port: int = browser.DEBUG_PORT,
                 client_factory=MAClient, verify_seconds: float = 30.0) -> None:
        self.store = store or SettingsStore()
        self.port = port
        self._client_factory = client_factory
        self.verify_seconds = verify_seconds

    # ---- step 1: Music Assistant ------------------------------------------------------
    @property
    def server(self) -> str:
        return self.store.get("server", "")

    def is_connected(self) -> bool:
        return bool(self.server and self.store.get_token(self.server))

    def connect(self, url: str, username: str, password: str) -> Result:
        """Sign in with the Music Assistant account, save a long-lived token, forget the password."""
        base = normalize_url(url)
        if not username or not password:
            return Result(False, "Enter your Music Assistant username and password.")
        client = self._client_factory(base)
        try:
            client.authenticate(client.login(username, password))
            token = client.create_long_lived_token()
        except MAError as err:
            return Result(False, str(err))
        finally:
            client.close()
        self.store.set("server", base)
        self.store.set_token(base, token)
        return Result(True, f"Connected to {base}. The password was not saved.")

    def disconnect(self) -> None:
        if self.server:
            self.store.clear_token(self.server)

    def _client(self) -> MAClient:
        server, token = self.server, self.store.get_token(self.server) if self.server else None
        if not server or not token:
            raise NeedsLogin("Not connected to Music Assistant yet")
        client = self._client_factory(server)
        try:
            client.authenticate(token)
        except MAError as err:
            client.close()
            self.store.clear_token(server)
            raise NeedsLogin("Music Assistant no longer accepts the saved token. Connect again.") from err
        return client

    # ---- step 2: YouTube sign-in window ------------------------------------------------
    def open_signin_window(self) -> Result:
        try:
            return Result(True, browser.launch(self.port))
        except RuntimeError as err:
            return Result(False, str(err))

    def signin_state(self) -> bool:
        """True once the helper window holds a signed-in YouTube session."""
        try:
            return has_session(cdp.get_all_cookies(self.port, timeout=5))
        except (cdp.BrowserNotFound, OSError, RuntimeError):
            return False

    # ---- step 3: send ------------------------------------------------------------------
    def send(self, account_label: str | None = None) -> Result:
        try:
            header = build_cookie_header(cdp.get_all_cookies(self.port))
        except cdp.BrowserNotFound:
            return Result(False, "The sign-in window is not open. Use step 2 first.")
        except CookieError as err:
            return Result(False, str(err))
        try:
            client = self._client()
        except MAError as err:
            return Result(False, str(err))
        try:
            client.push_ytmusic_cookie(header, account_label or self.store.get("account_label") or None)
            if account_label:
                self.store.set("account_label", account_label)
            return self._confirm(client)
        except MAError as err:
            return Result(False, str(err))
        finally:
            client.close()

    def _confirm(self, client: MAClient) -> Result:
        """Music Assistant reloads the provider after a change; wait for it to report healthy."""
        deadline = time.monotonic() + self.verify_seconds
        status = client.ytmusic_status()
        while not status["ok"] and time.monotonic() < deadline:
            time.sleep(2)
            status = client.ytmusic_status()
        if status["ok"]:
            return Result(True, "YouTube Music is connected and loading in Music Assistant.")
        return Result(False, f"Sent, but Music Assistant reports a problem: {status['problem']}")

    # ---- anytime -----------------------------------------------------------------------
    def check_status(self) -> Result:
        try:
            client = self._client()
        except MAError as err:
            return Result(False, str(err))
        try:
            status = client.ytmusic_status()
        except MAError as err:
            return Result(False, str(err))
        finally:
            client.close()
        if status["ok"]:
            return Result(True, "YouTube Music is working in Music Assistant.")
        return Result(False, status["problem"] or "YouTube Music has a problem.")
