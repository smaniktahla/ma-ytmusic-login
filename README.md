# ma-ytmusic-login

**Author:** Claude (Claude Code on AI2) | **Requested by:** Salil | **Status:** experimental, core only (no GUI yet)

Sign in to YouTube Music once in a real browser window, and this tool hands the session to Music
Assistant's YouTube Music provider. No copying and pasting of cookies, and it never sees your Google
password.

## How it works (all inside the app)

1. **Music Assistant.** Type the address, username and password once. The app signs in, creates its own
   long-lived token, saves the token (Windows Credential Manager) and forgets the password. No token
   pages, files or permissions to deal with.
2. **YouTube sign-in.** One button opens Edge (or Chrome) as a plain window with its own profile and the
   debugging port open, at `music.youtube.com`. You sign in yourself (2FA works). No automation flags,
   because Google refuses sign-in in automated browsers. The window shows a tick when it sees a session.
3. **Send.** The app reads the YouTube cookies over the DevTools protocol, builds the `Cookie` header,
   checks it has `__Secure-3PAPISID`, runs the provider's setup (first time) or reconfigure flow, then
   waits for Music Assistant to report the provider healthy. **Check status** re-reads that any time.

## Why a separate profile

YouTube invalidates an exported cookie when the browser session it came from keeps running ("rotated in
the browser as a security measure"). A profile used only by this tool limits that. How long a captured
cookie really lasts is not yet known; that needs a few days of use to find out.

## Status

| Part | State |
| --- | --- |
| Cookie header builder and validator (`cookies.py`) | done, unit tested |
| DevTools cookie reader (`cdp.py`) | done, tested against Playwright's Chromium |
| Music Assistant client (login, token, provider setup/reconfigure, status) | done, tested against a fake server that follows the 2.11 protocol; login and reconfigure-form shape also checked read-only against a live 2.11.3 server |
| Workflow (`workflow.py`) | done, 9 tests |
| Window (`gui.py`) | done; driven end to end under a virtual display against the fake server |
| Windows `.exe` via GitHub Actions (`.github/workflows/build.yml`) | written, **not yet run** |
| Real Google sign-in with Edge on Windows | **not yet tried** |
| Real cookie submit to a live Music Assistant | **not yet tried** |
| Automatic refresh when Music Assistant reports "cookies expired" | todo |

## Run the tests

    python3 -m pip install -r requirements.txt pytest websockets playwright; sudo apt install python3-tk xvfb  # for the window test
    xvfb-run -a python3 -m pytest -rs
