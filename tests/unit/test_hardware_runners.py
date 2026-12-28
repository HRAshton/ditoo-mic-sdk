import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import hardware_e2e, transient_hardware_e2e


class EmptyQueryDevice:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def feature(self, *args):
        return b""

    def list_sd(self, **kwargs):
        return []

    def list_celebrations(self):
        return []


class FailingTransientDevice(EmptyQueryDevice):
    def __init__(self, failure):
        self.failure = failure

    def feature(self, name, *args):
        if name == "slot-select" and self.failure != "select":
            return b""
        raise OSError("device request failed")

    def get_display_settings(self):
        raise OSError("settings unavailable")

    def execute(self, name):
        raise RuntimeError("readback failed")


class HardwareRunnerTests(unittest.TestCase):
    def test_empty_query_response_fails_run_and_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.json"
            argv = ["hardware_e2e", "--port", "fake", "--report", str(report)]
            with patch("sys.argv", argv), patch.object(hardware_e2e, "COMMAND_SPECS", {}), \
                 patch.object(hardware_e2e, "TOOLS", ()), \
                 patch.object(hardware_e2e, "SerialTransport"), \
                 patch.object(hardware_e2e, "Client", return_value=EmptyQueryDevice()):
                self.assertEqual(hardware_e2e.main(), 1)
            results = json.loads(report.read_text(encoding="utf-8"))["results"]
            self.assertIn({"name": "record:status", "status": "empty-response"}, results)

    def test_slot_restoration_failures_preserve_report(self):
        for failure in ("connect", "select", "readback"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                report = Path(directory) / "report.json"
                argv = ["transient", "--port", "fake", "--allow-writes", "--restore-slot", "0",
                        "--report", str(report)]
                device = FailingTransientDevice(failure)
                connections = [device] * 4 + ([OSError("reconnect failed")] if failure == "connect" else [device])
                with patch("sys.argv", argv), patch.object(transient_hardware_e2e, "SerialTransport"), \
                     patch.object(transient_hardware_e2e, "Client", side_effect=connections), \
                     patch.object(transient_hardware_e2e, "sleep"):
                    self.assertEqual(transient_hardware_e2e.main(), 1)
                results = json.loads(report.read_text(encoding="utf-8"))
                self.assertTrue(any(r["name"] == "scoreboard" for r in results))
                self.assertTrue(any(r["name"] == "slot selection:restore" and r["status"] == "error"
                                    for r in results))


if __name__ == "__main__":
    unittest.main()
