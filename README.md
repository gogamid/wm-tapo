# Lamp Shortcut

Toggle one Tapo L530-series Wi-Fi lamp from Android or WM Keyboard. Runs on the phone and talks directly to the bulb using KLAP v2. No background service, widget, Termux or keyboard plugin.

[Download the Android APK](https://github.com/gogamid/wm-tapo/releases/latest/download/Lamp-Shortcut.apk)

1. Connect the phone to the lamp's Wi-Fi. Open **Lamp Shortcut** and enter the bulb's private IPv4 address and your TP-Link ID. If the lamp is already paired, skip this step.
2. Tap **Toggle Lamp** to switch it, or **Refresh** to check its state.
3. In WM Keyboard, add **Custom buttons → App shortcut → Lamp Shortcut**. Assign **Toggle Lamp** to your preferred button or gesture.

The app uses network access to contact the local address you enter. It verifies the bulb's identity before switching it. It saves the address, device ID and an authentication-equivalent digest in private app storage, not your email or password. Clear app data to forget the pairing. If your router changes the lamp's address, tap **Refresh**, then **Pair again** and recreate the shortcut.

Each toggle reads the current power state, then sends one explicit power command and checks the signed acknowledgment. The app reuses its authenticated session while Android keeps the process alive. Only reads can retry after a stale session.

## Build

Requires JDK 17+, Android API 35 `android.jar`, R8, `aapt2`, `zip` and `apksigner`. Set `ANDROID_JAR`, `R8_JAR`, `KEYSTORE` and `PASS_FILE` to your local paths, then run `bash build.sh`. Output: `build/Lamp-Shortcut.apk`. Updates require the same signing key.

The older [WM plugin and Termux bridge](https://github.com/gogamid/wm-tapo/tree/v0.2.0) remain available for the full color and brightness panel. This Android shortcut is independent of them.
