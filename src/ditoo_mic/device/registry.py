import json
import os
from pathlib import Path
import re
import sys
import tempfile
from .discovery import paired_devices, MAC
from .models import Device, recognized_model
from .paths import home
from ..transport import serial_ports

def discovered():
    result = []
    if sys.platform.startswith("linux"):
        for entry in paired_devices():
            model = recognized_model(entry["name"])
            if model:
                result.append(Device(entry["address"], model, name=entry["name"]))
    elif sys.platform == "win32":
        for entry in serial_ports():
            # Generic "Standard Serial over Bluetooth link" is NOT sufficient.
            model = recognized_model(entry["description"])
            if model:
                result.append(Device(entry["port"], model, name=entry["description"]))
    return result


class Registry:
    def __init__(self, path=None):
        self.path = Path(path) if path else home() / "devices.json"

    def read(self):
        if not self.path.exists():
            return {}, {}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        devices = {d.id: d for d in map(lambda v: Device(**v), data["devices"])}
        aliases = data.get("aliases", {})
        return devices, aliases

    def write(self, devices, aliases):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"devices": [d.to_dict() for d in devices.values()], "aliases": aliases}, stream)
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def save(self, device):
        devices, aliases = self.read()
        devices[device.id] = device
        self.write(devices, aliases)

    def alias(self, name, device):
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,31}", name):
            raise ValueError("alias must be 1..32 letters/digits/_/- and start with a letter")
        devices, aliases = self.read()
        if device.id not in devices:
            raise ValueError("connect and register device first")
        if name in aliases and aliases[name] != device.id:
            raise ValueError("alias already assigned")
        aliases[name] = device.id
        self.write(devices, aliases)

    def forget(self, device):
        devices, aliases = self.read()
        devices.pop(device.id, None)
        self.write(devices, {a: d for a, d in aliases.items() if d != device.id})

    def candidates(self):
        saved, aliases = self.read()
        try:
            found = {d.id: d for d in discovered()}
        except OSError:
            if not saved:
                raise
            found = {}
        return {**found, **saved}, aliases

    def resolve(self, selector=None, model=None, channel=None):
        # Explicit MAC/COM can be used even if discovery is unavailable.
        if selector and (re.fullmatch(MAC, selector) or re.fullmatch(r"COM[1-9]\d*", selector, re.I)
                         or selector.startswith("/dev/")):
            saved, _ = self.read()
            key = selector if selector.startswith("/dev/") else selector.upper()
            known = saved.get(key)
            if known is None:
                try:
                    known = next((d for d in discovered() if d.id == key), None)
                except OSError:
                    pass
            known = known or Device(key, model or "DitooMic", channel)
        else:
            candidates, aliases = self.candidates()
            if selector:
                key = aliases.get(selector, selector)
                if key not in candidates:
                    raise ValueError("unknown device/alias; run ditoo devices")
                known = candidates[key]
            else:
                if not candidates:
                    raise OSError("no recognized paired/registered device; pair or run ditoo connect COM5")
                if len(candidates) != 1:
                    raise ValueError(f"{len(candidates)} candidate devices; select with -s")
                known = next(iter(candidates.values()))
        return Device(known.id, model or known.model, channel if channel is not None else known.channel, known.name)
