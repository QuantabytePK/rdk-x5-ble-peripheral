# Bluetooth LE peripheral for the RDK X5

![Bluetooth LE on the RDK X5, made by QuantaByte](docs/og.png)

**Let a phone talk to your D-Robotics RDK X5 over Bluetooth**, with no Wi-Fi and no internet. `rdk_ble` is a small Python library that turns the X5 into a Bluetooth Low Energy device: it advertises a name, and phones can read values, subscribe to updates and send commands (also searched as "RDK X5 Bluetooth", "RDK X5 BLE GATT server", "RDK X5 phone app").

Useful for: setting up a headless robot from a phone, showing its status, or getting it back on the network when Wi-Fi is down.

- **Nothing to install:** it uses BlueZ, dbus-python and GLib, which the RDK OS already ships.
- **Read, notify, write:** define characteristics with plain Python functions.
- **Signed commands:** an optional helper lets only a phone holding a shared secret trigger actions, and a recorded command cannot be replayed.
- **Runs beside other Bluetooth services** on the same board.

## Quick start

```python
from rdk_ble import Peripheral, Characteristic

p = Peripheral("My X5", service_uuid="7e5a0001-6264-4b10-8a6e-726478350001")
temp = p.add(Characteristic("7e5a0002-6264-4b10-8a6e-726478350001",
                            read=lambda: b"42 C", notify=True))
p.add(Characteristic("7e5a0003-6264-4b10-8a6e-726478350001",
                     write=lambda data: print("phone sent", data)))
p.start()            # returns at once; Bluetooth runs on its own thread

temp.notify(b"43 C") # push a new value to subscribed phones
```

Run it with `sudo` (BlueZ needs it for advertising) and the system Python: `sudo python3 your_program.py`.

## Example: network status and a Wi-Fi rescue button

```bash
git clone https://github.com/QuantabytePK/rdk-x5-ble-peripheral.git
cd rdk-x5-ble-peripheral
sudo python3 examples/network_status.py
```

A phone app such as nRF Connect sees **"RDK X5 &lt;hostname&gt;"**. It can read the Wi-Fi network and IP address (and get updates when they change), and send a signed `wifi_reconnect` command. The shared secret is created on first run in `/etc/rdk-ble/secret`.

## Signed commands

The phone reads a fresh random nonce from the board and writes
`{"c": "<command>", "m": HMAC-SHA256(secret, nonce + "|" + command)}`.
The board accepts it only if the signature matches one of its secrets, and replaces the nonce after every write:

```python
from rdk_ble import Signer
signer = Signer(lambda: ["my-secret"], commands={"wifi_reconnect"})
command = signer.check(data)   # the command name, or None
```

## Status

| | State |
|---|---|
| Service and advertisement register on the RDK X5, beside another BLE service | tested |
| Read, notify and signed write | tested with Android and iOS phones in an app built on the same code |
| The bundled example with nRF Connect | please report results |

Tested on RDK X5 (8 GB), RDK OS 3.5.0 (Ubuntu 22.04, kernel 6.1.83), BlueZ 5.64.

## Related

- [rdk-x5-imx708](https://github.com/QuantabytePK/rdk-x5-imx708): Raspberry Pi Camera Module 3 on the RDK X5.
- [rdk-x5-wifi-watchdog](https://github.com/QuantabytePK/rdk-x5-wifi-watchdog): automatic recovery from RDK X5 Wi-Fi hangs.
- [rdk-x5-inmp441](https://github.com/QuantabytePK/rdk-x5-inmp441): an I2S microphone on the RDK X5.
- [rdk-x5-ds3231](https://github.com/QuantabytePK/rdk-x5-ds3231): the right time on the RDK X5 without internet.

## Author and contact

| | |
|---|---|
| Company | QuantaByte Private Limited ([quantabyte.org](https://quantabyte.org), [github.com/QuantabytePK](https://github.com/QuantabytePK)) |
| Author | Malik Zohaib Mustafa ([@zohaibcodes9642](https://github.com/zohaibcodes9642), [LinkedIn](https://www.linkedin.com/in/malikzohaibmustafa)) |
| Email | ceo@quantabyte.org |

For bugs and questions, please open an issue so that others can find the answer.

## Licence

Copyright (C) 2026 QuantaByte Private Limited. Released under GPL-2.0-only: see [LICENSE](LICENSE). Keep the copyright notice and author credit in every copy, and publish your changes if you distribute a changed version. Credit it as: "Bluetooth LE peripheral for the RDK X5 by QuantaByte Private Limited, https://github.com/QuantabytePK/rdk-x5-ble-peripheral".

This is an independent project, not affiliated with or endorsed by D-Robotics. No warranty: see the licence.
