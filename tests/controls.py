import json


def widget(node, label):
    if node.get("id") == label or node.get("text") == label or node.get("label") == label:
        return node
    for child in node.get("children", []):
        found = widget(child, label)
        if found:
            return found


class Panel:
    def __init__(self, quick=False):
        mock = {"secrets.get": "aa", "ui.toast": None, "plugin.close": None,
                "plugin.open_settings": None, "settings.set": True}
        self.s = plugin_test.session(mock=mock, settings={"lamp":"192.168.1.10", "toggle_on_open":quick})
        self.draw(self.s.load())
        self.find("level")

    def draw(self, result):
        assert result.ok, result.error
        assert not result.ui.get("repairs"), result.ui["repairs"]
        self.root = {"children": result.ui["root"]}

    def find(self, label):
        w = widget(self.root, label)
        assert w, str(label) + " missing: " + str(self.root)[:550]
        return w

    def calls(self):
        return [json.loads(c["args"]["text"]) for c in self.s.calls()
                if c["op"] == "ui.toast" and c["args"]["text"].startswith("[")]

    def tap(self, label, value=None):
        before = len(self.calls())
        event = {"type":"back"}
        if label != "back":
            w = self.find(label)
            assert w.get("enabled", True), label
            event = {"type":"click" if value is None else "change", "id":w["id"], "value":value}
        self.draw(self.s.event(event))
        return self.calls()[before:]

    def write(self, label, params, value=None):
        calls = self.tap(label, value)
        assert calls == [["set_device_info", params], ["get_device_info", None]], str(label) + str(calls)


def test_power_and_brightness():
    p = Panel()
    assert p.calls() == [["get_device_info", None]], p.calls()
    assert p.tap("Refresh") == [["get_device_info", None]]
    for target in [False, True]:
        calls = p.tap("Turn off" if not target else "Turn on")
        assert [c for c in calls if c[0].startswith("set")] == [["set_device_info", {"device_on": target}]]
    for level in [5, 25, 50, 100]:
        p.write(str(level)+"%", {"device_on": True, "brightness": level})
        assert p.find("level")["value"] == level
    for level in [1, 73, 100]:
        p.write("level", {"device_on": True, "brightness": level}, level)


def test_white():
    p = Panel()
    assert not p.tap("mode", "White")
    for label, temp in [("Warm",2700), ("Neutral",4000), ("Cool",6500), ("white",2500), ("white",4700)]:
        p.write(label, {"device_on": True, "color_temp": temp}, temp if label=="white" else None)
        assert p.find("white")["value"] == temp


def test_color_and_back():
    p = Panel()
    p.tap("mode", "Color")
    for label, hue, sat in [("🔴 Red",0,100), ("🟠 Amber",35,100), ("🟢 Green",120,100),
                            ("🔵 Blue",240,100), ("🟣 Violet",275,100), ("🩷 Pink",330,75)]:
        p.write(label, {"device_on":True,"hue":hue,"saturation":sat,"color_temp":0})
    for back in ["‹ Palette", "back"]:
        p.tap("Fine tune hue & saturation")
        p.write("hue", {"device_on":True,"hue":190,"saturation":75,"color_temp":0}, 190)
        p.write("sat", {"device_on":True,"hue":190,"saturation":75,"color_temp":0}, 75)
        assert not p.tap(back)
        p.find("🔴 Red")


def test_preset_grid():
    p = Panel()
    p.tap("mode", "More")
    for button in ["Presets","Reload"]:
        assert p.tap(button) == [["get_preset_rules", {"start_index":0}]]
    p.write("Preset 1", {"device_on":True,"brightness":15,"color_temp":2700})
    p.write("Preset 2", {"device_on":True,"brightness":80,"color_temp":0,"hue":210,"saturation":95})
    for i in range(3,8):
        p.write("Preset "+str(i), {"device_on":True,"brightness":i*10})
    p.tap("‹ More")
    p.find("Effects")


def test_effects():
    p = Panel()
    p.tap("mode", "More")
    for button in ["Effects","Reload"]:
        assert p.tap(button) == [["get_dynamic_light_effect_rules", {"start_index":0}]]
    for key in ["L1","L2","stop"]:
        params = {"enable":True,"id":key} if key != "stop" else {"enable":False}
        assert p.tap("chips",key) == [["set_dynamic_light_effect_rule_enable", params], ["get_device_info",None]]
        assert p.find("chips")["value"] == [key]
    p.tap("back")
    p.find("Presets")


def test_host_controls():
    p = Panel()
    p.tap("mode", "More")
    p.tap("Toggle power on open",True)
    assert p.find("Toggle power on open")["checked"]
    p.tap("Settings")
    p.tap("Close panel")
    ops = [c["op"] for c in p.s.calls()]
    assert "plugin.open_settings" in ops and "plugin.close" in ops, ops
    p = Panel(True)
    assert [c for c in p.calls() if c[0].startswith("set")] == [["set_device_info", {"device_on":False}]]


def test_effect_to_static_and_off_to_effect():
    p = Panel()
    p.tap("Turn off")
    p.tap("mode", "More")
    p.tap("Effects")
    assert p.tap("chips", "L1") == [
        ["set_device_info", {"device_on":True}],
        ["set_dynamic_light_effect_rule_enable", {"enable":True,"id":"L1"}],
        ["get_device_info", None]]
    p.tap("‹ More")
    p.tap("mode", "Light")
    assert p.tap("25%") == [
        ["set_dynamic_light_effect_rule_enable", {"enable":False}],
        ["set_device_info", {"device_on":True,"brightness":25}],
        ["get_device_info", None]]
    p.find("25% · 3000 K")


def test_unconfirmed_and_failed_changes():
    p = Panel()
    p.tap("level", 61)
    assert p.find("level")["value"] == 42
    assert any("hasn't confirmed" in c["args"].get("text","") for c in p.s.calls())
    for level in [62, 63]:
        calls = p.tap("level", level)
        assert len([c for c in calls if c[0]=="set_device_info"]) == 1
        p.find("Could not confirm the change. Reconnect to check." if level==62 else "Lamp declined the request.")
        assert p.tap("Reconnect") == [["get_device_info",None]]
        p.find("level")
