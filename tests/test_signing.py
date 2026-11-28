import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rdk_ble import Characteristic, Signer, sign  # noqa: E402


def payload(secret, nonce, cmd):
    return json.dumps({"c": cmd, "m": sign(secret, nonce, cmd)}).encode()


def test_signed_command_accepted():
    s = Signer(lambda: ["a", "key"], {"go"})
    assert s.check(payload("key", s.nonce, "go")) == "go"


def test_nonce_used_once():
    s = Signer(lambda: ["key"], {"go"})
    n = s.nonce
    p = payload("key", n, "go")
    assert s.check(p) == "go"
    assert s.check(p) is None  # replay with the old nonce fails


def test_wrong_secret_unknown_command_and_junk_rejected():
    s = Signer(lambda: ["key"], {"go"})
    assert s.check(payload("nope", s.nonce, "go")) is None
    assert s.check(payload("key", s.nonce, "reboot")) is None
    assert s.check(b"junk") is None


def test_characteristic_flags():
    assert Characteristic("u", read=lambda: b"").flags == ["read"]
    assert Characteristic("u", read=lambda: b"", notify=True).flags == ["read", "notify"]
    assert Characteristic("u", write=lambda d: None).flags == ["write"]
