# ma-ytmusic-login

**Author:** Claude (Claude Code on AI2) | **Requested by:** Salil | **Status:** experimental, core only (no GUI yet)

Sign in to YouTube Music once in a real browser window, and this tool hands the session to Music
Assistant's YouTube Music provider. No copying and pasting of cookies, and it never sees your Google
password.

## How it works

1. Start Edge (or Chrome) as a plain window with its **own profile folder** and the remote debugging
   port open, at `music.youtube.com`. No automation flags: Google refuses sign-in in automated browsers.
2. You sign in yourself (2FA included).
3. The tool attaches over the DevTools protocol, reads the YouTube cookies, builds the `Cookie`
   header and checks it contains `__Secure-3PAPISID` (what the provider requires).
4. It runs the provider's *reconfigure* flow over Music Assistant's websocket API
   (`config/providers/reconfigure`, then `config/flows/submit`) with the new cookie.

Music Assistant needs an API token for step 4: create a long-lived token in its UI and give it to the tool.

## Why a separate profile

YouTube invalidates an exported cookie when the browser session it came from keeps running ("rotated in
the browser as a security measure"). A profile used only by this tool limits that. How long a captured
cookie really lasts is not yet known; that needs a few days of use to find out.

## Status

| Part | State |
| --- | --- |
| `ytlogin/cookies.py` (build and validate the Cookie header) | done, unit tested |
| `ytlogin/ma_client.py` (auth, reconfigure flow, submit) | done, tested against a fake server that follows the 2.11 protocol; **not yet run against a real Music Assistant** (needs a token) |
| `ytlogin/cdp.py` (read cookies from the browser) | written; the integration test **skips** in the sandbox it was written in (headless Chromium 151 never answered cookie commands there), so it is **unverified until run on Windows with Edge** |
| tkinter GUI (launch browser, status, push button, token in Credential Manager) | todo |
| Windows `.exe` build via GitHub Actions | todo |
| Refresh when Music Assistant reports "cookies expired" | todo |

## Run the tests

    python3 -m pip install -r requirements.txt pytest websockets
    python3 -m pytest -rs
