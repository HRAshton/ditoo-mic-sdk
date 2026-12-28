"""Opt-in readback tests for reversible settings and disabled schedule records."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from time import sleep

from ditoo_mic import Client, SerialTransport
from ditoo_mic.features.sleep import sleep_payload


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", required=True)
    p.add_argument("--allow-writes", action="store_true")
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    if not args.allow_writes:
        p.error("--allow-writes is required")
    results = []

    def connect():
        return Client(SerialTransport(args.port, 4), timeout=4)

    def run(name, callback):
        try:
            callback()
        except (OSError, ValueError, KeyError, IndexError) as exc:
            results.append({"name": name, "status": "error", "error": str(exc)})

    def roundtrip(name, read, write, original, target):
        # Use a fresh connection for restoration after any protocol failure.
        try:
            with connect() as d:
                write(d, target)
                sleep(.3)
                actual = read(d)
                results.append({"name": name, "status": "match" if actual == target else "mismatch"})
        finally:
            with connect() as d:
                write(d, original)
                sleep(.3)
                actual = read(d)
                results.append({"name": name + ":restore",
                                "status": "match" if actual == original else "mismatch"})

    def flag(getter, setter, maximum):
        with connect() as d:
            raw = d.feature(getter)
        if len(raw) != 1 or raw[0] > maximum:
            raise ValueError("unexpected flag response")
        original = raw[0]
        target = (1 - original) if maximum == 1 else (original - 1 if original else 1)
        roundtrip(setter, lambda d: d.feature(getter)[0],
                  lambda d, v: d.feature(setter, v), original, target)

    for getter, setter, maximum in (
        ("energy-get", "energy-set", 1),
        ("startup-voice-volume-get", "startup-voice-volume-set", 100),
        ("sound-control-get", "sound-control-set", 1),
    ):
        run(setter, lambda g=getter, s=setter, m=maximum: flag(g, s, m))

    def alarm():
        with connect() as d:
            raw = d.get_alarm()
        from ditoo_mic import decode_alarms
        records = decode_alarms(raw)
        for item in records:
            i = item.index
            if not item.enabled and item.frame().payload == raw[i*10:i*10+10]:
                target = replace(item, minute=(item.minute + 1) % 60)
                roundtrip("disabled alarm", lambda d: d.get_alarms()[i],
                          lambda d, v: d.set_alarm(v), item, target)
                return
        raise ValueError("no disabled alarm with exact wire roundtrip")
    run("disabled alarm", alarm)

    def power():
        with connect() as d:
            raw = d.feature("power-schedule-get")
        from ditoo_mic.features.power import decode_power
        for item in decode_power(raw):
            i = item["index"]
            values = [i, int(item["enabled"]), item["mode"], item["hour"], item["minute"],
                      item["week_mask"], item["red"], item["green"], item["blue"]]
            if not item["enabled"] and bytes(values[1:]) == raw[i*8:i*8+8]:
                target = {**item, "minute": (item["minute"] + 1) % 60}
                def write(d, v):
                    d.feature("power-schedule-set", v["index"], int(v["enabled"]), v["mode"],
                              v["hour"], v["minute"], v["week_mask"], v["red"], v["green"], v["blue"])
                roundtrip("disabled power schedule", lambda d: d.get_power_schedules()[i],
                          write, item, target)
                return
        raise ValueError("no disabled power schedule with exact wire roundtrip")
    run("disabled power schedule", power)

    def sleep_scene():
        with connect() as d:
            raw = d.feature("sleep-scene-get")
            scene = d.get_sleep_scene()
        keys = ("mode", "enabled", "frequency_tenths", "volume", "red", "green", "blue", "light")
        values = [int(scene[k]) for k in keys]
        if scene["enabled"] or sleep_payload(*values) != raw[1:]:
            raise ValueError("sleep scene is active or cannot be exactly restored")
        original = {k: scene[k] for k in keys}
        target = {**original, "light": 49 if original["light"] == 50 else 50}
        roundtrip("disabled sleep scene",
                  lambda d: read_scene(d, keys),
                  lambda d, v: d.feature("sleep-scene", *(int(v[k]) for k in keys)),
                  original, target)
    def read_scene(d, keys):
        scene = d.get_sleep_scene()
        return {k: scene[k] for k in keys}
    run("disabled sleep scene", sleep_scene)

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    return int(any(r["status"] != "match" for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
