"""Persistent device ownership and operation dispatch."""
from collections import deque
from datetime import datetime, timezone
from ..client import Client
from ..device.models import Device
from ..device.registry import Registry
from ..protocol import decode
from ..integrations.host_radio import Radio
from .ipc import check_deadline

class Manager:
    def __init__(self, registry=None, factory=Client):
        self.registry = registry or Registry()
        self.factory = factory
        self.sessions = {}
        self.events = deque(maxlen=200)
        self.radio = Radio()

    def event(self, action, device=None, **details):
        self.events.append({"time": datetime.now(timezone.utc).isoformat(),
                            "action": action, "device": device, **details})

    def close(self, device):
        entry = self.sessions.pop(device, None)
        if entry:
            try:
                entry[1].__exit__(None, None, None)
            finally:
                self.event("disconnect", device)

    def close_all(self):
        for key in list(self.sessions):
            try:
                self.close(key)
            except OSError:
                pass
        self.radio.stop()

    def select(self, p):
        return self.registry.resolve(p.get("selector"), p.get("model"), p.get("channel"))

    def session(self, d, timeout):
        if not 0 < timeout <= 300:
            raise ValueError("invalid timeout")
        entry = self.sessions.get(d.id)
        if entry and (entry[0] != d or entry[2] != timeout):
            self.close(d.id)
            entry = None
        if entry:
            return entry[1]
        client = self.factory(d.transport(timeout), model=d.model, timeout=timeout)
        client.__enter__()
        try:
            client.get_display_status()  # prove firmware responds, not just OS link
        except BaseException:
            client.__exit__(None, None, None)
            raise
        self.sessions[d.id] = (d, client, timeout)
        self.event("connect", d.id)
        return client

    def dispatch(self, p):
        op = p["op"]
        deadline = p.get("deadline")
        if deadline is not None:
            check_deadline(deadline)
        if op == "ping":
            return {"status": "running", "version": 1}
        if op == "logs":
            return list(self.events)
        if op == "devices":
            candidates, aliases = self.registry.candidates()
            candidates.update({k: e[0] for k, e in self.sessions.items()})
            return [{**d.to_dict(), "aliases": [a for a, k in aliases.items() if k == d.id],
                     "state": "connected" if d.id in self.sessions else "offline"}
                    for d in candidates.values()]
        if op == "radio-play":
            return self.radio.play(p["url"])
        if op == "radio-stop":
            return self.radio.stop()
        if op == "radio-status":
            return self.radio.status()
        # Resolved target passed by RemoteClient; selection is stable for a command.
        d = Device(**p["target"]) if "target" in p else self.select(p)
        timeout = float(p.get("timeout", 5))
        if op in ("disconnect", "forget", "reconnect"):
            self.close(d.id)
            if op == "forget":
                self.registry.forget(d)
            if op != "reconnect":
                return {"device": d.id, "status": op}
        if op == "alias":
            self.registry.alias(p["alias"], d)
            return {"device": d.id, "alias": p["alias"]}
        if op == "state":
            return {"device": d.id, "state": "connected" if d.id in self.sessions else "offline"}
        if op in ("open", "connect", "reconnect", "probe"):
            try:
                client = self.session(d, timeout)
                if op == "probe":
                    client.get_display_status()
                if op == "connect":
                    self.registry.save(d)
                return {"device": d.to_dict(), "state": "connected"}
            except (OSError, ValueError):
                self.close(d.id)
                raise
        if op not in ("request", "send", "display", "sd-list", "slot-upload", "asset-upload", "celebration-list"):
            raise ValueError("unknown server operation")
        try:
            client = self.session(d, timeout)
            if deadline is not None:
                check_deadline(deadline)
            if op == "slot-upload":
                result = client.save_encoded_animation(bytes.fromhex(p["encoded"]),p["slot"],
                            allow_experimental=p.get("allow_experimental") is True)
                self.event("slot-upload",d.id,chunks=result["chunks"])
                return result
            if op == "asset-upload":
                result = client.send_assets([decode(bytes.fromhex(h)) for h in p["packets"]],
                            allow_experimental=p.get("allow_experimental") is True)
                self.event("asset-upload",d.id,packets=len(p["packets"]))
                return result
            if op == "celebration-list":
                return client.list_celebrations()
            if op == "sd-list":
                result = client.list_sd(p.get("start", 0), p.get("limit", 100))
                self.event("sd-list", d.id, count=len(result["tracks"]))
                return result
            if op == "display":
                packets = [decode(bytes.fromhex(h)) for h in p["packets"]]
                if len(packets) > 256:
                    raise ValueError("too many display packets")
                client.show_packets(packets, switch=p.get("switch", True))
                self.event("display", d.id, packets=len(packets))
                return {"status": "sent"}
            frame = decode(bytes.fromhex(p["frame"]))
            if op == "request":
                data = client.request(frame)
                self.event("query", d.id, opcode=frame.opcode)
                return {"hex": data.hex()}
            client.send(frame)
            self.event("send", d.id, opcode=frame.opcode)
            return {"status": "sent"}
        except (OSError, ValueError):
            self.close(d.id)
            self.event("error", d.id)
            raise
