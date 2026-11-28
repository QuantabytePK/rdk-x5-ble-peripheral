"""rdk_ble: make the RDK X5 a Bluetooth Low Energy peripheral that phones can connect to.

Copyright (C) 2026 QuantaByte Private Limited. GPL-2.0-only.
https://github.com/QuantabytePK/rdk-x5-ble-peripheral
"""
from .peripheral import Characteristic, Peripheral
from .signing import Signer, sign

__all__ = ["Peripheral", "Characteristic", "Signer", "sign"]
__version__ = "0.1.0"
