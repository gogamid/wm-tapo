import base64
import hashlib
import secrets
from wm import plugin, ui, http, secrets as vault
from klap import Session, sha

state = plugin.state(error="", on=None, brightness=50, hue=30, saturation=100,
                     kelvin=3000, preset=None, effect=None, presets=[], effects=[],
                     effect_names={}, ready=False, page="Menu")
active = None


def connect(ip, auth):
    def post(path, body):
        response = http.post("http://" + ip + "/app/" + path, data=body, binary=True,
                             timeout=4, headers={"Content-Type":"application/octet-stream"})
        if response.status_code != 200:
            if response.status_code == 400:
                raise ValueError("Lamp rejected the handshake. On a WM Keyboard older than 0.6.9 this is the dropped session cookie; update the keyboard.")
            raise ValueError("Lamp HTTP " + str(response.status_code) + ". Refresh to reconnect.")
        return response.content
    return Session(post, secrets.token_bytes(16), auth)


def read_from(info):
    """Put one get_device_info result on the panel. Pure, so tests drive it."""
    if not isinstance(info.get("device_on"), bool):
        raise ValueError("Unknown lamp state.")
    state.on = info["device_on"]
    if isinstance(info.get("brightness"), int) and 1 <= info["brightness"] <= 100:
        state.brightness = info["brightness"]
    hue = info.get("hue")
    sat = info.get("saturation")
    if isinstance(hue, int) and 0 <= hue <= 360:
        state.hue = hue
    if isinstance(sat, int) and 0 <= sat <= 100:
        state.saturation = sat
    temp = info.get("color_temp")
    if isinstance(temp, int) and 2500 <= temp <= 6500:
        state.kelvin = temp
    preset = info.get("preset")
    state.preset = ("Preset " + str(preset)) if isinstance(preset, int) and preset > 0 else None
    if info.get("dynamic_light_effect_enable"):
        names = state.effect_names
        state.effect = names.get(info.get("dynamic_light_effect_id"))
    else:
        state.effect = None
    state.ready = True


def preset_entries(rules):
    """Preset buttons from get_preset_rules. Pure, so tests drive it."""
    entries = []
    states = rules.get("preset_state")
    if isinstance(states, list):
        for i, one in enumerate(states):
            cmd = {}
            if isinstance(one.get("brightness"), int) and one["brightness"] > 0:
                cmd["brightness"] = one["brightness"]
            if isinstance(one.get("color_temp"), int) and one["color_temp"] >= 2500:
                cmd["color_temp"] = one["color_temp"]
            else:
                if isinstance(one.get("hue"), int):
                    cmd["hue"] = one["hue"]
                if isinstance(one.get("saturation"), int):
                    cmd["saturation"] = one["saturation"]
            if cmd:
                entries.append({"name": "Preset " + str(i + 1), "cmd": cmd})
    return entries


def effect_entries(rules):
    """Effect names from get_dynamic_light_effect_rules. Pure, so tests drive it."""
    entries = []
    for rule in rules.get("rule_list") or []:
        name = rule.get("scene_name") or {"L1": "Party", "L2": "Relax"}.get(rule.get("id"))
        if not isinstance(name, str) or not name:
            continue
        try:
            decoded = base64.b64decode(name).decode()
        except Exception:
            decoded = name
        if decoded and rule.get("id"):
            entries.append({"name": decoded, "id": rule["id"]})
    return entries


def connect_saved(ip):
    global active
    email = (plugin.settings.get("email") or "").strip()
    password = plugin.settings.get("password")
    saved = vault.get("paired_hash")
    pin = vault.get("paired_device")
    if email and password:
        auth = sha(hashlib.sha1(email.encode()).digest() + hashlib.sha1(password.encode()).digest())
    else:
        if not saved or not pin or email or password:
            state.error = "Enter both TP-Link fields once in this plugin's settings."
            return False
        auth = bytes.fromhex(saved)
    if not active or active[0] != ip or active[1] != auth:
        active = [ip, auth, connect(ip, auth)]
    return True


def client():
    return active[2]


def refresh(why):
    info = client().request("get_device_info")
    device = info.get("device_id")
    if not device or not info.get("model", "").startswith("L530"):
        raise ValueError("Unexpected device at that IP. Nothing changed.")
    pin = vault.get("paired_device")
    if pin and device != pin:
        raise ValueError("A different bulb is at that IP. Nothing changed.")
    if not vault.get("paired_device"):
        vault.set("paired_device", device)
    read_from(info)
    if why == "pair":
        vault.set("paired_hash", active[1].hex())
        plugin.settings.reset("password")
        plugin.settings.reset("email")
        ui.toast("Paired. Credentials cleared.")


def load_options(kind):
    try:
        if kind == "Presets":
            state.presets = preset_entries(client().request("get_preset_rules", {"start_index": 0}) or {})
            available = state.presets
        else:
            entries = effect_entries(client().request("get_dynamic_light_effect_rules", {"start_index": 0}) or {})
            state.effects = [e["name"] for e in entries]
            state.effect_names = {e["id"]: e["name"] for e in entries}
            available = state.effects
        if not available:
            ui.toast("No " + kind.lower() + " found.")
    except Exception:
        ui.toast(kind + " unavailable. Try Refresh.")


