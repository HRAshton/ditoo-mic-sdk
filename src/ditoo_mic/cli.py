"""Stable JSON CLI with offline packet previews."""
import argparse
import json
import os
import sys
from pathlib import Path
from time import monotonic, sleep
from .devices import Registry
from .server import RemoteClient, ensure_server, rpc, serve, ServerUnavailable
from .diagnostics import doctor, offline_test, hardware_test
from .radio import validate_url
from .features import FEATURES, build_feature
from .discovery import paired_devices, spp_channels
from datetime import datetime
from dataclasses import asdict
from .alarms import decode_alarms
from .settings import display_settings, decode_power, decode_sleep
from .assets import planner_asset, indexed_asset, boot_asset
from .led import led_font_packets
from .display import encode_slot_animation, MAX_SLOT_BYTES
from .client import Client
from .commands import Command, KaraokeConfig, RecordAction, VoiceMode, clock, extended, level, record
from .protocol import Frame, ProtocolError
from .transport import RFCOMMTransport, SerialTransport, serial_ports
from .display import load_image, image_packet, animation_packets, design_mode, clock_mode, slot_upload_packets, PixelFrame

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
    "led-font-text": {"description":"Experimental LED text and caller-supplied font upload","effect":"write"},
    "display-settings": {"description":"Read full display configuration","effect":"read"},
    "celebration-list": {"description":"Read all ten celebration slots","effect":"read"},
    "animation-save": {"description":"Experimental persistent animation transfer","effect":"write"},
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
    "slot-preview": {"description": "Preview APK 0x8C envelope for vendor-encoded blob", "effect": "offline"},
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
            s.add_argument("--experimental",action="store_true",help="explicit unverified live transfer opt-in")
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


def build(a):
    name = a.command
    if name in FEATURES:
        return build_feature(name, *(getattr(a, arg.name) for arg in FEATURES[name].args))
    queries = {"display-settings": Frame(Command.GET_DISPLAY_MODE), "alarm-get": Frame(0x42), "power-off-get": Frame(0xAC),
               "sleep-get": Frame(0x79, bytes([255])), "mic-status": extended(0x20), "karaoke-get": extended(0x1E),
               "volume-get": Frame(Command.GET_VOLUME),
               "display-status": Frame(Command.GET_DISPLAY_MODE),
               "playback-get": Frame(Command.GET_PLAYBACK)}
    if name in queries:
        return queries[name], True
    if name == "clock":
        return clock_mode(), False
    if name == "karaoke-set":
        return KaraokeConfig(bool(a.streaming), bool(a.original),
                             bool(a.lower_background), VoiceMode(a.mode)).frame(a.model or "DitooMic"), False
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


def manage(a):
    name = a.command
    if name == "version":
        from importlib.metadata import version
        return {"version": version("ditoo-mic-sdk")}
    if name in ("doctor", "test"):
        if name == "test" and a.interactive and (not a.hardware or not sys.stdin.isatty()):
            raise ValueError("--interactive requires --hardware and a terminal")
        result = doctor() if name == "doctor" else {"checks": offline_test()}
        if a.hardware:
            if a.dry_run:
                raise ValueError("hardware tests are incompatible with --dry-run")
            with session(a) as client:
                if name == "doctor":
                    result["device"] = client.get_display_status()
                    result["hardware_tested"] = True
                else:
                    result["checks"] += hardware_test(client, a.feature, a.interactive)
        return result
    if name == "radio":
        if a.action == "play":
            validate_url(a.url)
        elif a.url is not None:
            raise ValueError("URL only accepted for radio play")
        if a.dry_run:
            return {"status": "dry-run", "action": a.action, "routing": "host audio", "fm": False}
    elif a.dry_run:
        raise ValueError("server management does not support --dry-run")
    if a.no_server:
        raise ValueError("this command needs the local server")
    if name == "kill-server":
        try:
            return rpc("shutdown")
        except ServerUnavailable:
            return {"status": "not-running"}
    ensure_server()
    if name == "start-server":
        return rpc("ping")
    if name == "devices":
        return {"devices": rpc("devices")}
    if name == "logcat":
        return {"events": rpc("logs")}
    if name == "radio":
        return rpc("radio-" + a.action, url=a.url)
    options = selection(a, getattr(a, "device", None))
    if name == "alias":
        return rpc("alias", alias=a.alias_name, **options)
    if name == "get-state":
        return rpc("state", **options)
    if name == "wait-for-device":
        if not 0 < a.wait <= 300:
            raise ValueError("--wait must be 1..300 seconds")
        deadline = monotonic() + a.wait
        while True:
            try:
                return rpc("probe", **{**options, "timeout": min(a.timeout, max(.1, deadline - monotonic()))})
            except OSError:
                if monotonic() >= deadline:
                    raise TimeoutError("no responding device before deadline")
                sleep(min(.5, max(0, deadline - monotonic())))
    return rpc(name, **options)


