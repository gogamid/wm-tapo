import base64
import hashlib
import secrets
from wm import plugin, ui, http, log, secrets as vault
from klap import Session, sha

state = plugin.state(error="", on=None, brightness=50, hue=30, saturation=100,
                     kelvin=3000, preset=None, effect=None, presets=[], effects=[],
                     effect_names={}, ready=False, page="Light", white=True,
                     effect_id=None, notice="")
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
    state.white = temp != 0
    if isinstance(temp, int) and 2500 <= temp <= 6500:
        state.kelvin = temp
    preset = info.get("preset")
    state.preset = ("Preset " + str(preset)) if isinstance(preset, int) and preset > 0 else None
    if info.get("dynamic_light_effect_enable"):
        names = state.effect_names
        state.effect_id = info.get("dynamic_light_effect_id")
        state.effect = names.get(state.effect_id, "Effect")
    else:
        state.effect_id = None
        state.effect = None
    state.ready = True


def preset_entries(rules):
    """Preset buttons from get_preset_rules. Pure, so tests drive it."""
    entries = []
    states = rules.get("states") or rules.get("preset_state")
    if isinstance(states, list):
        for i, one in enumerate(states):
            cmd = {}
            if isinstance(one.get("brightness"), int) and one["brightness"] > 0:
                cmd["brightness"] = one["brightness"]
            if isinstance(one.get("color_temp"), int) and 2500 <= one["color_temp"] <= 6500:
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
    read_from(info)
    if why == "pair":
        vault.set("paired_device", device)
        vault.set("paired_hash", active[1].hex())
        plugin.settings.reset("password")
        plugin.settings.reset("email")
        ui.toast("Paired. Credentials cleared.")
    return info


def load_options(kind):
    global active
    log("Load", kind)
    state.notice = ""
    state.presets = []
    state.effects = []
    try:
        if kind == "Presets":
            state.presets = preset_entries(client().request("get_preset_rules", {"start_index": 0}) or {})
            available = state.presets
        else:
            entries = effect_entries(client().request("get_dynamic_light_effect_rules", {"start_index": 0}) or {})
            state.effects = [(e["id"], e["name"]) for e in entries]
            state.effect_names = {e["id"]: e["name"] for e in entries}
            if state.effect_id:
                state.effect = state.effect_names.get(state.effect_id, "Effect")
            available = state.effects
        if not available:
            state.notice = "No " + kind.lower() + " saved on this lamp."
    except ValueError as error:
        if str(error) == "Lamp declined the request.":
            state.notice = "This lamp declined the " + kind.lower() + " request."
        else:
            active = None
            state.error = str(error)
    except Exception:
        active = None
        state.error = "Could not load " + kind.lower() + ". Reconnect to try again."


def run(kind):
    global active
    log("Open or refresh:", kind)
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
            apply({"device_on": not state.on})
    except PermissionError:
        active = None
        state.error = "Allow Network and Local network for Tapo Local."
    except ValueError as error:
        active = None
        state.error = str(error)
    except Exception as error:
        active = None
        state.error = "Refresh to reconnect. " + type(error).__name__


def matches(info, params, method):
    if method == "set_dynamic_light_effect_rule_enable":
        if bool(info.get("dynamic_light_effect_enable")) != params["enable"]:
            return False
        return not params["enable"] or info.get("dynamic_light_effect_id") == params["id"]
    for key in params:
        if key == "hue" and params.get("saturation") == 0:
            continue
        if info.get(key) != params[key]:
            return False
    return True


def apply(params, method="set_device_info"):
    global active
    if method == "set_device_info" and "device_on" not in params:
        params["device_on"] = True
    log("Tap:", method, sorted(params.keys()))
    sent = False
    try:
        if method == "set_device_info" and state.effect and len(params) > 1:
            client().request("set_dynamic_light_effect_rule_enable", {"enable": False})
        if method == "set_dynamic_light_effect_rule_enable" and params["enable"] and not state.on:
            client().request("set_device_info", {"device_on": True})
        client().request(method, params)
        sent = True
        info = refresh("read")
        if not matches(info, params, method):
            log("Readback mismatch:", method)
            ui.toast("Lamp hasn't confirmed this change. Tap Refresh to check.")
        else:
            log("Confirmed:", method)
    except Exception as error:
        active = None
        log("Readback failed" if sent else "Command failed", type(error).__name__)
        if not sent and isinstance(error, ValueError):
            state.error = str(error)
        else:
            state.error = "Could not confirm the change. Reconnect to check."


def pick_preset(name):
    for entry in state.presets:
        if entry["name"] == name:
            state.preset = name
            cmd = entry["cmd"].copy()
            if "hue" in cmd:
                cmd["color_temp"] = 0
            apply(cmd)
            return


def pick_effect(rule_id):
    if rule_id == "stop":
        params = {"enable": False}
    elif rule_id in state.effect_names:
        params = {"enable": True, "id": rule_id}
    else:
        return
    apply(params, "set_dynamic_light_effect_rule_enable")


def show(page):
    state.page = page
    state.notice = ""


def quick_enabled():
    return plugin.settings.get("toggle_on_open") is True


def brightness(value):
    apply({"brightness": int(value)})


def white(value):
    apply({"color_temp": int(value)})


def color(hue, saturation):
    apply({"color_temp": 0, "hue": int(hue), "saturation": int(saturation)})