def toggle_current():
    target = not state.on
    client().request("set_device_info", {"device_on": target})
    state.on = target


def run(kind):
    global active
    state.ready = False
    state.error = ""
    try:
        ip = (plugin.settings.get("lamp") or "").strip().removeprefix("http://").rstrip("/")
        parts = ip.split(".")
        if len(parts) != 4 or not all(p.isdigit() and len(p) <= 3 and int(p) <= 255 for p in parts):
            state.error = "Set the lamp IP in this plugin's settings."
            return
        if not (parts[0] == "10" or parts[:2] == ["192", "168"] or
                (parts[0] == "172" and 16 <= int(parts[1]) <= 31)):
            state.error = "Use a private Wi-Fi address."
            return
        if not connect_saved(ip):
            return
        pairing = bool(plugin.settings.get("email"))
        refresh("pair" if pairing else "read")
        if kind == "toggle" and not pairing:
            toggle_current()
    except PermissionError:
        active = None
        state.error = "Allow Network and Local network for Tapo Local."
    except ValueError as error:
        active = None
        state.error = str(error)
    except Exception as error:
        active = None
        state.error = "Refresh to reconnect. " + type(error).__name__


def apply(params):
    try:
        client().request("set_device_info", params)
        refresh("read")
    except Exception as error:
        state.error = str(error) if isinstance(error, ValueError) else "Change failed. Refresh first. " + type(error).__name__


def pick_preset(name):
    for entry in state.presets:
        if entry["name"] == name:
            state.preset = name
            cmd = entry["cmd"].copy()
            if "hue" in cmd:
                cmd["color_temp"] = 0
            apply(cmd)
            return


def pick_effect(name):
    if name == "Off":
        name = None
    params = {"enable": name is not None}
    if name:
        for rule_id, rule_name in state.effect_names.items():
            if rule_name == name:
                params["id"] = rule_id
    state.effect = name
    client_apply(params)


def client_apply(params):
    try:
        client().request("set_dynamic_light_effect_rule_enable", params)
        refresh("read")
    except Exception as error:
        state.error = str(error) if isinstance(error, ValueError) else "Effect failed. Refresh first."


def show(page):
    state.page = page
    if page in ("Presets", "Effects"):
        load_options(page)


def quick_enabled():
    return plugin.settings.get("toggle_on_open") is True


def render():
    with ui.column():
        if state.error or not state.ready:
            ui.text(state.error or "Connecting…")
            with ui.row():
                ui.button("Refresh", on_click=lambda: run("read"))
                ui.button("Settings", on_click=plugin.open_settings)
            return
        if state.page == "Menu":
            with ui.row():
                ui.button("Turn off" if state.on else "Turn on", primary=True, on_click=lambda: run("toggle"))
                ui.button("Brightness", on_click=lambda: show("Brightness"))
                ui.button("White", on_click=lambda: show("White"))
            with ui.row():
                ui.button("Color", on_click=lambda: show("Color"))
                ui.button("Presets", on_click=lambda: show("Presets"))
                ui.button("Effects", on_click=lambda: show("Effects"))
            with ui.row():
                ui.button("Refresh", on_click=lambda: run("read"))
                ui.button("Options", on_click=lambda: show("Options"))
                ui.button("Close", on_click=plugin.close)
            return
        with ui.row():
            ui.button("Back", on_click=lambda: show("Menu"))
            ui.text(state.page + " · " + ("On" if state.on else "Off") + " · " + str(state.brightness) + "%")
        if state.page == "Brightness":
            ui.slider(state.brightness, min=1, max=100, step=1, on_change=lambda v: setattr(state, "brightness", int(v)))
            ui.button("Set brightness", on_click=lambda: apply({"device_on": True, "brightness": state.brightness}))
        elif state.page == "White":
            ui.slider(state.kelvin, label=str(state.kelvin) + " K", min=2500, max=6500, step=100, id="white", on_change=lambda v: setattr(state, "kelvin", int(v)))
            ui.button("Set white", on_click=lambda: apply({"device_on": True, "color_temp": state.kelvin, "brightness": state.brightness}))
        elif state.page == "Color":
            ui.slider(state.hue, label="Hue", min=0, max=360, step=1, id="hue", on_change=lambda v: setattr(state, "hue", int(v)))
            ui.slider(state.saturation, label="Saturation", min=0, max=100, step=1, id="sat", on_change=lambda v: setattr(state, "saturation", int(v)))
            ui.button("Set color", on_click=lambda: apply({"device_on": True, "hue": state.hue, "saturation": state.saturation,
                                                           "brightness": state.brightness, "color_temp": 0}))
        elif state.page == "Presets" and state.presets:
            ui.chips([e["name"] for e in state.presets], value=state.preset, on_change=pick_preset)
        elif state.page == "Effects" and state.effects:
            ui.chips(["Off"] + state.effects, value=state.effect, on_change=pick_effect)
        elif state.page == "Options":
            ui.toggle("Toggle power on open", value=quick_enabled(), on_change=lambda v: plugin.settings.set("toggle_on_open", v))
            ui.button("Connection settings", on_click=plugin.open_settings)
        else:
            ui.text("No " + state.page.lower() + " loaded from this bulb.")


@plugin.on_open
def opened():
    state.page = "Menu"
    run("toggle" if quick_enabled() else "read")
