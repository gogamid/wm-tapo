# Tapo Local & Lamp Shortcut

## Tapo Local for WM Keyboard

[Download Tapo Local 0.3.1](https://github.com/gogamid/wm-tapo/releases/download/tapo-local-0.3.1/Tapo-Local.wmplugin) · [Compatibility, setup and tests](tapo-local.md)

Control power, brightness, white temperature, color, presets and effects directly from the keyboard over Wi-Fi. Tested on a Tapo L530E with a development build of WM Keyboard that supports local session cookies. No bridge or companion app required.

## Lamp Shortcut for Android

Toggle one Tapo L530-series Wi-Fi lamp from Android or WM Keyboard. Runs on the phone and talks directly to the bulb using KLAP v2. No background service, widget, Termux or keyboard plugin.

[Download the Android APK](https://github.com/gogamid/wm-tapo/releases/latest/download/Lamp-Shortcut.apk)

1. Connect the phone to the lamp's Wi-Fi. Open **Lamp Shortcut** and enter the bulb's private IPv4 address and your TP-Link ID. If the lamp is already paired, skip this step.
2. Tap **Toggle Lamp** to switch it, or **Refresh** to check its state.
3. In WM Keyboard, add **Custom buttons → App shortcut → Lamp Shortcut**. Assign **Toggle Lamp** to your preferred button or gesture.

If the saved address stops working, the app automatically searches the local network for the paired bulb. Hold **Refresh** to search manually. Discovery uses a TP-Link UDP broadcast on port 20002; guest networks and client isolation may block it. The app verifies the authenticated device ID before saving a new address or switching the lamp. The WM shortcut stays valid.

The app saves the address, device ID, MAC address and an authentication-equivalent digest in private app storage, not your email or password. Clear app data to forget the pairing.

Each toggle reads the current power state, then sends one explicit power command and checks the signed acknowledgment. The app reuses its authenticated session while Android keeps the process alive. Only reads can retry after a stale session.

### Build Lamp Shortcut

Requires JDK 17+, Android API 35 `android.jar`, R8, `aapt2`, `zip` and `apksigner`. Set `ANDROID_JAR`, `R8_JAR`, `KEYSTORE` and `PASS_FILE` to your local paths, then run `bash build.sh`. Output: `build/Lamp-Shortcut.apk`. Updates require the same signing key.
