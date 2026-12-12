# Tapo Local for WM Keyboard

This experimental Python plugin controls a Tapo L530 using KLAP v2, over Wi-Fi. It needs **WM Keyboard Tapo Lab**, a side-by-side build from the pinned upstream commit in `.github/workflows/tapo-lab.yml`. It does not use SmartThings, a web service, a running bridge or the Lamp Shortcut app.

**Stock WM Keyboard 0.6.8 does not support these sessions.** Its [requests.Session](https://github.com/wasi-master/wmkeyboard/blob/8fec63065cfb119b59cfb3848b82443821103695/native/wm-python/src/host/prelude/requests/sessions.py#L129) remembers cookies but never sends them. The [Android HTTP host](https://github.com/wasi-master/wmkeyboard/blob/8fec63065cfb119b59cfb3848b82443821103695/feature/ime/src/main/java/com/wasimaster/wmkeyboard/ime/PluginKeyboardServices.kt#L427) also drops Cookie headers. On the tested L530E, the second handshake returned HTTP 400 without the session cookie.

## What changes in the Lab build

`wm-session.patch` gives any plugin speaking KLAP a transport session scoped to one plugin panel. The host retains only `TP_SESSIONID` issued in response to a local `/app/handshake1` POST. It sends it back only to the same IP, default HTTP port and KLAP endpoints. Redirects fail. User-supplied cookies stay disabled. Normal WM host settings, network grants, data saver and rate limits still apply.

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
