"""Keep one authenticated retail executable for private Ninja Gaiden builds."""
import argparse
import base64
import binascii
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import sys

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"NGB-PRIVATE-BUILD-INPUT-1\n"
AAD = b"ajellia81-cmd/ngbrecomp:retail-USA:default.xbe:v1"
EXPECTED_SIZE = 4_571_136
EXPECTED_SHA256 = "5fa3997b0d518a9db3867ca6ae2942c99e5349fd138f536ff56772e1a0202200"
ENVELOPE_SIZE = len(MAGIC) + 12 + EXPECTED_SIZE + 16


def verify_source(data):
    if len(data) != EXPECTED_SIZE or not data.startswith(b"XBEH"):
        raise ValueError("Unexpected retail executable format")
    if not hmac.compare_digest(hashlib.sha256(data).hexdigest(), EXPECTED_SHA256):
        raise ValueError("Unexpected retail executable version")


def seal(data, key):
    verify_source(data)
    nonce = secrets.token_bytes(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, data, AAD)


def unseal(data, key):
    if len(data) != ENVELOPE_SIZE or not data.startswith(MAGIC):
        raise ValueError("Invalid input envelope")
    start = len(MAGIC)
    restored = AESGCM(key).decrypt(data[start:start+12], data[start+12:], AAD)
    verify_source(restored)
    return restored


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "open"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        key = base64.b64decode(os.environ.get("NGB_BUILD_INPUT_KEY", ""), validate=True)
        if len(key) != 32:
            raise ValueError("Expected an AES-256 input key")
        with args.source.open("rb") as source:
            data = source.read(max(ENVELOPE_SIZE, EXPECTED_SIZE) + 1)
        result = (seal if args.action == "seal" else unseal)(data, key)
        fd = os.open(args.destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(result)
    except (OSError, ValueError, InvalidTag, binascii.Error):
        print("Private input failed validation or could not be written; no replacement accepted.", file=sys.stderr)
        return 1
    print("Verified the retail USA private build input.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
