import klap
import json
import main

# Independent AES-CBC vectors from Python cryptography. No user data.
first = "101112131415161718191a1b1c1d1e1f7c26fdd1387b71ca2b32c7778087933352bceddf1b767f4f9230aa543df6153a"
status = "8351531b5462ed19307af3fa3cbc784fbd323af3b1b185496bba19873b714e29a33a784cdd06b7b92a8a43237e2c634f91287caf343aaad0bfc09cfb3914bc5cf1550d7c79b52b5f363aef8f20f954ab6d4a47d3d2e714c94b9dee933a9eef86c0810e924ce4aa1fac1ae6813b4aab0958e92d0e836dbd92390a0a0792128c5803f7a0a9503bb336400bd8e443d794bd"


def fixture(path, body):
    if path == "handshake1":
        return bytes.fromhex(first)
    if path == "handshake2":
        assert body.hex() == "b7e7e6c8b5f124e8a3b9c59773d08ad300ba302ab6128f43b715fc8804c5b603"
        return b""
    if path == "request?seq=-1161468584":
        assert body.hex() == "8bb01aae0ccaaad7fed426d441cc4ec856485b7f36681c7aef5d2ff9af4ef522f933ad817cd30bd03c31bc929c31cd36cbe14b7061beab2586ae203cc29633fd"
        return bytes.fromhex(status)
    assert path == "request?seq=-1161468583"
    assert body.hex() == "f68c5ddf7d87ab258a5846a4133af4a19f2697f7ab838a0b21cf3de837768551eba70f089bd1d352813edf785915095fc70b365261f884252a45d40d590696cc632ef38e82aec4a0371c5df748dbe5dca7e86bbe798f45b982cfea4d5fe33cef"
    return bytes.fromhex("fb3eb88bacc6b367b0e056c68d7f4ffab7ce503a6344a6fc82da9223e521b9d66e32b62eb91c893ebac40ca90c1e0d406ea20e2f204b11f1423851db83274696")


def test_signed_session():
    client = klap.Session(fixture, bytes(range(16)), bytes(range(32)))
    assert client.request("get_device_info")["device_on"] is True
    client.request("set_device_info", {"device_on": False})


def test_invalid_signature():
    def corrupt(path, body):
        reply = fixture(path, body)
        if path.startswith("request"):
            return b"\x00" + reply[1:]
        return reply
    client = klap.Session(corrupt, bytes(range(16)), bytes(range(32)))
    try:
        client.request("get_device_info")
        assert False
    except ValueError as error:
        assert "signature" in str(error)


def test_stock_keyboard():
    # No host answers at all: the point is that the plugin now tries the
    # handshake on any keyboard instead of stopping at a build-specific marker.
    mock = {"secrets.get": "example", "http.request": {"error": {"kind": "NotImplementedError", "message": "no answer"}}}
    s = plugin_test.session(mock=mock, settings={"lamp": "192.168.1.10", "email": "a", "password": "b"})
    r = s.load()
    assert r.ok, r.error
    calls = [c for c in s.calls() if c["op"] == "http.request"]
    assert len(calls) == 1 and calls[0]["args"]["url"].endswith("/app/handshake1"), r.ui


def test_read_and_presets():
    info = {"device_on": True, "brightness": 60, "hue": 355, "saturation": 80,
            "color_temp": 0, "preset": 2, "dynamic_light_effect_enable": False}
    main.read_from(info)
    assert main.state.on is True and main.state.brightness == 60
    assert main.state.hue == 355 and main.state.kelvin != 0
    assert main.state.preset == "Preset 2" and main.state.effect is None

    rules = {"states": [
        {"hue": 0, "saturation": 0, "brightness": 20},
        {"color_temp": 2700, "brightness": 50},
        {"hue": 120, "saturation": 100},
        {"brightness": 0},
    ]}
    entries = main.preset_entries(rules)
    assert main.preset_entries({"preset_state": rules["states"]}) == entries
    assert [e["name"] for e in entries] == ["Preset 1", "Preset 2", "Preset 3"]
    assert entries[1]["cmd"] == {"brightness": 50, "color_temp": 2700}
    assert entries[2]["cmd"] == {"hue": 120, "saturation": 100}

    effects = main.effect_entries({"rule_list": [
        {"id": "L1", "scene_name": "UGFydHk="},
        {"id": "L2", "scene_name": "Relax"},
        {"id": "L3", "scene_name": ""},
    ]})
    assert effects == [{"name": "Party", "id": "L1"}, {"name": "Relax", "id": "L2"}]
