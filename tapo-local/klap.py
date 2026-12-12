import aes
import hashlib
import json


def sha(data):
    return hashlib.sha256(data).digest()


class Session:
    def __init__(self, post, seed, auth):
        self.post = post
        first = post("handshake1", seed)
        remote = first[:16]
        material = seed + remote + auth
        if len(first) != 48 or first[16:] != sha(material):
            raise ValueError("Check your TP-Link ID and lamp address.")
        post("handshake2", sha(remote + seed + auth))
        self.keys = aes.expand(sha(b"lsk" + material)[:16])
        iv = sha(b"iv" + material)
        self.vector = iv[:12]
        self.sequence = int.from_bytes(iv[-4:], "big")
        self.sig = sha(b"ldk" + material)[:28]

    def request(self, method, params=None):
        message = {"method":method}
        if params is not None:
            message["params"] = params
        self.sequence = (self.sequence + 1) & 0xffffffff
        number = self.sequence.to_bytes(4, "big")
        vector = self.vector + number
        prefix = self.sig + number
        body = aes.encrypt(self.keys, vector, json.dumps(message).encode())
        signed = self.sequence if self.sequence < 2147483648 else self.sequence - 4294967296
        reply = self.post("request?seq=" + str(signed), sha(prefix + body) + body)
        if len(reply) < 48 or len(reply) % 16 or sha(prefix + reply[32:]) != reply[:32]:
            raise ValueError("Invalid lamp signature.")
        data = json.loads(aes.decrypt(self.keys, vector, reply[32:]).decode())
        if data.get("error_code") != 0:
            raise ValueError("Lamp declined the request.")
        return data.get("result")
