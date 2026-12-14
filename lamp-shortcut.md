# Lamp Shortcut for Android

Lamp Shortcut is a standalone Android app for toggling a Tapo L530-series bulb. It uses KLAP v2 over local Wi-Fi and works independently of the [Tapo Local plugin](README.md).

[Download Lamp Shortcut 1.4](https://github.com/gogamid/wm-tapo/releases/download/shortcut-1.4/Lamp-Shortcut.apk)

1. Connect the phone to the lamp's Wi-Fi. Open **Lamp Shortcut** and enter the bulb's private IPv4 address and your TP-Link ID. If the lamp is already paired, skip this step.
2. Tap **Toggle Lamp** to switch it, or **Refresh** to check its state.
3. Optionally, in WM Keyboard, add **Custom buttons → App shortcut → Lamp Shortcut**. Assign **Toggle Lamp** to your preferred button or gesture.

If the saved address stops working, the app automatically searches the local network for the paired bulb. Hold **Refresh** to search manually. Discovery uses a TP-Link UDP broadcast on port 20002; guest networks and client isolation may block it. The app verifies the authenticated device ID before saving a new address or switching the lamp. The WM shortcut stays valid.

The app saves the address, device ID, MAC address and an authentication-equivalent digest in private app storage, not your email or password. Clear app data to forget the pairing.

Each toggle reads the current power state, then sends one explicit power command and checks the signed acknowledgment. The app reuses its authenticated session while Android keeps the process alive. Only reads can retry after a stale session.

## Build Lamp Shortcut

Requires JDK 17+, Android API 35 `android.jar`, R8, `aapt2`, `zip` and `apksigner`. Set `ANDROID_JAR`, `R8_JAR`, `KEYSTORE` and `PASS_FILE` to your local paths, then run `bash build.sh`. Output: `build/Lamp-Shortcut.apk`. Updates require the same signing key.
