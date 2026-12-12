from wm import plugin, ui, http, secrets
import hmac

state = plugin.state(lamp=None, error="", brightness=50, hue=30, saturation=100, kelvin=3000)


def send(command):
    state.error = ""
    try:
        url = plugin.settings.get("server")
        if not url:
            state.error = "Paste the pairing address from Termux in Settings."
            return
        parts = url.strip().removeprefix("http://").rstrip("/").split("/")
        host = parts[0].removesuffix(":17748")
        if len(host.split(".")) != 4 or not all(p.isdigit() for p in host.split(".")):
            state.error = "Use the pairing address printed by Termux."
            return
        url = "http://" + host + ":17748"
        ticket = parts[1] if len(parts) == 2 else ""
        key = secrets.get("token")
        nonce = http.get(url + "/challenge", timeout=3).raise_for_status().json()["nonce"]
        if ticket and ticket != secrets.get("last"):
            pairing = http.post(url + "/pair", data=ticket, timeout=3)
            if pairing.status_code == 403:
                state.error = "Pairing expired. Run tapo-pair in Termux for a new address."
                return
            key = pairing.raise_for_status().json()["key"]
            secrets.set("token", key)
            secrets.set("last", ticket)
        if not key:
            state.error = "Enter the complete pairing address from Termux."
            return
        mac = hmac.new(key.strip().encode(), (nonce + ":" + command).encode(), "sha256").hexdigest()
        reply = http.post(url + "/lamp", json={"nonce":nonce, "command":command, "mac":mac}, timeout=14)
        if reply.status_code == 403:
            state.error = "Run tapo-pair in Termux for a new address."
            return
        lamp = reply.raise_for_status().json()
        if "error" in lamp:
            state.error = lamp["error"]
            return
        state.lamp = lamp
        state.brightness = lamp["brightness"]
        state.hue = lamp["hue"]
        state.saturation = lamp["saturation"]
        if lamp["kelvin"]:
            state.kelvin = lamp["kelvin"]
        if plugin.settings.get("quick") and command == "toggle":
            ui.toast("Lamp on" if lamp["on"] else "Lamp off")
            plugin.close()
    except PermissionError as error:
        state.error = "Tools → Plugins → Allow risky permissions. Then grant Network and Local network to Tapo Lamp. " + str(error)
    except Exception as error:
        state.error = "Check Wi-Fi and the Termux bridge. " + type(error).__name__


@plugin.on_open
def opened():
    send("toggle" if plugin.settings.get("quick") else "status")


def control(label, command):
    ui.button(label, on_click=lambda: send(command))


def slider(label, field, low, high, step):
    def update(value):
        setattr(state, field, int(value))
    ui.slider(getattr(state, field), min=low, max=high, step=step, label=label, on_change=update)


def render():
    with ui.column():
        with ui.row():
            control("Refresh", "status")
            ui.button("Settings", on_click=plugin.open_settings)
            ui.button("Close", on_click=plugin.close)
        if state.error:
            ui.label(state.error, color="danger")
            return
        lamp = state.lamp
        if not lamp:
            ui.text("Connecting…")
            return
        with ui.row():
            ui.button("Turn off" if lamp["on"] else "Turn on", primary=True, on_click=lambda: send("toggle"))
            ui.text(str(lamp["brightness"]) + "% · " + (str(lamp["kelvin"]) + " K" if lamp["kelvin"] else "Color"))
        with ui.row():
            control("Night", "white:2700:5")
            control("Read", "white:4000:75")
            control("Daylight", "white:6500:100")
        slider("Brightness %", "brightness", 1, 100, 1)
        control("Apply brightness", "level:" + str(state.brightness))
        slider("White · Kelvin", "kelvin", 2500, 6500, 100)
        control("Apply white", "white:" + str(state.kelvin) + ":" + str(state.brightness))
        slider("Hue", "hue", 0, 360, 1)
        slider("Saturation %", "saturation", 0, 100, 1)
        control("Apply color", "color:" + str(state.hue) + ":" + str(state.saturation) + ":" + str(state.brightness))
        for kind in ["preset", "effect"]:
            for i, label in enumerate(lamp[kind]):
                control(label, kind + ":" + str(i))
