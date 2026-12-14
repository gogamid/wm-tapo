# Tapo Local for WM Keyboard

Control a Tapo L530 bulb directly from WM Keyboard over local Wi-Fi. **The plugin works on its own.** No helper app, background service, Termux or ADB required.

[Download Tapo Local 0.3.1](https://github.com/gogamid/wm-tapo/releases/download/tapo-local-0.3.1/Tapo-Local.wmplugin) · [Full guide and tests](tapo-local.md)

## Compatibility

Requires WM Keyboard with [local session cookies](https://github.com/wasi-master/wmkeyboard/commit/6e2a15ba45335d8c0efe4b7a4b102de6596a0eb4). Tested on an L530E with upstream development build `551185c3`. WM Keyboard 0.6.8 and the `v0.6.9rc1` tag lack this feature.

## Quick start

1. Connect your phone to the bulb’s Wi-Fi network.
2. In **Tools → Plugins**, enable plugins and allow risky permissions. Import `Tapo-Local.wmplugin`.
3. Grant **Network** and **Local network**. In the plugin settings, enter the bulb’s IP address and your TP-Link ID email and password.
4. Open **Tapo Local** from the keyboard. The first successful connection reads the lamp’s state and clears the email and password fields.

## Controls

| Tab | Controls |
| --- | --- |
| Light | Power, brightness slider and quick levels |
| White | Warm, neutral, cool or 2500–6500 K |
| Color | Six colors plus hue and saturation sliders |
| More | Bulb presets, effects, settings and optional toggle on open |

Sliders apply when you lift your finger. If the bulb’s address changes, update **Lamp IP** in the plugin settings.

For an independent Android power shortcut, see [Lamp Shortcut](lamp-shortcut.md).
