"""The whole workflow, GUI-free so it can be tested: connect, sign in, send, check.

Step 1  connect()           sign in to Music Assistant once; mints and saves its own token
Step 2  open_signin_window  start the browser; signin_state() tells when you are signed in
Step 3  send()              read the cookies, give them to Music Assistant, confirm it loads
"""

from __future__ import annotations

import queue
import shutil
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from . import browser, cdp
from .cookies import CookieError, build_cookie_header, has_session
from .credentials import SettingsStore
from .ma_client import MAClient, MAError, normalize_url
from .receiver import Receiver
from .watchdog import Watchdog


class NeedsLogin(MAError):
    """No saved token, or Music Assistant no longer accepts it: sign in to Music Assistant again."""


@dataclass
class Result:
    ok: bool
    message: str


class Workflow:
    def __init__(self, store: SettingsStore | None = None, port: int = browser.DEBUG_PORT,
                 client_factory=MAClient, verify_seconds: float = 30.0, receiver_port: int | None = None) -> None:
        self.store = store or SettingsStore()
        self.port = port
        self._client_factory = client_factory
        self.verify_seconds = verify_seconds
        self.auto_send = True
        self.last_auto: Result | None = None
        self._sent_header: str | None = None
        kwargs = {} if receiver_port is None else {"port": receiver_port}
        self.events: queue.Queue[tuple[int | None, str]] = queue.Queue()
        self.watchdog = Watchdog()
        self.receiver = Receiver(on_cookie=self._on_cookie, on_event=lambda text: self.note(text, 2),
                                 on_post=self.watchdog.got_post, **kwargs)

    def note(self, text: str, step: int | None = None) -> None:
        """Something worth showing in the window's activity log, tagged with the step it belongs to."""
        self.events.put((step, text))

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

    # ---- step 2: your signed-in Chrome, through the extension ---------------------------
    def start_receiver(self) -> None:
        self.receiver.start()

    def extension_folder(self) -> Path:
        """Copy the bundled extension somewhere permanent and return the folder to load in Chrome."""
        bundled = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "extension"
        target = Path(self.store._dir) / "extension"
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(bundled, target)
        return target

    def _on_cookie(self, header: str, changed: bool) -> None:
        """The extension reports a (changed) session; keep Music Assistant up to date when asked to."""
        if not (changed and self.auto_send and self.is_connected() and header != self._sent_header):
            return
        threading.Thread(target=self._auto_send, daemon=True).start()

    def _auto_send(self) -> None:
        self.note("Your YouTube session changed. Sending the new one to Music Assistant...", 3)
        self.last_auto = self.send()
        self.note(f"Automatic update: {self.last_auto.message}", 3)

    # ---- fallback: a separate sign-in window (no extension) ---------------------------
    def open_signin_window(self) -> Result:
        try:
            return Result(True, browser.launch(self.port))
        except RuntimeError as err:
            return Result(False, str(err))

    def signin_state(self) -> bool:
        """True once Chrome (through the extension) or the helper window holds a YouTube session."""
        if self.receiver.has_session():
            return True
        try:
            return has_session(cdp.get_all_cookies(self.port, timeout=5))
        except (cdp.BrowserNotFound, OSError, RuntimeError):
            return False

    # ---- step 3: send ------------------------------------------------------------------
    def send(self, account_label: str | None = None) -> Result:
        if self.receiver.has_session():
            header = self.receiver.header
        else:
            try:
                header = build_cookie_header(cdp.get_all_cookies(self.port))
            except cdp.BrowserNotFound:
                return Result(False, "Chrome has not sent your YouTube session yet. Add the extension (step 2) and open "
                                     "music.youtube.com in Chrome.")
            except CookieError as err:
                return Result(False, str(err))
        try:
            client = self._client()
        except MAError as err:
            return Result(False, str(err))
        try:
            client.push_ytmusic_cookie(header, account_label or None)
            self._sent_header = header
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

    def existing_account_name(self) -> str | None:
        """The account name Music Assistant already has for YouTube Music (to pre-fill the box), if any."""
        try:
            client = self._client()
        except MAError:
            return None
        try:
            return client.ytmusic_account_name()
        except MAError:
            return None
        finally:
            client.close()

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
