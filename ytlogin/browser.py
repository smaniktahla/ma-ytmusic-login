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


def chrome_user_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    return Path(base) / "Google/Chrome/User Data" if base else Path.home() / ".config/google-chrome"


def chrome_profiles(user_data: Path | None = None) -> list[tuple[str, str]]:
    """[(profile_dir, label)] from Chrome's Local State, last used first. Label shows the signed-in account."""
    import json  # noqa: PLC0415

    try:
        state = json.loads(((user_data or chrome_user_data_dir()) / "Local State").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    info = state.get("profile", {}).get("info_cache", {})
    last = state.get("profile", {}).get("last_used")
    out = []
    for directory, meta in info.items():
        name = meta.get("name") or directory
        account = meta.get("user_name") or ""
        out.append((directory, f"{name} ({account})" if account else f"{name} (not signed in to Chrome)"))
    out.sort(key=lambda p: (p[0] != last, p[1].lower()))
    return out


def open_extensions_page(profile_dir: str | None = None) -> bool:
    """Open chrome://extensions in the given profile. Without a profile Chrome shows its profile picker."""
    exe = find_chrome()
    if exe is None:
        return False
    cmd = [exe]
    if profile_dir:
        cmd.append(f"--profile-directory={profile_dir}")
    cmd.append("chrome://extensions")
    subprocess.Popen(cmd)  # noqa: S603
    return True
