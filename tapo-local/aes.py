"""AES-128 CBC with PKCS#7 padding for signed KLAP messages."""
from tables import S, INV, F, R


def expand(key):
    keys = [list(key)]
    for rc in [1,2,4,8,16,32,64,128,27,54]:
        k = keys[-1]
        t = [S[k[13]] ^ rc, S[k[14]], S[k[15]], S[k[12]]]
        for i in range(16):
            t.append(k[i] ^ t[i])
        keys.append(t[4:])
    return keys


def xor(a,b):
    return [a[i] ^ b[i] for i in range(16)]


def mix(a, table):
    out = []
    for i in range(0, 16, 4):
        x = table[0][a[i]] ^ table[1][a[i+1]] ^ table[2][a[i+2]] ^ table[3][a[i+3]]
        out.extend([x >> 24, (x >> 16) & 255, (x >> 8) & 255, x & 255])
    return out


def encrypt(keys, iv, data):
    pad = 16 - len(data) % 16
    data += bytes([pad] * pad)
    out = []
    for offset in range(0, len(data), 16):
        a = xor(xor(data[offset:offset+16], iv), keys[0])
        for i in range(1, 11):
            a = [S[a[j]] for j in [0,5,10,15,4,9,14,3,8,13,2,7,12,1,6,11]]
            if i != 10:
                a = mix(a, F)
            a = xor(a, keys[i])
        iv = a
        out.extend(a)
    return bytes(out)


def decrypt(keys, iv, data):
    out = []
    for offset in range(0, len(data), 16):
        block = data[offset:offset+16]
        a = xor(block, keys[10])
        for i in range(9, -1, -1):
            a = [INV[a[j]] for j in [0,13,10,7,4,1,14,11,8,5,2,15,12,9,6,3]]
            a = xor(a, keys[i])
            if i:
                a = mix(a, R)
        out.extend(xor(a, iv))
        iv = block
    pad = out[-1]
    if not 1 <= pad <= 16 or out[-pad:] != [pad] * pad:
        raise ValueError("Invalid response padding")
    return bytes(out[:-pad])
