"""Example: the RDK X5's network status over Bluetooth, plus a signed "reconnect Wi-Fi" command.

A phone (e.g. nRF Connect) sees a device named "RDK X5 <hostname>", reads or subscribes to the status
(JSON: Wi-Fi network and IP address), and can ask the board to reconnect its Wi-Fi, even when the
network itself is down. Run with: sudo python3 examples/network_status.py
"""
import json
import logging
import os
import secrets
import socket
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rdk_ble import Characteristic, Peripheral, Signer  # noqa: E402

SERVICE = "7e5a0001-6264-4b10-8a6e-726478350001"
STATUS = "7e5a0002-6264-4b10-8a6e-726478350001"
NONCE = "7e5a0003-6264-4b10-8a6e-726478350001"
COMMAND = "7e5a0004-6264-4b10-8a6e-726478350001"
SECRET_FILE = "/etc/rdk-ble/secret"


def secret() -> str:
    """One shared secret, made on first run. Give it to your phone app to sign commands."""
    if not os.path.exists(SECRET_FILE):
        os.makedirs(os.path.dirname(SECRET_FILE), exist_ok=True)
        with open(os.open(SECRET_FILE, os.O_WRONLY | os.O_CREAT, 0o600), "w") as fh:
            fh.write(secrets.token_urlsafe(24))
    return open(SECRET_FILE).read().strip()


def status() -> bytes:
    def sh(*cmd):
        return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
    ssid = next((l.split(":", 1)[1] for l in sh("nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi").splitlines()
                 if l.startswith("yes:")), "")
    ip = (sh("ip", "-4", "-o", "addr", "show", "wlan0").split() + [""] * 4)[3].split("/")[0]
    return json.dumps({"ssid": ssid, "ip": ip}, separators=(",", ":")).encode()


def main():
    logging.basicConfig(level=logging.INFO)
    key = secret()
    signer = Signer(lambda: [key], commands={"wifi_reconnect"})

    def command(data: bytes):
        c = signer.check(data)
        logging.info("command: %s", c or "rejected")
        if c == "wifi_reconnect":
            subprocess.run(["nmcli", "dev", "connect", "wlan0"])

    p = Peripheral(f"RDK X5 {socket.gethostname()}", SERVICE)
    st = p.add(Characteristic(STATUS, read=status, notify=True))
    p.add(Characteristic(NONCE, read=lambda: signer.nonce.encode()))
    p.add(Characteristic(COMMAND, write=command))
    p.on_ready = lambda: logging.info("advertising as %s", p.name)
    p.start()
    last = b""
    while True:
        now = status()
        if now != last:
            st.notify(now)
            last = now
        time.sleep(5)


if __name__ == "__main__":
    main()
