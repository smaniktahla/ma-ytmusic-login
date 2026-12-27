"""Find Edge/Chrome and start it as a plain window with its own profile and the debugging port open."""

from __future__ import annotations

import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

from . import cdp

DEBUG_PORT = 9222


def find_browser() -> str | None:
    """Microsoft Edge first (always on Windows 10/11), then Chrome, then anything on PATH."""
    candidates: list[str] = []
    for env in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        root = os.environ.get(env)
        if root:
            candidates += [
                str(Path(root) / "Microsoft/Edge/Application/msedge.exe"),
                str(Path(root) / "Google/Chrome/Application/chrome.exe"),
            ]
    for path in candidates:
        if os.path.exists(path):
            return path
    for name in ("microsoft-edge", "msedge", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def profile_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local/share")
    path = Path(base) / "ma-ytmusic-login" / "browser-profile"
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


def is_running(port: int = DEBUG_PORT) -> bool:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1)
        return True
    except OSError:
        return False


def launch(port: int = DEBUG_PORT) -> str:
    """Open the sign-in window. Returns a message for the user."""
    if is_running(port):
        return "The sign-in window is already open."
    exe = find_browser()
    if exe is None:
        raise RuntimeError("Could not find Microsoft Edge or Google Chrome on this computer.")
    subprocess.Popen([exe, *cdp.browser_command(profile_dir(), port)])  # noqa: S603
    return "Sign-in window opened. Sign in to YouTube Music there."


def find_chrome() -> str | None:
    """Google Chrome only (the extension is installed into the browser you already use)."""
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = os.environ.get(env)
        if root and os.path.exists(path := str(Path(root) / "Google/Chrome/Application/chrome.exe")):
            return path
    return shutil.which("google-chrome") or shutil.which("chrome")


def open_extensions_page() -> bool:
    exe = find_chrome()
    if exe is None:
        return False
    subprocess.Popen([exe, "chrome://extensions"])  # noqa: S603
    return True
