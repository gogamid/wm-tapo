import hashlib
import secrets
from wm import plugin, ui, http, secrets as vault
from klap import Session, sha

state = plugin.state(message="Connecting…", ready=False)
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


def run(action):
    global active
    state.ready = False
    try:
        ip = (plugin.settings.get("lamp") or "").strip().removeprefix("http://").rstrip("/")
        parts = ip.split(".")
        if len(parts) != 4 or not all(p.isdigit() and len(p) <= 3 and int(p) <= 255 for p in parts):
            state.message = "Set the lamp IP in WM Tapo Lab. Stock WM has no local session support."
            return
        if not (parts[0] == "10" or parts[:2] == ["192", "168"] or
                (parts[0] == "172" and 16 <= int(parts[1]) <= 31)):
            state.message = "Use a private Wi-Fi address."
            return
        email = (plugin.settings.get("email") or "").strip()
        password = plugin.settings.get("password")
        pin = vault.get("paired_device")
        if email and password:
            auth = sha(hashlib.sha1(email.encode()).digest() + hashlib.sha1(password.encode()).digest())
        else:
            saved = vault.get("paired_hash")
            if not saved or not pin or email or password:
                state.message = "Enter both TP-Link fields once in WM Tapo Lab settings."
                return
            auth = bytes.fromhex(saved)
        if not active or active[0] != ip or active[1] != auth:
            active = (ip, auth, connect(ip, auth))
        client = active[2]
        info = client.request("get_device_info")
        device = info.get("device_id")
        if not device or not info.get("model", "").startswith("L530") or (pin and pin != device):
            raise ValueError("Unexpected device. Check the IP. No change sent.")
        on = info["device_on"]
        if not isinstance(on, bool):
            raise ValueError("Unknown lamp state.")
        if email and password:
            vault.set("paired_hash", auth.hex())
            vault.set("paired_device", device)
            plugin.settings.reset("password")
            plugin.settings.reset("email")
            action = "read"
        if action == "toggle":
            client.request("set_device_info", {"device_on":not on})
            on = not on
        state.message = "Lamp on" if on else "Lamp off"
        state.ready = True
        if action == "toggle" and plugin.settings.get("quick"):
            ui.toast(state.message)
            plugin.close()
    except PermissionError:
        active = None
        state.message = "Allow Network and Local network for Tapo Local."
    except ValueError as error:
        active = None
        state.message = str(error)
    except Exception as error:
        active = None
        state.message = "Refresh to check lamp state. " + type(error).__name__


@plugin.on_open
def opened():
    run("toggle" if plugin.settings.get("quick") else "read")


def render():
    with ui.column():
        ui.text(state.message)
        with ui.row():
            ui.button("Settings", on_click=plugin.open_settings)
            ui.button("Refresh", on_click=lambda: run("read"))
            ui.button("Toggle", on_click=lambda: run("toggle"), enabled=state.ready, primary=True)
