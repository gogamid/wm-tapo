import hmac
import tempfile
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch
from aiohttp.test_utils import TestClient, TestServer
import bridge


class LampTest(IsolatedAsyncioTestCase):
    async def test_one_use(self):
        app = bridge.application({"key":"example"}, "127.0.0.1")
        with tempfile.TemporaryDirectory() as d, patch.object(bridge, "PAIRING", Path(d)/"ticket.json"):
            bridge.save(bridge.PAIRING, dict(code="abc", expires=bridge.time.time()+30, tries=5))
            async with TestClient(TestServer(app)) as c:
                self.assertEqual((await c.post("/pair", data="wrong")).status, 403)
                self.assertEqual(await (await c.post("/pair", data="abc")).json(), {"key":"example"})
                self.assertEqual((await c.post("/pair", data="abc")).status, 403)

    async def test_toggle_only_once(self):
        light = Mock(hsv=(10, 70, 50), color_temp=0)
        dev = Mock(device_id="lamp", is_on=False, modules={bridge.Module.Light: light},
                   turn_on=AsyncMock(), update=AsyncMock(), disconnect=AsyncMock())
        dev.turn_on.side_effect = lambda: setattr(dev, "is_on", True)
        config = dict(host="test", digest="test", key="example", device="lamp")
        app = bridge.application(config, "127.0.0.1")
        with patch.object(bridge, "connect", AsyncMock(return_value=dev)):
            async with TestClient(TestServer(app)) as c:
                nonce = (await (await c.get("/challenge")).json())["nonce"]
                signed = hmac.new(b"example", (nonce+":toggle").encode(), "sha256").hexdigest()
                body = dict(command="toggle", nonce=nonce, mac=signed)
                self.assertTrue((await (await c.post("/lamp", json=body)).json())["on"])
                self.assertEqual((await c.post("/lamp", json=body)).status, 403)
                dev.turn_on.assert_awaited_once()
                self.assertEqual((await c.get("/challenge", headers={"Origin":"https://example.org"})).status, 403)

    async def test_boundaries(self):
        light = Mock(set_state=AsyncMock(), hsv=(10, 70, 50), color_temp=0)
        dev = Mock(modules={bridge.Module.Light:light}, update=AsyncMock())
        with self.assertRaises(ValueError):
            await bridge.operate(dev, "level:101")
        light.set_state.assert_not_awaited()
        await bridge.operate(dev, "color:120:75:50")
        light.set_state.assert_awaited_once_with(bridge.LightState(hue=120,saturation=75,brightness=50,color_temp=0))
