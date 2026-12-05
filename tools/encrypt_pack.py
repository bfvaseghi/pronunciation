#!/usr/bin/env python3
"""Encrypt a lesson file for the app.

The site is public, so lessons are stored here only in encrypted form. The app
decrypts them on the device with a setup code that is never kept in this repo.

    python3 tools/encrypt_pack.py KEYFILE lesson.json packs/p1.bin

KEYFILE holds the setup code: 32 hex characters (dashes and spaces are ignored).
Output layout: the 4 bytes "PRN1", a 12-byte nonce, then AES-128-GCM ciphertext.
After adding or changing a file, list it in packs/index.json and raise its "rev"
so the app fetches it again. packs/check.bin is the text "ok", encrypted the
same way; the app uses it to test a code.
"""
import os, re, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def encrypt(key_hex: str, data: bytes) -> bytes:
    key = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", key_hex))
    if len(key) != 16:
        raise SystemExit("the setup code must be 32 hex characters")
    nonce = os.urandom(12)
    return b"PRN1" + nonce + AESGCM(key).encrypt(nonce, data, None)

if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    keyfile, src, dst = sys.argv[1:]
    data = b"ok" if src == "--check" else open(src, "rb").read()
    open(dst, "wb").write(encrypt(open(keyfile).read(), data))
    print(dst, os.path.getsize(dst), "bytes")
