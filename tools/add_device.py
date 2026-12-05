#!/usr/bin/env python3
"""Register a device so the app on it can open the lessons.

    python3 tools/add_device.py "DEVICE CODE" "label" [k1=KEYFILE ...]

The device code is shown in the app (70 hex characters; spaces are ignored). It is
the device's public key plus a checksum, so it is not a secret. Each KEYFILE holds
one lesson key as 32 hex characters. This lists the device in keys/devices.json and
writes keys/<device id>.json with any keys given, wrapped so only that device can open
them. Usually no keys are given: register the device, then run tools/publish_lesson.py on
each lesson (kept in the "Pronunciation app lessons" folder in Bardia's Google Drive), which
wraps every lesson's key for every registered device. Nothing secret goes in the repository.

Wrapping: an ephemeral P-256 key agrees a secret with the device key (ECDH), HKDF-SHA256
(info "pron-wrap-1") turns it into an AES-256-GCM key, and that encrypts the lesson key.
"""
import datetime, hashlib, json, os, re, sys
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

def parse_code(code):
    h = re.sub(r"[^0-9a-fA-F]", "", code).lower()
    if len(h) != 70:
        raise SystemExit(f"the device code must be 70 hex characters, got {len(h)}")
    pub, digest = bytes.fromhex(h[:66]), hashlib.sha256(bytes.fromhex(h[:66])).digest()
    if digest[8:10].hex() != h[66:]:
        raise SystemExit("the device code does not match its checksum; read it again")
    return pub, digest[:8].hex()

def wrap(pub33, key_id, key):
    device = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), pub33)
    eph = ec.generate_private_key(ec.SECP256R1())
    aes = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"pron-wrap-1").derive(eph.exchange(ec.ECDH(), device))
    iv = os.urandom(12)
    point = eph.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return {"id": key_id, "eph": point.hex(), "iv": iv.hex(), "ct": AESGCM(aes).encrypt(iv, key, None).hex()}

if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    pub, dev_id = parse_code(sys.argv[1])
    label = sys.argv[2]
    keys = []
    for arg in sys.argv[3:]:
        key_id, path = arg.split("=", 1)
        raw = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", open(path).read()))
        if len(raw) != 16:
            raise SystemExit(f"{path} must hold 32 hex characters")
        keys.append(wrap(pub, key_id, raw))
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "keys")
    os.makedirs(root, exist_ok=True)
    path = os.path.join(root, dev_id + ".json")
    old = json.load(open(path))["keys"] if os.path.exists(path) else []
    ids = {k["id"] for k in keys}
    json.dump({"v": 1, "keys": [k for k in old if k["id"] not in ids] + keys}, open(path, "w"))
    reg_path = os.path.join(root, "devices.json")
    reg = json.load(open(reg_path)) if os.path.exists(reg_path) else {"v": 1, "devices": []}
    reg["devices"] = [d for d in reg["devices"] if d["id"] != dev_id] + [{"id": dev_id, "pub": pub.hex(), "label": label, "added": datetime.date.today().isoformat()}]
    json.dump(reg, open(reg_path, "w"), indent=1)
    print("registered", label, "as", dev_id)
