"""Stable JSON CLI with offline packet previews."""
import argparse
import json
import os
import sys
from datetime import datetime
from .client import Client
from .commands import Command, KaraokeConfig, RecordAction, VoiceMode, clock, extended, level, record
from .protocol import Frame, ProtocolError
from .transport import RFCOMMTransport

COMMANDS = {
    "capabilities": {"description": "List implemented CLI commands", "effect": "offline"},
    "mic-status": {"description": "Query wireless mic status (raw bytes)", "effect": "read"},
    "karaoke-get": {"description": "Query voice configuration (raw bytes)", "effect": "read"},
    "karaoke-set": {"description": "Set all karaoke fields", "effect": "write",
                    "options": {"--streaming": [0, 1], "--original": [0, 1],
                                "--lower-background": [0, 1], "--mode": list(range(9))}},
    "record": {"description": "Recording/playback control; microSD required",
               "effect": "depends on action", "actions": [x.name.lower().replace("_", "-") for x in RecordAction]},
    "volume-get": {"description": "Read volume", "effect": "read"},
    "volume-set": {"description": "Set volume", "effect": "write", "range": [0, 100]},
    "brightness": {"description": "Set brightness", "effect": "write", "range": [0, 100]},
    "display-status": {"description": "Read display mode (raw bytes)", "effect": "read"},
    "playback-get": {"description": "Read playback state (raw bytes)", "effect": "read"},
    "playback-set": {"description": "Set playback state", "effect": "write", "states": [0, 1]},
    "time-set": {"description": "Set device wall clock (ISO 8601)", "effect": "write"},
}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def parser():
    p = Parser(prog="ditoo")
    p.add_argument("--address", default=os.getenv("DITOO_ADDRESS"))
    p.add_argument("--channel", type=int, default=1)
    p.add_argument("--timeout", type=float, default=5)
    p.add_argument("--model", choices=["DitooMic", "DitooMic5"], default="DitooMic")
    p.add_argument("--dry-run", action="store_true", help="encode only; no Bluetooth")
    sub = p.add_subparsers(dest="command", required=True)
    for name, metadata in COMMANDS.items():
        s = sub.add_parser(name, help=metadata["description"])
        if name == "karaoke-set":
            for flag in ("streaming", "original", "lower-background"):
                s.add_argument("--" + flag, type=int, choices=[0, 1], required=True)
            s.add_argument("--mode", type=int, choices=range(9), required=True)
        elif name == "record":
            s.add_argument("action", choices=metadata["actions"])
        elif name in ("volume-set", "brightness"):
            s.add_argument("value", type=int)
        elif name == "playback-set":
            s.add_argument("state", type=int, choices=[0, 1])
        elif name == "time-set":
            s.add_argument("when", help="ISO 8601 local wall-clock datetime")
    return p


def build(a):
    name = a.command
    queries = {"mic-status": extended(0x20), "karaoke-get": extended(0x1E),
               "volume-get": Frame(Command.GET_VOLUME),
               "display-status": Frame(Command.GET_DISPLAY_MODE),
               "playback-get": Frame(Command.GET_PLAYBACK)}
    if name in queries:
        return queries[name], True
    if name == "karaoke-set":
        return KaraokeConfig(bool(a.streaming), bool(a.original),
                             bool(a.lower_background), VoiceMode(a.mode)).frame(a.model), False
    if name == "record":
        action = RecordAction[a.action.upper().replace("-", "_")]
        return record(action), action == RecordAction.STATUS
    if name in ("volume-set", "brightness"):
        return level(Command.SET_VOLUME if name == "volume-set" else Command.BRIGHTNESS, a.value), False
    if name == "playback-set":
        return Frame(Command.SET_PLAYBACK, bytes([a.state])), False
    if name == "time-set":
        return clock(datetime.fromisoformat(a.when)), False
    raise ValueError("unknown command")


def emit(value):
    print(json.dumps(value, sort_keys=True))


def main(argv=None):
    try:
        a = parser().parse_args(argv)
        if a.command == "capabilities":
            emit({"ok": True, "schema_version": 1, "hardware_verified": False, "commands": COMMANDS})
            return 0
        frame, query = build(a)
        out = {"ok": True, "command": a.command, "packet_hex": frame.encode().hex(" ")}
        if a.dry_run:
            emit({**out, "status": "dry-run"})
            return 0
        if not a.address:
            raise ValueError("--address or DITOO_ADDRESS required unless --dry-run")
        with Client(RFCOMMTransport(a.address, a.channel, a.timeout), model=a.model, timeout=a.timeout) as client:
            if query:
                data = client.request(frame)
                out.update(status="response", response_hex=data.hex(" "))
            else:
                client.send(frame)
                out.update(status="sent", acknowledged=False)
        emit(out)
        return 0
    except ValueError as exc:
        emit({"ok": False, "error": str(exc), "type": type(exc).__name__})
        return 4 if isinstance(exc, ProtocolError) else 2
    except OSError as exc:
        emit({"ok": False, "error": str(exc), "type": type(exc).__name__})
        return 3


if __name__ == "__main__":
    sys.exit(main())
