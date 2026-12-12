# Tapo Lamp for WM Keyboard

## Just a toggle? No Termux required

[Download Lamp Shortcut for Android](https://github.com/gogamid/wm-tapo/releases/download/shortcut-1.1/Lamp-Shortcut.apk). This standalone helper uses Tapo's Single Shortcut widget. It declares no Android permissions and needs no WM plugin, bridge, background service or separate login.

1. Install the APK and keep the Tapo app signed in with your **Toggle Lamp** shortcut configured.
2. In WM Keyboard search for **Custom buttons**, add an **App shortcut**, and choose **Lamp Shortcut** from the apps that create shortcuts.
3. Allow the widget binding, tap the empty widget and pick **Toggle Lamp**. If the preview already shows the right lamp, just press **Use this shortcut**. Assign that button to your toolbar or gesture.

The helper hosts its own copy of the widget. Choosing a different widget invalidates old buttons. This build is experimental: widget configuration and button dispatch need testing on your phone. The `android/` directory contains the helper source.

## Full control panel (optional, requires Termux)

Control one Tapo L530-series Wi-Fi bulb from a WM Keyboard panel or use a flick to toggle it. **Experimental:** targets KLAP v2, tested with a simulated bulb. Physical control has not yet been verified. This is an independent project.

The panel reads the power state, brightness, white temperature and color. Choose Night, Read or Daylight, apply custom brightness, Kelvin or HSV values, or select presets and effects reported by the bulb. It does not run Tapo cloud shortcuts, scenes or schedules.

## Setup

1. In Termux on the same Android phone, install Python 3.11+ and the bridge:

   ```sh
   pkg install git python python-cryptography
   git clone https://github.com/gogamid/wm-tapo
   cd wm-tapo
   python -m venv --system-site-packages .venv
   AIOHTTP_NO_EXTENSIONS=1 YARL_NO_EXTENSIONS=1 MULTIDICT_NO_EXTENSIONS=1 FROZENLIST_NO_EXTENSIONS=1 PROPCACHE_NO_EXTENSIONS=1 .venv/bin/python -m pip install -r requirements.txt
   ```

2. Connect to the bulb's Wi-Fi network. Find the bulb's IPv4 address in your router or Tapo device information. Replace `BULB_IP`:

   ```sh
   .venv/bin/python bridge.py --setup BULB_IP
   ```

   Enter your TP-Link ID email and password **in Termux only**. Setup reads the lamp state before saving anything. If authentication fails, check whether your firmware requires Third-Party Compatibility in Tapo. Copy the one-use pairing address. Leave the bridge running or use the service below. Restart it with `.venv/bin/python bridge.py`. Use Ctrl+C to stop.

3. [Download Tapo Lamp](https://raw.githubusercontent.com/gogamid/wm-tapo/main/plugins/tapo-lamp.wmplugin) and open it with WM Keyboard (Python API 5). Alternatively, add this repository URL under Addons:

   ```
   https://raw.githubusercontent.com/gogamid/wm-tapo/main/wmkeyboard-repo.json
   ```

4. In **Tools → Plugins**, enable **Allow risky permissions**. Grant **Network** and **Local network** to Tapo Lamp only. Paste the **pairing address** into its one field. Open the panel to connect. The address expires after 30 minutes or one use. To get a new one, run `.venv/bin/python bridge.py --pair` in a second session. After pairing, you can leave the address as is.
5. To toggle on a flick, enable **Toggle on open and close** and assign **Tapo Lamp** as the plugin action for a key gesture. Every opening now toggles the lamp. Disable that setting in the plugin manager to get the panel back.

## Optional Termux service

With termux-services installed and running, from `~/wm-tapo` after setup, stop the foreground bridge with Ctrl+C and run:

```sh
install -m 700 tapo-pair "$PREFIX/bin/tapo-pair"
mkdir -p "$PREFIX/var/service/wm-tapo"
install -m 700 service-run "$PREFIX/var/service/wm-tapo/run"
sv up wm-tapo
```

Use `tapo-pair` for a new address and `sv down wm-tapo` to stop. If upgrading from 0.1, update both the bridge and plugin and pair again.

## How it works

WM filters outgoing Cookie headers. The Termux bridge uses python-kasa for the authenticated bulb session. The plugin signs each command with a single-use challenge. The HTTP listener binds to the phone's Wi-Fi IPv4 address and accepts only requests from that same address. No cloud service or ADB connection is needed during use.

WM requires both network permissions even for one local address. No public host is listed. Storage is automatic and limited to this plugin's own data. It saves the bridge key and last ticket privately, not the TP-Link password. No clipboard, typing or file permission is requested.

The bridge saves an authentication-equivalent KLAP digest, bulb address, device ID and random bridge key in `~/.config/wm-tapo/config.json`. Keep it private. Rerunning setup rotates the key. To remove pairing, stop the bridge and delete that config file and any `pair.json` next to it.

If the phone changes IP, restart the bridge and update the URL. If the bulb changes IP, rerun setup. DHCP reservations help. If Android stops Termux, restart the bridge. After a timeout, refresh before toggling again.

## Development

With the bridge environment active and WM Keyboard's `wmpy` installed:

```sh
python -m unittest -v
wmpy check tapo-lamp
wmpy test tapo-lamp
wmpy pack tapo-lamp -o plugins/tapo-lamp.wmplugin --entry-json
```

Keep the add-on index in sync with the emitted entry. The tests use mock data, no account or physical bulb.
