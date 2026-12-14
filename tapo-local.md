# Tapo Local for WM Keyboard

This Python plugin controls a Tapo L530 using KLAP v2, over Wi-Fi. It runs on **WM Keyboard built from upstream main** (commit 6e2a15b, "a server on the local network can keep a plugin signed in with cookies"), which keeps the lamp's session cookie while the plugin's panel is open. It does not use SmartThings, a web service, a running bridge or the Lamp Shortcut app.

**WM Keyboard 0.6.8 and the v0.6.9rc1 tag do not support these sessions.** Their requests prelude remembers cookies but never sends them, and the Android HTTP host drops Cookie headers. On the tested L530E, the second handshake returned HTTP 400 without the session cookie. Upstream main after 6e2a15b fixes this for any local server; this plugin needs no manifest change for it and no longer looks for a build-specific marker.

## What changes in the Lab build

`wm-session.patch` scoped a session to the KLAP protocol; upstream main now covers this generally: the keyboard's cookie jar is scoped to one plugin panel and to servers the user typed on the local network. It keeps only what the lamp's handshake sets and sends it back to the same host, port and paths. A redirect to another host empties it, and the panel closing deletes it. The plugin's own `Cookie` headers stay refused, and the script never sees `Set-Cookie`. Normal WM network grants, Data saver and rate limits still apply.

The plugin performs the challenge, signatures, AES-CBC and device ID checks. It reads state before each toggle and never resends a failed write. A fresh panel starts a new session. WM does not provide UDP discovery, so update the address in the plugin if the lamp moves.

## Setup

1. Use the **Tapo Lab** build for testing. It has a separate app ID and does not replace your existing keyboard. Treat this as a development build, not a production keyboard.
2. In that build, enable plugins and allow risky permission prompts. Import `Tapo-Local.wmplugin`. For **Tapo Local** allow Network and Local network.
3. Enter the bulb's private IPv4 address in **Lamp IP**. Enter the TP-Link ID email and password only in the Lab plugin's secret settings, then open the panel. The first successful pairing only reads the lamp. The plugin clears those two fields after saving a private authentication digest and device ID. If pairing fails, clear the fields manually. Clear plugin data to forget the pairing.
4. Tap **Toggle** or enable **Toggle on open after pairing** for a gesture. An error after a write means the state is unknown: use Refresh.

## Build and verification

Use the official `wmpy` CLI from the same upstream source. The generated tables are checked in. `make_tables.py` regenerates them without any external dependencies.

```sh
wmpy check tapo-local --strict
wmpy test tapo-local
wmpy pack tapo-local -o Tapo-Local.wmplugin
```

The tests include independent AES-CBC and KLAP vectors, a damaged signature and a host without session support. No pairing or personal data is included in the archive.
