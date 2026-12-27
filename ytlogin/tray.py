"""System-tray icon so the app can keep refreshing the YouTube session after its window is closed."""

from __future__ import annotations

from typing import Callable


class Tray:
    """Tray icon with Open and Quit. start() returns False when no tray is available (the app then just quits)."""

    def __init__(self, on_open: Callable[[], None], on_quit: Callable[[], None]) -> None:
        self._on_open, self._on_quit = on_open, on_quit
        self._icon = None

    def start(self) -> bool:
        try:
            import pystray  # noqa: PLC0415
            from PIL import Image, ImageDraw  # noqa: PLC0415

            img = Image.new("RGB", (64, 64), "#c4302b")
            ImageDraw.Draw(img).polygon([(24, 16), (24, 48), (50, 32)], fill="white")  # a play triangle
            menu = pystray.Menu(
                pystray.MenuItem("Open", lambda *_: self._on_open(), default=True),
                pystray.MenuItem("Quit", lambda *_: self._on_quit()),
            )
            self._icon = pystray.Icon("ma-ytmusic-login", img, "YouTube Music login for Music Assistant", menu)
            self._icon.run_detached()
            return True
        except Exception:  # no pystray/Pillow, or no tray on this system
            self._icon = None
            return False

    def notify(self, text: str) -> None:
        try:
            if self._icon:
                self._icon.notify(text, "YouTube Music login")
        except Exception:
            pass

    def stop(self) -> None:
        try:
            if self._icon:
                self._icon.stop()
        except Exception:
            pass
        self._icon = None
