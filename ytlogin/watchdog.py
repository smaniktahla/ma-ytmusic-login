"""Tells the user when Chrome stops reporting a YouTube session, instead of failing silently.

The extension posts every 10 minutes and whenever a cookie changes, but only while Chrome is running, the PC is
awake, and Chrome is signed in to YouTube. If any of that stops, Music Assistant just keeps the last cookie until
YouTube rejects it, which can be many hours later. This turns that silence into a visible status.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

QUIET_AFTER_SECONDS = 20 * 60  # two missed 10-minute heartbeats


@dataclass(frozen=True)
class LinkStatus:
    level: str  # "waiting" | "ok" | "quiet" | "signed_out"
    message: str

    @property
    def needs_attention(self) -> bool:
        return self.level in ("quiet", "signed_out")


def _ago(seconds: float) -> str:
    minutes = int(seconds // 60)
    if minutes < 1:
        return "less than a minute ago"
    if minutes < 90:
        return f"{minutes} min ago"
    return f"{minutes // 60} h {minutes % 60:02d} min ago"


class Watchdog:
    def __init__(self, clock: Callable[[], float] = time.time, quiet_after: float = QUIET_AFTER_SECONDS) -> None:
        self._clock = clock
        self._quiet_after = quiet_after
        self._started = clock()
        self._last_post: float | None = None
        self._last_signed_in: float | None = None
        self._signed_in = False

    def got_post(self, signed_in: bool) -> None:
        """The extension reported in. signed_in is False when Chrome had no YouTube session."""
        now = self._clock()
        self._last_post = now
        self._signed_in = signed_in
        if signed_in:
            self._last_signed_in = now

    def status(self) -> LinkStatus:
        now = self._clock()
        if self._last_post is None:
            waited = now - self._started
            if waited >= self._quiet_after:
                return LinkStatus("quiet", f"Nothing has arrived from Chrome in {_ago(waited).replace(' ago', '')}. "
                                           "Is Chrome open with the extension turned on?")
            return LinkStatus("waiting", "Waiting for Chrome to report in...")
        silent_for = now - self._last_post
        if silent_for >= self._quiet_after:
            return LinkStatus(
                "quiet",
                f"No update from Chrome since {_ago(silent_for).replace(' ago', '')} ago. Chrome may be closed, "
                "this PC asleep, or the extension turned off. Music Assistant keeps the last cookie until YouTube rejects it.")
        if not self._signed_in:
            return LinkStatus("signed_out", "Chrome is signed out of YouTube. Sign in at music.youtube.com in that "
                                            "profile, or Music Assistant will lose YouTube Music.")
        return LinkStatus("ok", f"Chrome last reported {_ago(now - self._last_signed_in)}.")
