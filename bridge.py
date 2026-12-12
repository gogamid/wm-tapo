"""WM Tapo: a same-phone, single-bulb bridge for Termux."""
import argparse
import asyncio
import base64
import getpass
import hmac
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import time

from aiohttp import web
from kasa import (Credentials, Device, DeviceConfig, DeviceConnectionParameters,
                  DeviceEncryptionType, DeviceFamily, LightState, Module)
from kasa.exceptions import AuthenticationError, KasaException
from kasa.transports.klaptransport import KlapTransportV2

CONFIG = Path.home() / ".config/wm-tapo/config.json"
PORT = 17748
PAIRING = CONFIG.with_name("pair.json")


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data))
    temp.replace(path)


def invite(host):
    code = secrets.token_hex(5)
    save(PAIRING, dict(code=code, expires=time.time()+1800, tries=5))
    print("Paste into Tapo Lamp → Pairing address (valid once, 30 min):")
    print(f"{phone_ip(host)}/{code}")


def phone_ip(bulb):
    ip = ipaddress.IPv4Address(bulb)
    if not any(ip in ipaddress.ip_network(cidr) for cidr in
               ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]):
        raise ValueError("Use the bulb's private IPv4 address.")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect((str(ip), 80))
        return sock.getsockname()[0]


async def connect(host, digest):
    params = DeviceConnectionParameters(DeviceFamily.SmartTapoBulb, DeviceEncryptionType.Klap, 2)
    dev = await Device.connect(config=DeviceConfig(
        host, credentials_hash=digest, connection_type=params, timeout=3))
    if not dev.model.startswith("L530") or Module.Light not in dev.modules:
        await dev.disconnect()
        raise ValueError("Expected a Tapo L530 bulb.")
    return dev


async def setup(host):
    phone_ip(host)
    email = input("TP-Link ID email: ").strip()
    password = getpass.getpass("TP-Link ID password (hidden): ")
    if not email or not password:
        raise ValueError("Both fields are required.")
    digest = base64.b64encode(KlapTransportV2.generate_auth_hash(
        Credentials(email, password))).decode()
    dev = await connect(host, digest)
    try:
        config = dict(host=host, digest=digest, device=dev.device_id, key=secrets.token_hex(16))
        print(dev.model, "on" if dev.is_on else "off")
    finally:
        await dev.disconnect()
    CONFIG.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    save(CONFIG, config)
    invite(host)


def bounded(value, low, high):
    n = int(value)
    if not low <= n <= high:
        raise ValueError("Out of range")
    return n


def options(dev):
    presets = dev.modules.get(Module.LightPreset)
    effects = dev.modules.get(Module.LightEffect)
    return {"preset": presets.preset_list[1:] if presets else [],
            "effect": effects.effect_list if effects else []}


async def operate(dev, command):
    light = dev.modules[Module.Light]
    match command.split(":"):
        case ["status"]:
            pass
        case ["toggle"]:
            await (dev.turn_off() if dev.is_on else dev.turn_on())
        case ["level", level]:
            await light.set_state(LightState(brightness=bounded(level, 1, 100)))
        case ["white", temp, level]:
            await light.set_state(LightState(color_temp=bounded(temp, 2500, 6500),
                                             brightness=bounded(level, 1, 100)))
        case ["color", hue, sat, level]:
            await light.set_state(LightState(color_temp=0, hue=bounded(hue, 0, 360),
                                             saturation=bounded(sat, 0, 100),
                                             brightness=bounded(level, 1, 100)))
        case [kind, index] if kind in ("preset", "effect"):
            choices = options(dev)[kind]
            name = choices[bounded(index, 0, len(choices)-1)]
            if kind == "preset":
                await dev.modules[Module.LightPreset].set_preset(name)
            else:
                await dev.modules[Module.LightEffect].set_effect(name)
        case _:
            raise ValueError("Unknown command")
    if command != "status":
        await dev.update()
    hue, sat, level = light.hsv
    return dict(on=dev.is_on, hue=hue, saturation=sat, brightness=level,
                kelvin=light.color_temp, **options(dev))


def application(config, local):
    challenges = {}
    lock = asyncio.Lock()
    dev = None

    @web.middleware
    async def same_phone(request, handler):
        if request.remote != local or request.headers.get("Origin"):
            raise web.HTTPForbidden()
        return await handler(request)

    async def challenge(request):
        now = time.monotonic()
        for token in list(challenges):
            if challenges[token] < now:
                del challenges[token]
        if len(challenges) >= 64:
            raise web.HTTPTooManyRequests()
        nonce = secrets.token_hex(16)
        challenges[nonce] = now + 15
        return web.json_response({"nonce":nonce}, headers={"Cache-Control":"no-store"})

    async def pair(request):
        body = await request.read()
        if not PAIRING.exists():
            raise web.HTTPForbidden()
        ticket = json.loads(PAIRING.read_text())
        if time.time() >= ticket["expires"] or ticket["tries"] <= 0:
            raise web.HTTPForbidden()
        if not hmac.compare_digest(body, ticket["code"].encode()):
            ticket["tries"] -= 1
            save(PAIRING, ticket)
            raise web.HTTPForbidden()
        PAIRING.unlink()
        return web.json_response({"key":config["key"]}, headers={"Cache-Control":"no-store"})

    async def close(app):
        nonlocal dev
        if dev is not None:
            await dev.disconnect()
            dev = None

    async def lamp(request):
        nonlocal dev
        try:
            data = await request.json()
            nonce, command, mac = data["nonce"], data["command"], data["mac"]
            if not all(isinstance(s, str) and s.isascii() for s in (nonce, command, mac)):
                raise ValueError
        except (TypeError, KeyError, ValueError):
            raise web.HTTPBadRequest()
        expected = hmac.new(config["key"].encode(), (nonce + ":" + command).encode(), "sha256")
        if challenges.pop(nonce, 0) <= time.monotonic() or not hmac.compare_digest(mac, expected.hexdigest()):
            raise web.HTTPForbidden()
        async with lock:
            try:
                async with asyncio.timeout(12):
                    if dev is None:
                        dev = await connect(config["host"], config["digest"])
                    else:
                        await dev.update()
                    if dev.device_id != config["device"]:
                        raise ValueError("Different bulb")
                    return web.json_response(await operate(dev, command))
            except (KasaException, OSError, ValueError, TimeoutError):
                await close(request.app)
                return web.json_response({"error":"Check lamp address, power and pairing. Refresh before retrying."})

    app = web.Application(middlewares=[same_phone], client_max_size=1024)
    app.router.add_get("/challenge", challenge)
    app.router.add_post("/pair", pair)
    app.router.add_post("/lamp", lamp)
    app.on_cleanup.append(close)
    return app


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", metavar="BULB_IP")
    parser.add_argument("--pair", action="store_true", help="Print a fresh one-use pairing address")
    args = parser.parse_args()
    if args.setup:
        try:
            asyncio.run(setup(args.setup))
        except AuthenticationError:
            raise SystemExit("Check your TP-Link ID and Third-Party Compatibility in Tapo.")
        except (KasaException, OSError, ValueError) as error:
            raise SystemExit(f"Setup failed ({type(error).__name__}). Check Wi-Fi and bulb address.")
    if not CONFIG.exists():
        raise SystemExit("Run with --setup BULB_IP first.")
    config = json.loads(CONFIG.read_text())
    local = phone_ip(config["host"])
    print(f"Bridge URL: http://{local}:{PORT}")
    if args.pair:
        invite(config["host"])
        raise SystemExit
    web.run_app(application(config, local), host=local, port=PORT, access_log=None)