def status():
    if not state.on:
        return "Off"
    mode = state.effect
    if not mode:
        mode = str(state.kelvin) + " K" if state.white else str(state.hue) + "°"
    return str(state.brightness) + "% · " + mode


def reconnect():
    plugin.back()
    show("Light")
    run("read")


def light_panel():
    ui.slider(state.brightness, min=1, max=100, label="Brightness (%)", id="level", on_change=brightness)
    with ui.row(gap=4):
        ui.button("5%", on_click=lambda: brightness(5))
        ui.button("25%", on_click=lambda: brightness(25))
        ui.button("50%", on_click=lambda: brightness(50))
        ui.button("100%", on_click=lambda: brightness(100))


def white_panel():
    ui.slider(state.kelvin, label="Temperature (K)", min=2500, max=6500, step=100, id="white", on_change=white)
    with ui.row(gap=4):
        ui.button("Warm", on_click=lambda: white(2700))
        ui.button("Neutral", on_click=lambda: white(4000))
        ui.button("Cool", on_click=lambda: white(6500))


def fine_panel():
    if state.error:
        render()
        return
    with ui.column(gap=4):
        ui.slider(state.hue, label="Hue (°)", min=0, max=359, id="hue",
                  on_change=lambda v: color(v, 100 if state.white or not state.saturation else state.saturation))
        ui.slider(100 if state.white else state.saturation, label="Saturation (%)", min=0, max=100, id="sat",
                  on_change=lambda v: color(state.hue, v))
        ui.button("‹ Palette", on_click=plugin.back)


def color_panel():
    with ui.row(gap=4):
        ui.button("🔴 Red", on_click=lambda: color(0, 100))
        ui.button("🟠 Amber", on_click=lambda: color(35, 100))
        ui.button("🟢 Green", on_click=lambda: color(120, 100))
    with ui.row(gap=4):
        ui.button("🔵 Blue", on_click=lambda: color(240, 100))
        ui.button("🟣 Violet", on_click=lambda: color(275, 100))
        ui.button("🩷 Pink", on_click=lambda: color(330, 75))
    ui.button("Fine tune hue & saturation", on_click=lambda: plugin.push(fine_panel, "Fine tune"))


def more_panel():
    with ui.row(gap=4):
        ui.button("Presets", on_click=lambda: options("Presets"))
        ui.button("Effects", on_click=lambda: options("Effects"))
        ui.button("Settings", on_click=plugin.open_settings)
    ui.toggle("Toggle power on open", value=quick_enabled(),
              on_change=lambda v: plugin.settings.set("toggle_on_open", v))
    if quick_enabled():
        ui.caption("Restoring this panel can also toggle the lamp.")
    ui.button("Close panel", on_click=plugin.close)


def options(kind):
    load_options(kind)
    plugin.push(lambda: options_panel(kind), kind)


def options_panel(kind):
    if state.error:
        render()
        return
    with ui.row():
        ui.button("‹ More", on_click=plugin.back)
        ui.button("Reload", on_click=lambda: load_options(kind))
    ui.text(status(), color="accent")
    if state.notice:
        ui.caption(state.notice)
    if kind == "Presets" and state.presets:
        for i in range(0, len(state.presets), 3):
            with ui.row(gap=4):
                for entry in state.presets[i:i+3]:
                    preset_button(entry)
    elif kind == "Effects" and (state.effects or state.effect):
        ui.chips([("stop", "Stop")] + state.effects, value=state.effect_id if state.effect else "stop", on_change=pick_effect)


def preset_button(entry):
    cmd = entry["cmd"]
    name = entry["name"]
    label = str(cmd.get("brightness", state.brightness)) + "%"
    if "color_temp" in cmd:
        label += " · " + str(cmd["color_temp"]) + " K"
    elif "hue" in cmd:
        label += " · " + str(cmd["hue"]) + "°"
    values = {"brightness": state.brightness, "hue": state.hue,
              "saturation": state.saturation, "color_temp": state.kelvin if state.white else 0}
    selected = state.on and not state.effect and not ("hue" in cmd and state.white)
    selected = selected and all(values[k] == cmd[k] for k in cmd)
    ui.button(label, id=name, primary=selected, on_click=lambda: pick_preset(name))


def render():
    with ui.column(gap=5):
        if state.error or not state.ready:
            ui.title("Tapo Local")
            ui.text(state.error or "Connecting…")
            with ui.row():
                ui.button("Reconnect", primary=True, on_click=reconnect)
                ui.button("Settings", on_click=plugin.open_settings)
            return
        with ui.row(weights=[3, 4, 3], gap=4):
            ui.button("Turn off" if state.on else "Turn on", primary=True, on_click=lambda: apply({"device_on": not state.on}))
            ui.text(status(), color="accent" if state.on else "muted")
            ui.button("Refresh", on_click=lambda: run("read"))
        pages = ["Light", "White", "Color", "More"]
        ui.select(pages, value=state.page if state.page in pages else "More",
                  style="segmented", on_change=show, id="mode")
        if state.page == "Light":
            light_panel()
        elif state.page == "White":
            white_panel()
        elif state.page == "Color":
            color_panel()
        else:
            more_panel()


@plugin.on_open
def opened():
    plugin.set_title("Tapo Local · 0.3.1")
    show("Light")
    run("toggle" if quick_enabled() else "read")
