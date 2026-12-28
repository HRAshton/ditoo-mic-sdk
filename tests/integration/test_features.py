import contextlib
import io
import json
import unittest
from unittest.mock import patch
from ditoo_mic import build_feature, FEATURES
from ditoo_mic.cli import main
from ditoo_mic.device.discovery import paired_devices, spp_channels


class FeatureTests(unittest.TestCase):
    def test_wire_vectors(self):
        vectors = [
            ("scoreboard", (1, 256, 999), 0x72, "01 01 00 01 e7 03"),
            ("countdown", (1, 5, 30), 0x72, "03 01 05 1e"),
            ("stopwatch", ("reset",), 0x72, "00 02"),
            ("noise", ("off",), 0x72, "02 02"),
            ("tool-get", ("countdown",), 0x71, "03"),
            ("game-start", (15,), 0xA0, "01 0f"),
            ("key-up", ("switch",), 0x21, "05"),
            ("sd-track", (256,), 0x11, "00 01"),
            ("sleep-color", (1, 2, 3), 0xAD, "01 02 03"),
            ("power-off-set", (300,), 0xAB, "2c 01"),
            ("weather-now", (-5, "13n"), 0x5F, "fb 11"),
        ]
        for name, args, opcode, expected in vectors:
            with self.subTest(name=name):
                frame, query = build_feature(name, *args)
                self.assertEqual(frame.opcode, opcode)
                self.assertEqual(frame.payload, bytes.fromhex(expected))
                self.assertEqual(query, name == "tool-get")

    def test_validation(self):
        for name, args in [("countdown", (1, 0, 0)), ("game-start", (16,)),
                           ("scoreboard", (1, 1000, 0)), ("weather-now", (0, "invalid"))]:
            with self.assertRaises(ValueError):
                build_feature(name, *args)

    def test_schema(self):
        self.assertEqual(FEATURES["countdown"].schema()["input_schema"]["properties"]["seconds"]["maximum"], 59)

    def test_cli(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--dry-run", "countdown", "1", "5", "30"]), 0)
        self.assertEqual(json.loads(out.getvalue())["status"], "dry-run")

    def test_discovery(self):
        with patch("ditoo_mic.device.discovery.sys.platform", "linux"), patch(
            "ditoo_mic.device.discovery._run", return_value="Device AA:BB:CC:DD:EE:FF DitooMic-Audio\n"
        ):
            self.assertEqual(paired_devices()[0]["name"], "DitooMic-Audio")
        with patch("ditoo_mic.device.discovery.sys.platform", "linux"), patch(
            "ditoo_mic.device.discovery._run", return_value="Service Name: Serial Port\n (0x1101)\n Channel: 3\n"
        ):
            self.assertEqual(spp_channels("AA:BB:CC:DD:EE:FF"), [3])


if __name__ == "__main__":
    unittest.main()
