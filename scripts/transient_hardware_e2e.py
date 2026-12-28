"""Test temporary controls and restore the selected test animation afterward."""
import argparse
import json
from pathlib import Path
from time import sleep
from ditoo_mic import Client, SerialTransport


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", required=True)
    p.add_argument("--allow-writes", action="store_true")
    p.add_argument("--restore-slot", type=int, required=True)
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    if not args.allow_writes or not 0 <= args.restore_slot <= 254:
        p.error("explicit write permission and a valid restore slot are required")
    results = []

    def connect():
        return Client(SerialTransport(args.port, 4), timeout=4)

    def record(name, status):
        results.append({"name": name, "status": status})

    def check(name, fn):
        try:
            fn()
        except (OSError, ValueError, KeyError, IndexError) as exc:
            results.append({"name": name, "status": "error", "error": str(exc)})

    def scoreboard():
        with connect() as d:
            raw = d.feature("tool-get", "scoreboard")
        if len(raw) != 6 or raw[0] != 1 or raw[1] != 0:
            raise ValueError("scoreboard is not in a restorable disabled state")
        red, blue = int.from_bytes(raw[2:4], "little"), int.from_bytes(raw[4:6], "little")
        if max(red, blue) > 999:
            raise ValueError("score outside SDK range")
        try:
            with connect() as d:
                d.feature("scoreboard", 0, (red + 1) % 1000, blue)
                sleep(.4)
                value = d.feature("tool-get", "scoreboard")
                record("scoreboard", "match" if value[2:4] == ((red + 1) % 1000).to_bytes(2,"little") else "mismatch")
        finally:
            with connect() as d:
                d.feature("scoreboard", 0, red, blue)
                sleep(.4)
                record("scoreboard:restore", "match" if d.feature("tool-get", "scoreboard") == raw else "mismatch")

    def noise():
        with connect() as d:
            raw = d.feature("tool-get", "noise")
        if raw != bytes([2, 2]):
            raise ValueError("noise meter is not confirmed off")
        try:
            with connect() as d:
                d.feature("noise", "on")
                sleep(.4)
                value = d.feature("tool-get", "noise")
                record("noise", "match" if value[:2] == bytes([2,1]) else "mismatch")
        finally:
            with connect() as d:
                d.feature("noise", "off")
                sleep(.4)
                record("noise:restore", "match" if d.feature("tool-get", "noise") == raw else "mismatch")

    def game():
        with connect() as d:
            try:
                d.feature("game-start", 1)
                sleep(.5)
                try:
                    d.feature("key-down", "left")
                finally:
                    d.feature("key-up", "left")
                record("game and key", "sent-visual-check-needed")
            finally:
                d.feature("game-stop")

    def clock_and_light():
        with connect() as d:
            state = d.get_display_settings()
        c, l = state["clock"], state["lighting"]
        clock_args = [c["face"], c["red"], c["green"], c["blue"], c["variant"],
                      c["raw_flag"], int(c["humidity"]), int(c["weather"]), int(c["number"])]
        light_args = [l["red"], l["green"], l["blue"], l["brightness"], l["effect"], int(l["enabled"])]
        # Limit this check to settings whose original values fit the setters.
        from ditoo_mic import build_feature
        build_feature("clock-set", *clock_args)
        build_feature("light-set", *light_args)
        try:
            with connect() as d:
                target = clock_args.copy()
                target[2] = (target[2] + 1) % 256
                d.feature("clock-set", *target)
                sleep(.4)
                record("clock settings", "match" if d.get_display_settings()["clock"]["green"] == target[2] else "mismatch")
                d.feature("clock-set", *clock_args)
                sleep(.4)
                record("clock settings:restore", "match" if d.get_display_settings()["clock"] == c else "mismatch")
        finally:
            with connect() as d:
                d.feature("clock-set", *clock_args)
        try:
            with connect() as d:
                target = light_args.copy()
                target[1] = (target[1] + 1) % 256
                d.feature("light-set", *target)
                sleep(.4)
                record("lighting", "match" if d.get_display_settings()["lighting"]["green"] == target[1] else "mismatch")
        finally:
            with connect() as d:
                d.feature("light-set", *light_args)
                sleep(.4)
                record("lighting:restore", "match" if d.get_display_settings()["lighting"] == l else "mismatch")

    try:
        for name, fn in (("scoreboard", scoreboard), ("noise", noise), ("game", game),
                         ("clock and lighting", clock_and_light)):
            check(name, fn)
    finally:
        try:
            with connect() as d:
                d.feature("slot-select", args.restore_slot)
                sleep(.5)
                record("slot selection", "match" if d.execute("slot-current")["slot"] == args.restore_slot else "mismatch")
        except Exception as exc:
            # Restoration is best effort. Preserve earlier results even if the
            # connection, selection, or readback fails unexpectedly.
            results.append({"name": "slot selection:restore", "status": "error",
                            "error": f"{type(exc).__name__}: {exc}"})
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    return int(any(r["status"] in ("error", "mismatch") for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
