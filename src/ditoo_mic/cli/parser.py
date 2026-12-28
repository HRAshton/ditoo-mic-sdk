"""Argument parser and stable command metadata."""
import argparse
import os
from ..commands import RecordAction
from ..features import FEATURES, COMMAND_SPECS

MANAGEMENT = {
    "devices": "List paired/registered devices and cached state",
    "connect": "Connect, probe and register a device",
    "disconnect": "Close a cached device connection",
    "reconnect": "Close and reopen a connection",
    "forget": "Remove a registered device and its aliases",
    "alias": "Assign a local alias to a registered device",
    "get-state": "Read cached connection state",
    "wait-for-device": "Wait for a responding device",
    "start-server": "Start local server",
    "kill-server": "Stop local server and close connections",
    "logcat": "Read recent server event metadata",
    "version": "Print SDK version",
    "doctor": "Inspect platform dependencies; optionally probe hardware",
    "test": "Offline or opt-in hardware checks",
    "radio": "Optional host-side internet radio via mpv",
}
COMMANDS = {
    "led-font-text": {"description":"Experimental caller-supplied font upload","effect":"write"},
    "display-settings": {"description":"Read full display configuration","effect":"read"},
    "celebration-list": {"description":"Read all ten celebration slots","effect":"read"},
    "animation-save": {"description":"Transfer animation to a saved slot; overwrites existing content","effect":"write"},
    "asset-set": {"description":"Experimental indexed device asset upload","effect":"write"},
    "planner-set": {"description":"Experimental planner record with asset","effect":"write"},
    "boot-asset": {"description":"Experimental startup/shutdown asset","effect":"write"},
    "sd-list": {"description": "Read a paginated SD track list", "effect": "read"},
    "discover": {"description": "List paired Linux Bluetooth devices", "effect": "offline"},
    "sdp": {"description": "Resolve Linux SPP channels by address", "effect": "read"},
    "ports": {"description": "List OS serial ports", "effect": "offline"},
    "image": {"description": "Show a 16x16 image file", "effect": "write"},
    "animation": {"description": "Play a GIF or other multi-frame image", "effect": "write"},
    "solid": {"description": "Show a solid RGB color", "effect": "write"},
    "clock": {"description": "Return to clock channel", "effect": "write"},
    "slot-preview": {"description": "Preview 0x8C envelope for vendor-encoded blob", "effect": "offline"},
    "alarm-get": {"description": "Read alarm data (raw)", "effect": "read"},
    "power-off-get": {"description": "Read auto-power-off data (raw)", "effect": "read"},
    "sleep-get": {"description": "Read sleep control mode (raw)", "effect": "read"},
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


COMMANDS.update({name: spec.schema() for name, spec in FEATURES.items()})
COMMANDS.update({name: {"description": desc, "effect": "management"} for name, desc in MANAGEMENT.items()})
for name, spec in COMMAND_SPECS.items():
    if name in COMMANDS:
        COMMANDS[name]["evidence"] = spec.evidence
COMMANDS["celebration-list"]["evidence"] = "DitooMic/Windows: ten records read successfully"
COMMANDS["sd-list"]["evidence"] = "DitooMic/Windows: no-card path verified; populated card untested"
COMMANDS["animation-save"]["evidence"] = (
    "DitooMic/Windows: slot 0 blinking heart visually confirmed after "
    "power cycle and reselection"
)
for name in ("image", "animation"):
    COMMANDS[name]["evidence"] = "DitooMic/Windows: sent; visual verification pending"


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def parser():
    p = Parser(prog="ditoo")
    p.add_argument("--address", default=os.getenv("DITOO_ADDRESS"))
    p.add_argument("--port", default=os.getenv("DITOO_PORT"), help="outgoing SPP serial port, e.g. COM5")
    p.add_argument("--channel", type=int)
    p.add_argument("-s", "--serial", dest="selector", help="MAC, COM port or saved alias")
    p.add_argument("--no-server", action="store_true", help="use a direct device connection")
    p.add_argument("--timeout", type=float, default=5)
    p.add_argument("--model", choices=["DitooMic", "DitooMic5"], default=None)
    p.add_argument("--dry-run", action="store_true", help="encode only; no Bluetooth")
    sub = p.add_subparsers(dest="command", required=True)
    for name, metadata in COMMANDS.items():
        s = sub.add_parser(name, help=metadata["description"])
        if name in ("connect", "disconnect", "reconnect", "forget"):
            s.add_argument("device", nargs="?")
        elif name == "alias":
            s.add_argument("alias_name")
            s.add_argument("device")
        elif name == "devices":
            s.add_argument("-l", action="store_true", help="include device details (JSON always detailed)")
        elif name == "wait-for-device":
            s.add_argument("--wait", type=float, default=30)
        elif name in ("doctor", "test"):
            s.add_argument("--hardware", action="store_true")
            if name == "test":
                s.add_argument("--interactive", action="store_true")
                s.add_argument("--feature", choices=["all", "display", "audio", "mic", "tools"], default="all")
        elif name == "radio":
            s.add_argument("action", choices=["play", "stop", "status"])
            s.add_argument("url", nargs="?")
        elif name in FEATURES:
            for arg in FEATURES[name].args:
                s.add_argument(arg.name, type=arg.kind, choices=arg.choices or None)
        elif name in ("animation-save","asset-set","planner-set","boot-asset"):
            s.add_argument("path")
            s.add_argument("--encoded",action="store_true",help="already native-encoded bytes")
            s.add_argument("--resize",action="store_true")
            if name == "animation-save":
                s.add_argument("--allow-overwrite", "--experimental", dest="experimental",
                               action="store_true", help="permit overwriting the selected slot")
            else:
                s.add_argument("--experimental",action="store_true",
                               help="explicit unverified live transfer opt-in")
            if name == "animation-save":
                s.add_argument("--slot",type=int,required=True)
            elif name == "asset-set":
                s.add_argument("--kind",choices=["alarm","notification","celebration","visualizer"],required=True)
                s.add_argument("--index",type=int,required=True)
            elif name == "boot-asset":
                s.add_argument("--enabled",type=int,choices=[0,1],required=True)
            else:
                for key in ("count","index","start-hour","start-minute","end-hour","end-minute","play-mode","week-mask"):
                    s.add_argument("--"+key,type=int,required=True)
                s.add_argument("--voice",type=int,choices=[0,1],required=True)
        elif name == "led-font-text":
            s.add_argument("text")
            s.add_argument("--glyphs",required=True,help="JSON mapping decimal UTF-16 unit to 32-byte hex glyph")
            s.add_argument("--speed",type=int,default=3)
            s.add_argument("--experimental",action="store_true")
        elif name == "sd-list":
            s.add_argument("--start", type=int, default=0)
            s.add_argument("--limit", type=int, default=100)
        elif name == "sdp":
            s.add_argument("device_address")
        elif name in ("image", "animation"):
            s.add_argument("path")
            s.add_argument("--resize", action="store_true")
        elif name == "solid":
            s.add_argument("rgb", help="six hex digits, RRGGBB")
        elif name == "slot-preview":
            s.add_argument("path", help="already vendor-encoded animation blob")
            s.add_argument("--slot", type=int, required=True)
        elif name == "karaoke-set":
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
