# Tapo Local for WM Keyboard

This Python plugin controls a Tapo L530 using KLAP v2, over Wi-Fi. It runs on **WM Keyboard built from upstream main** (commit 6e2a15b, "a server on the local network can keep a plugin signed in with cookies"), which keeps the lamp's session cookie while the plugin's panel is open. It does not use SmartThings, a web service, a running bridge or the Lamp Shortcut app.

**WM Keyboard 0.6.8 and the v0.6.9rc1 tag do not support these sessions.** Their requests prelude remembers cookies but never sends them, and the Android HTTP host drops Cookie headers. On the tested L530E, the second handshake returned HTTP 400 without the session cookie. Upstream main after 6e2a15b fixes this for any local server; this plugin needs no manifest change for it and no longer looks for a build-specific marker.

## Setup

1. Connect the phone to the lamp's Wi-Fi. Use WM Keyboard with [local session cookies](https://github.com/wasi-master/wmkeyboard/commit/6e2a15ba45335d8c0efe4b7a4b102de6596a0eb4). Version 0.3.1 was tested on a real L530E using the Tapo Lab development build based on upstream `551185c3`. That build is a separate test keyboard, not an official release.
2. Download [Tapo-Local.wmplugin](https://github.com/gogamid/wm-tapo/releases/download/tapo-local-0.3.1/Tapo-Local.wmplugin). In **Tools → Plugins**, enable plugins and allow risky permissions. Import the file and grant **Network** and **Local network**. Developer mode and ADB are optional.
3. In the plugin settings, enter the bulb's private IPv4 address under **Lamp IP** and your TP-Link ID email and password in the secret fields. Open **Tapo Local** from the keyboard. First pairing only reads the lamp.
4. After successful pairing, the plugin clears the email and password and keeps an authentication-equivalent digest and device ID in private storage. If pairing fails, clear the fields manually. Clear plugin data to forget the pairing.

## Controls

- **Light:** Turn on/off, check the reported state with Refresh, or set brightness using the slider or 5%, 25%, 50% and 100% buttons.
- **White:** Choose Warm, Neutral or Cool, or adjust between 2500 and 6500 K.
- **Color:** Tap a color or open Fine tune for hue and saturation. Sliders apply when released.
- **More:** Load the bulb's saved presets or effects, open settings, or enable **Toggle power on open**. Restoring a parked panel can also trigger this toggle. Leave it off for read-only opening.

Applying a brightness, white, color or preset change turns the lamp on and stops an active effect. The plugin checks the lamp's reported state after writes and never automatically repeats a failed write. If confirmation fails, use **Refresh** or **Reconnect**. If the lamp's IP changes, update **Lamp IP**; the plugin cannot discover it by UDP.

## Build and verification

Use the official `wmpy` CLI from the same upstream source. The generated tables are checked in. `make_tables.py` regenerates them without any external dependencies.

```sh
wmpy check tapo-local --strict
wmpy test tapo-local
python tests/panel.py
wmpy pack tapo-local -o Tapo-Local.wmplugin
```

Four interpreter tests cover signed KLAP requests, signature rejection, handshake initiation and response parsing. Eight additional tests drive the panel through WM events against a simulated lamp in a temporary copy. They cover control commands, navigation, effect transitions, missing confirmation and reconnecting. Neither suite needs a physical bulb or credentials.
