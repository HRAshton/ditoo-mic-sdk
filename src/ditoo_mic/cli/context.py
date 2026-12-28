"""Resolve a target and choose direct or daemon-backed execution."""
from ..device.registry import Registry
from ..daemon.client import RemoteClient
from ..client import Client

def selection(a, device=None):
    targets = [x for x in (device, a.selector, a.port, a.address) if x]
    if len(targets) > 1:
        raise ValueError("choose exactly one device selector")
    return {"selector": targets[0] if targets else None, "model": a.model,
            "channel": a.channel, "timeout": a.timeout}


def session(a):
    options = selection(a)
    if a.no_server:
        d = Registry().resolve(options["selector"], options["model"], options["channel"])
        return Client(d.transport(a.timeout), model=d.model, timeout=a.timeout)
    return RemoteClient(**options)
