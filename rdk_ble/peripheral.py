"""A BLE GATT peripheral on BlueZ, using only what the RDK OS already has (dbus-python and GLib).

    from rdk_ble import Peripheral, Characteristic
    p = Peripheral("My X5", service_uuid="...")
    status = p.add(Characteristic("...", read=lambda: b"hello", notify=True))
    p.add(Characteristic("...", write=lambda data: print(data)))
    p.start()              # returns at once; BlueZ runs on its own thread
    status.notify(b"new value")

Reads and notifications are bytes. Writes call ``write(data: bytes)``.
"""
from __future__ import annotations

import logging
import threading

log = logging.getLogger("rdk_ble")
BLUEZ = "org.bluez"
PROPS = "org.freedesktop.DBus.Properties"
GATT_CHR = "org.bluez.GattCharacteristic1"


class Characteristic:
    def __init__(self, uuid: str, read=None, write=None, notify: bool = False):
        self.uuid, self.read_fn, self.write_fn, self.can_notify = uuid, read, write, notify
        self._push = None  # set once registered

    @property
    def flags(self) -> list[str]:
        f = []
        if self.read_fn:
            f.append("read")
        if self.write_fn:
            f.append("write")
        if self.can_notify:
            f.append("notify")
        return f

    def notify(self, value: bytes) -> None:
        """Send ``value`` to connected phones that subscribed (no-op before start())."""
        if self._push:
            self._push(bytes(value))


class Peripheral:
    def __init__(self, name: str, service_uuid: str, adapter: str = "/org/bluez/hci0",
                 base_path: str = "/io/rdk_ble"):
        self.name, self.service_uuid, self.adapter, self.base = name, service_uuid, adapter, base_path
        self.chars: list[Characteristic] = []
        self.subscribers = 0
        self.on_ready = None  # callback() once BlueZ accepted the service and advert
        self.on_error = None  # callback(message)

    def add(self, ch: Characteristic) -> Characteristic:
        self.chars.append(ch)
        return ch

    def start(self) -> None:
        threading.Thread(target=self._run, name="rdk-ble", daemon=True).start()

    def _run(self) -> None:
        try:
            self._serve()
        except Exception as e:  # no adapter, BlueZ not running...
            log.warning("Bluetooth unavailable: %s", e)
            if self.on_error:
                self.on_error(str(e))

    def _serve(self) -> None:
        import dbus
        import dbus.mainloop.glib
        import dbus.service
        from gi.repository import GLib

        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        bus = dbus.SystemBus()
        me = self

        def ba(data: bytes):
            return dbus.Array([dbus.Byte(b) for b in data], signature="y")

        class Invalid(dbus.exceptions.DBusException):
            _dbus_error_name = "org.freedesktop.DBus.Error.InvalidArgs"

        class Chr(dbus.service.Object):
            def __init__(self, ch: Characteristic, path: str, service_path: str):
                self.ch, self.path, self.service_path, self.notifying = ch, path, service_path, False
                super().__init__(bus, path)

            def props(self):
                return {GATT_CHR: {"Service": dbus.ObjectPath(self.service_path), "UUID": self.ch.uuid,
                                   "Flags": dbus.Array(self.ch.flags, signature="s")}}

            @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
            def GetAll(self, interface):
                if interface != GATT_CHR:
                    raise Invalid()
                return self.props()[GATT_CHR]

            @dbus.service.method(GATT_CHR, in_signature="a{sv}", out_signature="ay")
            def ReadValue(self, options):
                value = bytes(self.ch.read_fn()) if self.ch.read_fn else b""
                return ba(value[int(options.get("offset", 0)):])

            @dbus.service.method(GATT_CHR, in_signature="aya{sv}")
            def WriteValue(self, value, options):
                if self.ch.write_fn:
                    try:
                        self.ch.write_fn(bytes(value))
                    except Exception as e:
                        log.warning("write handler failed: %s", e)

            @dbus.service.method(GATT_CHR)
            def StartNotify(self):
                self.notifying = True
                me.subscribers += 1

            @dbus.service.method(GATT_CHR)
            def StopNotify(self):
                self.notifying = False
                me.subscribers = max(0, me.subscribers - 1)

            @dbus.service.signal(PROPS, signature="sa{sv}as")
            def PropertiesChanged(self, interface, changed, invalidated):
                pass

        class Service(dbus.service.Object):
            def __init__(self, path):
                self.path = path
                super().__init__(bus, path)
                self.objs = [Chr(ch, f"{path}/char{i}", path) for i, ch in enumerate(me.chars)]

            def props(self):
                return {"org.bluez.GattService1": {"UUID": me.service_uuid, "Primary": True}}

        class App(dbus.service.Object):
            def __init__(self, service):
                self.service = service
                super().__init__(bus, me.base)

            @dbus.service.method("org.freedesktop.DBus.ObjectManager", out_signature="a{oa{sa{sv}}}")
            def GetManagedObjects(self):
                out = {dbus.ObjectPath(self.service.path): self.service.props()}
                for o in self.service.objs:
                    out[dbus.ObjectPath(o.path)] = o.props()
                return out

        class Advert(dbus.service.Object):
            def __init__(self, path):
                self.path = path
                super().__init__(bus, path)

            @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
            def GetAll(self, interface):
                return {"Type": "peripheral", "ServiceUUIDs": dbus.Array([me.service_uuid], signature="s"),
                        "LocalName": me.name, "Discoverable": True}

            @dbus.service.method("org.bluez.LEAdvertisement1")
            def Release(self):
                pass

        service = Service(f"{self.base}/service0")
        for o in service.objs:
            def push(value, o=o):
                def emit():
                    if o.notifying:
                        o.PropertiesChanged(GATT_CHR, {"Value": ba(value)}, [])
                    return False
                GLib.idle_add(emit)
            o.ch._push = push
        app = App(service)
        advert = Advert(f"{self.base}/advert0")
        adapter = bus.get_object(BLUEZ, self.adapter)
        dbus.Interface(adapter, PROPS).Set("org.bluez.Adapter1", "Powered", dbus.Boolean(True))
        done = {"n": 0}

        def ok(what):
            def cb():
                log.info("Bluetooth %s registered", what)
                done["n"] += 1
                if done["n"] == 2 and self.on_ready:
                    self.on_ready()
            return cb

        def fail(what):
            def cb(e):
                log.warning("Bluetooth %s failed: %s", what, e)
                if self.on_error:
                    self.on_error(f"{what}: {e}")
            return cb

        dbus.Interface(adapter, "org.bluez.GattManager1").RegisterApplication(
            app, {}, reply_handler=ok("service"), error_handler=fail("service"))
        dbus.Interface(adapter, "org.bluez.LEAdvertisingManager1").RegisterAdvertisement(
            advert.path, {}, reply_handler=ok("advertisement"), error_handler=fail("advertisement"))
        GLib.MainLoop().run()
