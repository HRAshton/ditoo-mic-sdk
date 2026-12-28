"""Run explicit, local DitooMic hardware checks. No persistent asset writes.

Read-only by default. --reversible also tests brightness and volume with
readback and restoration. --display sends a temporary image and animation.
Physical appearance and audibility require a human observer.
"""
import argparse
import json
from pathlib import Path
import platform
from datetime import datetime, timezone

from ditoo_mic import Client, PixelFrame, SerialTransport
from ditoo_mic.features import COMMAND_SPECS
from ditoo_mic.features.tools import TOOLS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="Confirmed outgoing SPP port")
    parser.add_argument("--model", default="DitooMic", choices=("DitooMic", "DitooMic5"))
    parser.add_argument("--timeout", type=float, default=3)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--reversible", action="store_true")
    parser.add_argument("--settings", action="store_true",
                        help="Toggle selected readable flags and karaoke mode, then restore")
    parser.add_argument("--display", action="store_true")
    args = parser.parse_args()
    if not 0 < args.timeout <= 30:
        parser.error("timeout must be in (0, 30]")
    results = []

    def record(name, status, **details):
        results.append({"name": name, "status": status, **details})
        print(f"{status}: {name}", flush=True)

    def connect():
        return Client(SerialTransport(args.port, timeout=args.timeout),
                      model=args.model, timeout=args.timeout)

    # Only registry entries explicitly designated as reads are included.
    queries = [(name, ()) for name, spec in COMMAND_SPECS.items()
               if spec.query and not spec.args and not spec.query_when]
    queries += [("tool-get", (tool,)) for tool in TOOLS]
    queries += [("record", ("status",))]
    client = None
    try:
        for name, values in queries:
            label = name + (":" + ",".join(values) if values else "")
            try:
                if client is None:
                    client = connect()
                    client.__enter__()
                data = client.feature(name, *values)
                if not data:
                    record(label, "empty-response")
                    continue
                spec = COMMAND_SPECS[name]
                decoded = spec.decode(data)
                if spec.decoder is not None and decoded is None:
                    raise ValueError("response does not match the expected schema")
                record(label, "response", bytes=len(data),
                       decoded=decoded is not None)
            except (OSError, ValueError) as exc:
                record(label, "error", error=f"{type(exc).__name__}: {exc}")
                if client is not None:
                    client.__exit__(None, None, None)
                client = None
    finally:
        if client is not None:
            client.__exit__(None, None, None)

    for name, read in (("sd-list", lambda d: d.list_sd(limit=1)),
                       ("celebration-list", lambda d: d.list_celebrations())):
        try:
            with connect() as device:
                data = read(device)
                count = data["count"] if isinstance(data, dict) else len(data)
                record(name, "response", count=count)
        except (OSError, ValueError) as exc:
            record(name, "error", error=f"{type(exc).__name__}: {exc}")

    def roundtrip(label, get, set_value, alternate):
        try:
            with connect() as device:
                original = get(device)
                if type(original) is not int or not 0 <= original <= 100:
                    raise ValueError("unsafe original value")
                target = alternate if original != alternate else alternate + 1
                try:
                    set_value(device, target)
                    actual = get(device)
                    record(label, "readback-match" if actual == target else "mismatch",
                           original=original, requested=target, actual=actual)
                finally:
                    # A failed request desynchronizes the session. Reconnect
                    # before attempting restoration, without retrying the test write.
                    device.__exit__(None, None, None)
                    with connect() as restore:
                        set_value(restore, original)
                        actual = get(restore)
                        record(label + ":restore",
                               "readback-match" if actual == original else "mismatch",
                               expected=original, actual=actual)
        except (OSError, ValueError) as exc:
            record(label + ":error", "error", error=f"{type(exc).__name__}: {exc}")

    if args.reversible:
        roundtrip("brightness", lambda d: d.get_display_status()["brightness"],
                  lambda d, v: d.set_brightness(v), 40)
        roundtrip("volume", lambda d: d.get_volume(),
                  lambda d, v: d.set_volume(v), 1)
    else:
        record("brightness/volume writes", "skipped")

    if args.settings:
        for getter, setter in (("clock-format-get", "clock-format-set"),
                               ("temperature-unit-get", "temperature-unit"),
                               ("save-volume-get", "save-volume-set")):
            try:
                with connect() as device:
                    raw = device.feature(getter)
                    if len(raw) != 1 or raw[0] not in (0, 1):
                        raise ValueError("cannot safely restore this flag")
                    original = raw[0]
                    try:
                        device.feature(setter, 1 - original)
                        actual = device.feature(getter)
                        record(setter, "readback-match" if actual == bytes([1 - original])
                               else "mismatch")
                    finally:
                        device.__exit__(None, None, None)
                        with connect() as restore:
                            restore.feature(setter, original)
                            actual = restore.feature(getter)
                            record(setter + ":restore",
                                   "readback-match" if actual == bytes([original]) else "mismatch")
            except (OSError, ValueError) as exc:
                record(setter, "error", error=f"{type(exc).__name__}: {exc}")
        try:
            from dataclasses import replace
            from ditoo_mic import VoiceMode
            with connect() as device:
                original = device.get_karaoke()
                if original.streaming:
                    raise ValueError("streaming is enabled; refusing karaoke test")
                target = replace(original, mode=VoiceMode.ROBOT if original.mode != VoiceMode.ROBOT
                                 else VoiceMode.ORIGINAL)
                try:
                    device.set_karaoke(target)
                    record("karaoke-set", "readback-match" if device.get_karaoke() == target
                           else "mismatch")
                finally:
                    device.__exit__(None, None, None)
                    with connect() as restore:
                        restore.set_karaoke(original)
                        record("karaoke-set:restore",
                               "readback-match" if restore.get_karaoke() == original else "mismatch")
        except (OSError, ValueError) as exc:
            record("karaoke-set", "error", error=f"{type(exc).__name__}: {exc}")

    if args.display:
        try:
            with connect() as device:
                status = device.get_display_status()
                if status["mode"] != 0:
                    record("temporary display", "skipped", reason="initial mode is not clock")
                else:
                    try:
                        device.show_image(PixelFrame.solid((255, 0, 0)))
                        record("image", "sent-visual-check-needed")
                        device.show_animation([PixelFrame.solid((255, 0, 0), 500),
                                               PixelFrame.solid((0, 0, 255), 500)])
                        record("animation", "sent-visual-check-needed")
                    finally:
                        device.show_clock()
                        mode = device.get_display_status()["mode"]
                        record("clock restore", "readback-match" if mode == 0 else "mismatch",
                               mode=mode)
        except (OSError, ValueError) as exc:
            record("temporary display", "error", error=f"{type(exc).__name__}: {exc}")
    else:
        record("temporary display", "skipped")
    record("persistent assets, schedules, recording and streaming", "skipped",
           reason="May overwrite stored data or capture private audio")
    report = {"time_utc": datetime.now(timezone.utc).isoformat(),
              "platform": platform.platform(), "model_assumed": args.model,
              "results": results}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 1 if any(r["status"] in ("error", "mismatch", "empty-response") for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
