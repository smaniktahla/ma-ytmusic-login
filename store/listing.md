# Chrome Web Store listing: copy and paste

Everything the developer dashboard asks for, in the order of its tabs. Upload `ma-ytmusic-login-extension-<version>.zip`
(built by CI, or `python scripts/package_extension.py`).

## Store listing tab

**Name:** YouTube Music login for Music Assistant

**Summary (max 132 chars):**
Shares this Chrome profile's YouTube sign-in with the helper app on your computer so Music Assistant can use YouTube Music.

**Category:** Productivity     **Language:** English

**Description:**

Music Assistant is a free, self-hosted music server. Its YouTube Music provider needs a login cookie from your
browser, and it expires. Copying it out of Chrome's developer tools every time is tedious and error-prone.

This extension, together with the free helper app (https://github.com/smaniktahla/ma-ytmusic-login), does it for you.
It shares the YouTube session of the Chrome profile you are already signed in with, so there is no second sign-in
and no copying and pasting. When YouTube refreshes the session, the new one is passed on automatically.

How it works
- You install the helper app on the same computer and connect it to your own Music Assistant server.
- This extension reads the YouTube cookies of this Chrome profile and sends them ONLY to the helper app on the same
  computer (127.0.0.1). It never contacts any other address.
- The helper app gives them to your own Music Assistant server, exactly as if you had pasted them in by hand.

Privacy
- Nothing is sent to the developer or to any third party. There is no analytics or tracking.
- The extension reads only youtube.com cookies. It does not read page contents or browsing history.
- Open source, about 50 lines of JavaScript: https://github.com/smaniktahla/ma-ytmusic-login/tree/main/extension

This extension does nothing on its own. It needs the helper app (Windows) and a Music Assistant server.

**Screenshots (1280x800):** `store/screenshot-1.png`, `store/screenshot-2.png`
**Small promo tile (440x280):** optional, skip.

## Privacy tab

**Single purpose:**
Send the YouTube sign-in cookies of this Chrome profile to a helper app on the same computer, so the user's own
Music Assistant server can log in to YouTube Music.

**Permission justifications**
- `cookies`: needed to read the user's YouTube sign-in cookies, which is the extension's one function.
- Host permission `https://*.youtube.com/*`: limits the cookie access to YouTube only. No other site is accessible.
- Host permission `http://127.0.0.1:47890/*`: the helper app on the user's own computer listens on this address. It is
  the only place the extension sends data.
- `alarms`: a 10-minute heartbeat that re-sends the current session, so the helper app stays in sync if a change
  was missed while it was not running.

**Remote code:** No, I am not using remote code.

**Data usage** (tick):
- Authentication information (the YouTube session cookies).

Then certify all three statements:
- I do not sell or transfer user data to third parties, outside of the approved use cases.
- I do not use or transfer user data for purposes that are unrelated to my item's single purpose.
- I do not use or transfer user data to determine creditworthiness or for lending purposes.

**Privacy policy URL:**
https://github.com/smaniktahla/ma-ytmusic-login/blob/main/PRIVACY.md

## Distribution tab

**Visibility:** Unlisted (installable by anyone with the link; not shown in store search).
**Regions:** all.

## Notes for the reviewer (Test instructions)

The extension has no interface of its own beyond a "Send now" popup button. It reads youtube.com cookies and posts
them to http://127.0.0.1:47890/cookies. With no helper app running, the popup shows "helper app is not running" and
nothing leaves the computer. The helper app and full source are at https://github.com/smaniktahla/ma-ytmusic-login.
To see it work: install the helper app (GitHub Releases), sign in to youtube.com in Chrome, click "Send now".

## After it is approved

Copy the store URL (https://chromewebstore.google.com/detail/<id>) and give it to the maintainer to put into the app's
step 2 as an "Add to Chrome" link.
