"""Signed commands: only a phone that holds a shared secret can trigger an action, and a recorded
command cannot be replayed.

The phone reads a fresh random nonce from the board, then writes
``{"c": command, "m": HMAC-SHA256(secret, nonce + "|" + command)}``. The nonce changes after every write.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets


def sign(secret: str, nonce: str, command: str) -> str:
    return hmac.new(secret.encode(), f"{nonce}|{command}".encode(), hashlib.sha256).hexdigest()


class Signer:
    def __init__(self, secrets_fn, commands):
        """``secrets_fn()`` returns the accepted secrets (one per paired phone); ``commands`` the allowed names."""
        self.secrets_fn = secrets_fn
        self.commands = set(commands)
        self.nonce = secrets.token_hex(8)

    def check(self, payload: bytes) -> str | None:
        """The command in ``payload`` if correctly signed for the current nonce, else None. The nonce is
        replaced either way, so every nonce is used once."""
        nonce, self.nonce = self.nonce, secrets.token_hex(8)
        try:
            msg = json.loads(bytes(payload).decode())
            command, mac = str(msg["c"]), str(msg["m"])
        except Exception:
            return None
        if command not in self.commands:
            return None
        for s in self.secrets_fn():
            if hmac.compare_digest(sign(s, nonce, command), mac):
                return command
        return None
