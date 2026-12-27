import pytest

from ytlogin.cookies import CookieError, build_cookie_header, has_session


def c(name, value, domain=".youtube.com"):
    return {"name": name, "value": value, "domain": domain}


def test_builds_header_from_youtube_cookies_only():
    header = build_cookie_header(
        [c("__Secure-3PAPISID", "abc"), c("SID", "1"), c("NID", "x", ".google.com")]
    )
    assert header == "__Secure-3PAPISID=abc; SID=1"


def test_wide_domain_wins_over_subdomain():
    header = build_cookie_header(
        [c("__Secure-3PAPISID", "narrow", "music.youtube.com"), c("__Secure-3PAPISID", "wide")]
    )
    assert header == "__Secure-3PAPISID=wide"


def test_missing_required_cookie_raises_with_helpful_message():
    with pytest.raises(CookieError, match="Sign in"):
        build_cookie_header([c("SID", "1"), c("VISITOR_INFO1_LIVE", "v")])


def test_has_session():
    assert has_session([c("__Secure-3PAPISID", "abc")])
    assert not has_session([c("SID", "1")])
    assert not has_session([])


def test_ignores_lookalike_domains():
    with pytest.raises(CookieError):
        build_cookie_header([c("__Secure-3PAPISID", "abc", ".notyoutube.com")])
