"""Where the Music Assistant token is kept: Windows Credential Manager (via keyring) when available,
otherwise a file only the current user can read. The password is never stored."""

from __future__ import annotations

import json
import os
from pathlib import Path

SERVICE = "ma-ytmusic-login"


def _config_dir() -> Path:
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    path = Path(base) / "ma-ytmusic-login"
    path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(0o700)
    except OSError:
        pass
    return path


class SettingsStore:
    """Server address, account name and token. Non-secret values live in a json file."""

    def __init__(self, directory: Path | None = None, use_keyring: bool = True) -> None:
        self._dir = directory or _config_dir()
        self._file = self._dir / "settings.json"
        self._keyring = None
        if use_keyring:
            try:
                import keyring  # noqa: PLC0415

                self._keyring = keyring
            except Exception:  # keyring missing or no backend
                self._keyring = None

    def _read(self) -> dict:
        try:
            return json.loads(self._file.read_text())
        except (OSError, ValueError):
            return {}

    def _write(self, data: dict) -> None:
        self._file.write_text(json.dumps(data))
        try:
            self._file.chmod(0o600)
        except OSError:
            pass

    def get(self, key: str, default: str = "") -> str:
        return str(self._read().get(key, default))

    def set(self, key: str, value: str) -> None:
        data = self._read()
        data[key] = value
        self._write(data)

    def get_token(self, server: str) -> str | None:
        if self._keyring:
            try:
                return self._keyring.get_password(SERVICE, server)
            except Exception:
                pass
        return self._read().get(f"token:{server}")

    def set_token(self, server: str, token: str) -> None:
        if self._keyring:
            try:
                self._keyring.set_password(SERVICE, server, token)
                return
            except Exception:
                pass
        self.set(f"token:{server}", token)

    def clear_token(self, server: str) -> None:
        if self._keyring:
            try:
                self._keyring.delete_password(SERVICE, server)
            except Exception:
                pass
        data = self._read()
        data.pop(f"token:{server}", None)
        self._write(data)
