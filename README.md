# ma-ytmusic-login

**Author:** Claude (Claude Code), requested by smaniktahla | **Status:** early release, feedback welcome

Set up the [Music Assistant](https://music-assistant.io) **YouTube Music** provider without copying cookies by hand.

Music Assistant's YouTube Music provider needs a login cookie, and it expires. Getting a fresh one means digging
through browser developer tools and pasting a long string. This small Windows app does it for you, using the
Chrome profile you are **already signed in with**: no second sign-in, no copy and paste.

## What you need

- Windows, Google Chrome signed in to YouTube Music
- A Music Assistant server (2.11 or newer) with the YouTube Music provider available
- Your Music Assistant username and password (used once, never stored)

## Quick start

1. Download `YouTubeMusicLogin.exe` from [Releases](../../releases) and run it.
   (Windows may warn about an unsigned app. See [SECURITY.md](SECURITY.md) to verify the download.)
2. **Step 1:** the app looks for Music Assistant on your network. Pick it (or type its address) and sign in.
3. **Step 2:** choose your signed-in Chrome profile, click **Open Chrome**, then in Chrome go to `chrome://extensions`,
   turn on **Developer mode** (top right), click **Load unpacked**, press Ctrl+V and click **Select Folder**.
   This is done once.
4. **Step 3:** click **Send to Music Assistant**. With "keep updated automatically" on, the app sends a fresh
   cookie whenever YouTube changes it. Optionally tick "keep running in the system tray" so that continues after you
   close the window.

A "What's happening" log in the window shows every step.

## How it works

A small Chrome extension (in [`extension/`](extension/)) reads your YouTube cookies inside your own Chrome and hands
them to the app over `127.0.0.1`. The app signs in to Music Assistant, creates its own API token, and runs the
YouTube Music provider's setup or reconfigure flow with the cookie, then waits for Music Assistant to report the
provider healthy. Read [SECURITY.md](SECURITY.md) for exactly what each part can see and do.

## Run from source instead

    python -m venv .venv && .venv/bin/pip install -r requirements.txt     # Windows: .venv\Scripts\pip
    python -m ytlogin

Needs Python 3.12+ with Tk (included with the python.org installer).

## Limitations

- Windows and Chrome (Edge is not supported yet). The core logic is cross-platform.
- Automatic refresh needs the app running. There is an option to keep it in the system tray when the window is closed
  (off by default; right-click the icon to quit). The tray icon is new and not yet tried on a real Windows desktop.
- Loading the extension uses Chrome's Developer mode until it is published on the Chrome Web Store.
- Not affiliated with the Music Assistant project. It uses the server's public API and provider setup flow.

## Develop

    pip install -r requirements.txt pytest websockets playwright
    xvfb-run -a python -m pytest      # Linux; the window and extension tests need a display

The tests run the real window and the real extension (in Chromium) against a fake Music Assistant server that
follows the 2.11 protocol. The login and provider calls were also checked against a live 2.11.3 server.

## License

[MIT](LICENSE)
