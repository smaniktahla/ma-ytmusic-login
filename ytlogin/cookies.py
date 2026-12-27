"""Turn raw browser cookies into the Cookie header the Music Assistant YouTube Music provider wants.

Pure functions, no I/O, so they are unit tested. The provider converts the header to a Netscape
cookie for the domain .youtube.com and refuses it without __Secure-3PAPISID.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

REQUIRED = "__Secure-3PAPISID"
# Cookies that mark a signed-in session. At least REQUIRED must be present.
SESSION_HINTS = ("SAPISID", "__Secure-1PAPISID", "__Secure-3PAPISID", "__Secure-3PSID")


class CookieError(ValueError):
    """The captured cookies cannot be used."""


def _is_youtube(domain: str) -> bool:
    d = domain.lstrip(".").lower()
    return d == "youtube.com" or d.endswith(".youtube.com")


def build_cookie_header(cookies: Iterable[dict[str, Any]]) -> str:
    """Build a ``name=value; name=value`` header from CDP-style cookie dicts.

    Only youtube.com cookies are kept (the provider uses the .youtube.com domain). When a name
    appears more than once the broadest domain (.youtube.com) wins over music.youtube.com.
    Raises CookieError when no signed-in session is present.
    """
    chosen: dict[str, tuple[int, str]] = {}
    for c in cookies:
        name, value, domain = c.get("name"), c.get("value"), c.get("domain", "")
        if not name or value is None or not _is_youtube(domain):
            continue
        rank = 0 if domain.startswith(".") else 1  # prefer the wide domain
        if name not in chosen or rank < chosen[name][0]:
            chosen[name] = (rank, str(value))
    if REQUIRED not in chosen:
        raise CookieError(
            f"No signed-in YouTube session found: the {REQUIRED} cookie is missing. "
            "Sign in at music.youtube.com in the helper window, then try again."
        )
    return "; ".join(f"{n}={v}" for n, (_, v) in chosen.items())


def has_session(cookies: Iterable[dict[str, Any]]) -> bool:
    """True when the cookies contain a usable signed-in session."""
    try:
        build_cookie_header(cookies)
    except CookieError:
        return False
    return True
