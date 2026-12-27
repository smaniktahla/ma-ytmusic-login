# Privacy policy

*YouTube Music login for Music Assistant* (the Chrome extension and the Windows helper app).
Last updated: 2026-12-27.

## What the extension reads

The extension reads the **cookies of youtube.com** in the Chrome profile where it is installed. These cookies are
your YouTube/Google sign-in session. It reads no other site's cookies, no page contents and no browsing history.

## Where that data goes

- The cookies are sent **only to the helper app running on the same computer**, at `http://127.0.0.1:47890`.
  The extension has no permission to contact any other address.
- The helper app forwards them **only to the Music Assistant server whose address you entered**, to sign the
  YouTube Music provider of *your own* Music Assistant in to your own account.
- The developer of this software receives nothing. There are no servers, no analytics and no telemetry.

## What is stored

- The extension stores nothing.
- The helper app stores the Music Assistant address, your Music Assistant username and an API token for your own
  Music Assistant (token in Windows Credential Manager). It does not store the YouTube cookies or your passwords.
- Music Assistant stores the cookies in its own configuration, as it does when you set the provider up by hand.

## What it is not used for

The data is not sold, not shared, not used for advertising, and not used for anything other than signing in your own
Music Assistant to YouTube Music.

## Removing it

Remove the extension in Chrome (chrome://extensions), and choose **Change** in the helper app or revoke its token in
Music Assistant (Settings, Profile). Remove the YouTube Music provider in Music Assistant to delete the cookies there.

## Contact

Open an issue at https://github.com/smaniktahla/ma-ytmusic-login/issues
