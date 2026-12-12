# Lamp Shortcut

Looking for the experimental **WM Keyboard Tapo Local plugin**? See [the session build and plugin guide](tapo-local.md). It requires a separate keyboard build.

Toggle one Tapo L530-series Wi-Fi lamp from Android or WM Keyboard. Runs on the phone and talks directly to the bulb using KLAP v2. No background service, widget, Termux or keyboard plugin.

[Download the Android APK](https://github.com/gogamid/wm-tapo/releases/latest/download/Lamp-Shortcut.apk)

1. Connect the phone to the lamp's Wi-Fi. Open **Lamp Shortcut** and enter the bulb's private IPv4 address and your TP-Link ID. If the lamp is already paired, skip this step.
2. Tap **Toggle Lamp** to switch it, or **Refresh** to check its state.
3. In WM Keyboard, add **Custom buttons → App shortcut → Lamp Shortcut**. Assign **Toggle Lamp** to your preferred button or gesture.

If the saved address stops working, the app automatically searches the local network for the paired bulb. Hold **Refresh** to search manually. Discovery uses a TP-Link UDP broadcast on port 20002; guest networks and client isolation may block it. The app verifies the authenticated device ID before saving a new address or switching the lamp. The WM shortcut stays valid.

The app saves the address, device ID, MAC address and an authentication-equivalent digest in private app storage, not your email or password. Clear app data to forget the pairing.

Each toggle reads the current power state, then sends one explicit power command and checks the signed acknowledgment. The app reuses its authenticated session while Android keeps the process alive. Only reads can retry after a stale session.

## Build

Requires JDK 17+, Android API 35 `android.jar`, R8, `aapt2`, `zip` and `apksigner`. Set `ANDROID_JAR`, `R8_JAR`, `KEYSTORE` and `PASS_FILE` to your local paths, then run `bash build.sh`. Output: `build/Lamp-Shortcut.apk`. Updates require the same signing key.

The older [WM plugin and Termux bridge](https://github.com/gogamid/wm-tapo/tree/v0.2.0) remain available for the full color and brightness panel. This Android shortcut is independent of them.