def main(argv=None):
    if (sys.argv[1:] if argv is None else argv) == ["--serve-internal"]:
        serve()
        return 0
    try:
        a = parser().parse_args(argv)
        if a.command in MANAGEMENT:
            result = manage(a)
            failed = any(c["status"] == "fail" for c in result.get("checks", []))
            emit({"ok": not failed, **result})
            return 4 if failed else 0
        if a.command == "capabilities":
            emit({"ok": True, "schema_version": 1, "hardware_verified": False, "commands": COMMANDS})
            return 0
        if a.command == "discover":
            emit({"ok": True, "devices": paired_devices()})
            return 0
        if a.command == "sdp":
            if a.dry_run:
                raise ValueError("SDP queries the OS/device; dry-run unavailable")
            emit({"ok": True, "channels": spp_channels(a.device_address)})
            return 0
        if a.command == "ports":
            emit({"ok": True, "ports": serial_ports()})
            return 0
        if a.command == "celebration-list":
            if a.dry_run:
                emit({"ok":True,"status":"dry-run","packet_hex":Frame(0x53).encode().hex(" ")})
                return 0
            with session(a) as client:
                records=client.list_celebrations()
            emit({"ok":True,"records":records})
            return 0
        if a.command == "sd-list":
            if a.dry_run:
                emit({"ok": True, "status": "dry-run", "packet_hex": Frame(0x7D).encode().hex(" "),
                      "note": "live count determines requested SD range"})
                return 0
            if not 0 <= a.start <= 65535 or not 1 <= a.limit <= 128:
                raise ValueError("SD start must be 0..65535 and limit 1..128")
            with session(a) as client:
                data = client.list_sd(a.start, a.limit)
            emit({"ok": True, **data})
            return 0
        if a.command in ("animation-save","asset-set","planner-set","boot-asset"):
            if not a.dry_run and not a.experimental:
                raise ValueError("live native asset transfers require --experimental")
            path=Path(a.path)
            if a.encoded:
                if not 1 <= path.stat().st_size <= MAX_SLOT_BYTES:
                    raise ValueError("encoded asset outside SDK size limit")
                encoded=path.read_bytes()
            else:
                encoded=encode_slot_animation(load_image(path,resize=a.resize,max_frames=10000))
            if a.command == "animation-save":
                if not 0 <= a.slot <= 254:
                    raise ValueError("slot index must fit 0..254")
                packets=slot_upload_packets(encoded,a.slot)
            elif a.command == "asset-set":
                packets=indexed_asset(a.kind,a.index,encoded)
            elif a.command == "boot-asset":
                packets=boot_asset(bool(a.enabled),encoded)
            else:
                packets=planner_asset(encoded,count=a.count,index=a.index,start_hour=a.start_hour,
                         start_minute=a.start_minute,end_hour=a.end_hour,end_minute=a.end_minute,
                         voice=bool(a.voice),play_mode=a.play_mode,week_mask=a.week_mask)
            if a.dry_run:
                emit({"ok":True,"status":"dry-run","experimental":True,"encoded_bytes":len(encoded),
                      "packets_hex":[p.encode().hex(" ") for p in packets]})
                return 0
            with session(a) as client:
                result=(client.save_encoded_animation(encoded,a.slot,allow_experimental=True)
                        if a.command=="animation-save" else client.send_assets(packets,allow_experimental=True))
            emit({"ok":True,**result,"experimental":True})
            return 0
        if a.command == "led-font-text":
            if not a.dry_run and not a.experimental:
                raise ValueError("live font upload requires --experimental")
            raw=json.loads(Path(a.glyphs).read_text(encoding="utf-8"))
            if not isinstance(raw,dict):
                raise ValueError("glyphs must be a JSON object")
            glyphs={int(k):bytes.fromhex(v) for k,v in raw.items()}
            packets=led_font_packets(a.text,glyphs,a.speed)
            if a.dry_run:
                emit({"ok":True,"status":"dry-run","packets_hex":[p.encode().hex(" ") for p in packets]})
                return 0
            with session(a) as client:
                result=client.send_assets(packets,allow_experimental=True)
            emit({"ok":True,**result,"experimental":True})
            return 0
        if a.command == "slot-preview":
            path = Path(a.path)
            if path.stat().st_size > 256 * 65536:
                raise ValueError("encoded blob too large")
            packets = slot_upload_packets(path.read_bytes(), a.slot)
            emit({"ok": True, "status": "dry-run", "packet_hex": [p.encode().hex(" ") for p in packets]})
            return 0
        if a.command in ("image", "animation", "solid"):
            if a.command == "solid":
                rgb = tuple(bytes.fromhex(a.rgb))
                packets = [image_packet(PixelFrame.solid(rgb))]
            else:
                frames = load_image(a.path, resize=a.resize)
                packets = [image_packet(frames[0])] if a.command == "image" else animation_packets(frames)
            out = {"ok": True, "command": a.command,
                   "packets_hex": [p.encode().hex(" ") for p in [design_mode(), *packets]]}
            if a.dry_run:
                emit({**out, "status": "dry-run"})
                return 0
            with session(a) as client:
                client.show_packets(packets)
            emit({**out, "status": "sent", "acknowledged": False})
            return 0
        frame, query = build(a)
        out = {"ok": True, "command": a.command, "packet_hex": frame.encode().hex(" ")}
        if a.dry_run:
            emit({**out, "status": "dry-run"})
            return 0
        with session(a) as client:
            if query:
                data = client.request(frame)
                out.update(status="response", response_hex=data.hex(" "))
                if a.command == "display-status" and len(data) >= 7:
                    out["data"] = {"mode": data[0], "brightness": data[6]}
                elif a.command == "karaoke-get":
                    out["data"] = asdict(KaraokeConfig.from_response(data))
                elif a.command == "mic-status" and data:
                    out["data"] = {"code":data[0],"warning":data[0]==0}
                elif a.command == "record" and data:
                    out["data"] = {"code":data[0],"state":{1:"recording",2:"playing",3:"idle"}.get(data[0],"unknown")}
                elif a.command == "display-settings":
                    out["data"] = display_settings(data)
                elif a.command == "sleep-scene-get":
                    out["data"] = decode_sleep(data)
                elif a.command == "power-schedule-get":
                    out["data"] = decode_power(data)
                elif a.command == "planner-get" and data:
                    out["data"] = {"enabled":bool(data[0])}
                elif a.command == "slot-current" and data:
                    out["data"] = {"slot":data[0]}
                elif a.command == "slot-duration-get" and len(data)>=2:
                    out["data"] = {"duration":int.from_bytes(data[:2],"little")}
                elif a.command == "sd-status" and data:
                    out["data"] = {"present":data[0]==1}
                elif a.command == "volume-get" and data:
                    out["data"] = {"volume": data[0]}
                elif a.command == "alarm-get" and len(data) == 100:
                    out["data"] = [asdict(alarm) for alarm in decode_alarms(data)]
            else:
                if a.command == "karaoke-set":
                    a.model = client.model
                    frame, _ = build(a)
                    out["packet_hex"] = frame.encode().hex(" ")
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
