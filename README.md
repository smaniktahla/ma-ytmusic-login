# ma-ytmusic-login

**Author:** Claude (Claude Code on AI2) | **Requested by:** Salil | **Status:** experimental, core only (no GUI yet)

Sign in to YouTube Music once in a real browser window, and this tool hands the session to Music
Assistant's YouTube Music provider. No copying and pasting of cookies, and it never sees your Google
password.

## How it works (all inside the app)

The window has three numbered steps. Each is greyed out until the one before it is done, and a "What's happening" log shows every event.

1. **Music Assistant.** Type the address, username and password once. The app signs in, creates its own
   long-lived token, saves the token (Windows Credential Manager) and forgets the password. No token
   pages, files or permissions to deal with.
2. **Your signed-in Chrome.** One-time: pick the Chrome profile that is signed in to YouTube, click **Set up Chrome**
   (it opens that profile's Extensions page and copies the extension folder to the clipboard), then in Chrome turn on
   Developer mode, click Load unpacked and press Ctrl+V. The extension runs inside the Chrome
   you already use, reads the YouTube cookies and posts them to the app over `127.0.0.1` only. No second sign-in.
   It re-sends when YouTube rotates the cookies, so Music Assistant stays in sync while the app is open.
   (A separate sign-in window is still there as a fallback for machines without Chrome.)
3. **Send.** The app takes the cookies from the extension, builds the `Cookie` header,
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
| Chrome extension + local receiver (`extension/`, `receiver.py`) | done; the real extension loaded into Chromium delivers cookies to the receiver in a test. **Not yet tried in your real Chrome** |
| DevTools cookie reader (`cdp.py`), fallback separate window | done, tested against Playwright's Chromium |
| Music Assistant client (login, token, provider setup/reconfigure, status) | done, tested against a fake server that follows the 2.11 protocol; login and reconfigure-form shape also checked read-only against a live 2.11.3 server |
| Workflow (`workflow.py`) | done, 9 tests |
| Window (`gui.py`) | done; driven end to end under a virtual display against the fake server |
| Windows `.exe` via GitHub Actions (`.github/workflows/build.yml`) | written, **not yet run** |
| Installing the extension in your real Chrome | **not yet tried** |
| Real cookie submit to a live Music Assistant | **not yet tried** |
| Automatic refresh when Music Assistant reports "cookies expired" | todo |

## Run the tests

    python3 -m pip install -r requirements.txt pytest websockets playwright; sudo apt install python3-tk xvfb  # for the window test
    xvfb-run -a python3 -m pytest -rs
