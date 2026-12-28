"""CLI operations; simple commands use the shared command registry."""
import json
from pathlib import Path
from ..features import COMMAND_SPECS, build_feature, decode_response
from ..protocol import Frame
from ..device.discovery import paired_devices, spp_channels
from ..transport import serial_ports
from ..features.display import (load_image, image_packet, animation_packets, design_mode, slot_upload_packets, PixelFrame, encode_slot_animation, MAX_SLOT_BYTES)
from ..features.display.assets import planner_asset, indexed_asset, boot_asset
from ..features.lighting import led_font_packets
from .parser import COMMANDS, MANAGEMENT
from .management import manage
from .context import session


def build(a):
    spec = COMMAND_SPECS.get(a.command)
    if spec is None:
        raise ValueError("unknown command")
    return build_feature(a.command, *(getattr(a, arg.name) for arg in spec.args), model=a.model or "DitooMic")

def emit(value):
    print(json.dumps(value, sort_keys=True))


def execute(a):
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
            raise ValueError("animation-save requires --allow-overwrite" if a.command == "animation-save"
                             else "live native asset transfers require --experimental")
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
            emit({"ok":True,"status":"dry-run",**({"experimental":True} if a.command != "animation-save" else {}),
                  "encoded_bytes":len(encoded),
                  "packets_hex":[p.encode().hex(" ") for p in packets]})
            return 0
        with session(a) as client:
            result=(client.save_encoded_animation(encoded,a.slot,allow_experimental=True)
                    if a.command=="animation-save" else client.send_assets(packets,allow_experimental=True))
        emit({"ok":True,**result,**({"experimental":True} if a.command != "animation-save" else {})})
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
            decoded = decode_response(a.command, data)
            if decoded is not None:
                out["data"] = decoded
        else:
            if a.command == "karaoke-set":
                a.model = client.model
                frame, _ = build(a)
                out["packet_hex"] = frame.encode().hex(" ")
            client.send(frame)
            out.update(status="sent", acknowledged=False)
    emit(out)
    return 0
