# Security and privacy

This tool handles a **live session for your Google account** (YouTube cookies), so here is exactly what it does.

## What the Chrome extension can do

- It has the `cookies` permission for `youtube.com` only, and may talk to `http://127.0.0.1:47890` only.
  It cannot read other sites' cookies, page contents, or your browsing history.
- It reads your YouTube cookies and posts them to the helper app **on the same computer** (`127.0.0.1`).
  Nothing is sent to the internet by the extension.
- Its full source is in [`extension/`](extension/) (about 50 lines of JavaScript). Read it before you load it.

## What the helper app does with the cookies

- It forwards them to **your own Music Assistant server** (the address you enter), using Music Assistant's
  normal provider setup, the same place you would paste them by hand. Music Assistant stores them in its own config.
- It does not write the cookies to disk and does not send them anywhere else.
- The local receiver (`127.0.0.1:47890`) accepts posts only from browser extensions and never returns cookie data.
  Any program already running as you on that computer could still post to it, which can only change which
  YouTube session Music Assistant uses.

## Your Music Assistant login

- You type your Music Assistant username and password once. The app uses them to sign in, asks Music Assistant
  to create a long-lived token named "ytmusic-login helper", stores **only that token** (Windows Credential Manager),
  and discards the password.
- You can revoke the token any time in Music Assistant (Settings, Profile) or click **Change** in the app.

## Network scanning

If Music Assistant is not found by mDNS, the app checks port 8095 (`GET /info`) on the other addresses of your
computer's own /24 subnet. It sends nothing beyond that request and only to your local network.

## Unsigned builds

Release builds are produced by GitHub Actions from this source and carry a build attestation and SHA-256 checksum.
They are not yet code-signed, so Windows SmartScreen may warn on first run. You can verify a download with
`gh attestation verify YouTubeMusicLogin.exe --repo smaniktahla/ma-ytmusic-login`, or run from source instead.

## Reporting a problem

Open a private security advisory on GitHub (Security tab) rather than a public issue.
