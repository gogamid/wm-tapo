import hashlib
import json
from wm import ui


def sha(data):
    return hashlib.sha256(data).digest()


class Session:
    """Test double for the transport only. Emit calls to the test host."""
    def __init__(self, post, seed, auth):
        self.fail_read = False
        self.info = {"device_id": "aa", "model": "L530E", "device_on": True,
                     "brightness": 42, "color_temp": 3000, "hue": 0, "saturation": 0,
                     "dynamic_light_effect_enable": False}

    def request(self, method, params=None):
        ui.toast(json.dumps([method, params]))
        if method == "get_device_info":
            if self.fail_read:
                raise ValueError("Session expired")
            return self.info.copy()
        if method == "get_preset_rules":
            return {"states": [{"brightness": 15, "color_temp": 2700, "hue": 0, "saturation": 0},
                               {"brightness": 80, "color_temp": 0, "hue": 210, "saturation": 95},
                               {"brightness": 30}, {"brightness": 40}, {"brightness": 50},
                               {"brightness": 60}, {"brightness": 70}]}
        if method == "get_dynamic_light_effect_rules":
            return {"rule_list": [{"id": "L1", "scene_name": ""}, {"id": "L2", "scene_name": ""}]}
        if method == "set_dynamic_light_effect_rule_enable":
            self.info["dynamic_light_effect_enable"] = params["enable"]
            self.info["dynamic_light_effect_id"] = params.get("id")
            return
        assert method == "set_device_info"
        # Reserved levels exercise three failure paths without hardware.
        if params.get("brightness") == 61:
            return
        if params.get("brightness") == 62:
            self.fail_read = True
        if params.get("brightness") == 63:
            raise ValueError("Lamp declined the request.")
        self.info.update(params)
