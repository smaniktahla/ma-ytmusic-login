import json

from ytlogin import browser


def _state(tmp_path):
    (tmp_path / "Local State").write_text(json.dumps({"profile": {"last_used": "Profile 1", "info_cache": {
        "Default": {"name": "Work", "user_name": "me@work.example"},
        "Profile 1": {"name": "Salil", "user_name": "me@home.example"},
        "Profile 2": {"name": "Guesty"}}}}))
    return tmp_path


def test_profiles_listed_last_used_first_with_accounts(tmp_path):
    got = browser.chrome_profiles(_state(tmp_path))
    assert got[0] == ("Profile 1", "Salil (me@home.example)")
    assert ("Profile 2", "Guesty (not signed in to Chrome)") in got
    assert len(got) == 3


def test_no_local_state_gives_empty_list(tmp_path):
    assert browser.chrome_profiles(tmp_path) == []


def test_extensions_page_uses_the_chosen_profile(monkeypatch):
    seen = []
    monkeypatch.setattr(browser, "find_chrome", lambda: "chrome.exe")
    monkeypatch.setattr(browser.subprocess, "Popen", lambda cmd: seen.append(cmd))
    assert browser.open_extensions_page("Profile 1")
    assert seen[0] == ["chrome.exe", "--profile-directory=Profile 1", "chrome://extensions"]
