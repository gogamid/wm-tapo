import json

lamp = {"on":True, "hue":10, "saturation":80, "kelvin":3000, "brightness":60,
        "preset":["Reading"], "effect":["Party"]}
mock = {
    "secrets.get": [{"when":{"name":"token"}, "reply":"example"}],
    "http.request": [
        {"when":{"method":"GET"}, "reply":{"status":200, "text":'{"nonce":"test"}'}},
        {"when":{"method":"POST"}, "reply":{"status":200, "text":json.dumps(lamp)}}
    ]
}


def commands(session):
    return [json.loads(c["args"]["body"]) for c in session.calls()
            if c["op"] == "http.request" and c["args"]["method"] == "POST"]


def test_panel():
    s = plugin_test.session(mock=mock, settings={"server":"http://192.168.1.2:17748", "quick":False})
    r = s.load()
    assert r.ok, r.error
    assert "Turn off" in json.dumps(r.ui), r.ui
    assert commands(s)[0]["command"] == "status"
    s.event({"type":"click","id":"button:Read"})
    assert commands(s)[-1]["command"] == "white:4000:75"


def test_quick():
    s = plugin_test.session(mock=mock, settings={"server":"http://192.168.1.2:17748", "quick":True})
    r = s.load()
    assert r.ok, r.error
    assert commands(s) == [{"nonce":"test", "command":"toggle",
                            "mac":"46e814fd575d4ad2052f14533fa981a3528f90f79ab7a997050e5c9ca9c4a980"}], r.ui


def test_pair():
    pairing = {"secrets.get":None, "secrets.set":True, "http.request":[
        {"when":{"url":"http://192.168.1.2:17748/pair"}, "reply":{"status":200,"text":'{"key":"example"}'}}
    ] + mock["http.request"]}
    s = plugin_test.session(mock=pairing, settings={"server":"192.168.1.2/abcdef1234"})
    r = s.load()
    assert r.ok, r.error
    assert "Turn off" in json.dumps(r.ui), r.ui
    assert len([c for c in s.calls() if c["op"] == "secrets.set"]) == 2
