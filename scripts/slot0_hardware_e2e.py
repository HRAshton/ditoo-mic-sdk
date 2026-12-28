"""Upload the two-frame test heart to slot 0. Overwrites its contents."""
import argparse
import json
from pathlib import Path
from time import sleep
from ditoo_mic import Client, PixelFrame, SerialTransport


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", required=True)
    p.add_argument("--allow-overwrite", action="store_true")
    p.add_argument("--report", required=True, type=Path)
    args = p.parse_args()
    if not args.allow_overwrite:
        p.error("--allow-overwrite is required")
    rows = ["0000000000000000","0000000000000000","0000000000000000",
            "0001100001100000","0011110011110000","0111111111111000",
            "0111111111111000","0111111111111000","0011111111110000",
            "0001111111100000","0000111111000000","0000011110000000",
            "0000001100000000","0000000000000000","0000000000000000",
            "0000000000000000"]
    frames = [PixelFrame(tuple(color if c == "1" else (0, 0, 0)
                               for row in rows for c in row), 500)
              for color in ((255, 35, 70), (120, 10, 40))]
    with Client(SerialTransport(args.port, 4), timeout=4) as device:
        transfer = device.save_animation(frames, 0, allow_experimental=True)
        device.feature("slot-select", 0)
        sleep(1)
        report = {"slot": 0, "transfer": transfer,
                  "display_mode": device.get_display_status()["mode"],
                  "selected_slot": device.execute("slot-current")["slot"],
                  "visual_confirmation": "requires observer",
                  "power_cycle_retention": "untested"}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
