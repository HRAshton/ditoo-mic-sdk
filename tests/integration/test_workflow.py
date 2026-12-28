import contextlib
import io
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock
from ditoo_mic.cli import main
from ditoo_mic.device.models import Device, recognized_model
from ditoo_mic.device.registry import Registry
from ditoo_mic.protocol import Frame
from ditoo_mic.daemon.manager import Manager
from ditoo_mic.daemon.client import RemoteClient
from ditoo_mic.integrations.host_radio import validate_url, Radio
from ditoo_mic.diagnostics import offline_test


class WorkflowTests(unittest.TestCase):
    def registry(self, directory):
        return Registry(Path(directory) / "devices.json")

    def test_single_and_multiple(self):
        with tempfile.TemporaryDirectory() as directory:
            r = self.registry(directory)
            one = Device("COM5")
            with patch("ditoo_mic.device.registry.discovered", return_value=[one]):
                self.assertEqual(r.resolve(), one)
                r.save(one)
                r.alias("desk", one)
                self.assertEqual(r.resolve("desk"), one)
            with patch("ditoo_mic.device.registry.discovered", return_value=[Device("COM6")]):
                with self.assertRaises(ValueError):
                    r.resolve()
            r.forget(one)
            self.assertEqual(r.read(), ({}, {}))

    def test_names(self):
        self.assertEqual(recognized_model("DitooMic5-Audio"), "DitooMic5")
        self.assertIsNone(recognized_model("DitooMic-Light"))
        self.assertIsNone(recognized_model("Standard Serial over Bluetooth link"))

    def test_persistent_session_and_write_barrier(self):
        with tempfile.TemporaryDirectory() as directory:
            r = self.registry(directory)
            factory = MagicMock()
            client = factory.return_value
            client.request.return_value = b"\x2a"
            m = Manager(r, factory=factory)
            target = Device("COM5").to_dict()
            with patch("ditoo_mic.device.models.Device.transport"):
                m.dispatch({"op":"connect", "target":target})
                m.dispatch({"op":"send", "target":target, "frame":Frame(0x74,b"\x32").encode().hex()})
                data = m.dispatch({"op":"request", "target":target, "frame":Frame(0x09).encode().hex()})
                self.assertEqual(data["hex"], "2a")
                factory.assert_called_once()
                self.assertEqual(client.get_display_status.call_count, 1)  # Client owns ACK synchronization
                m.dispatch({"op":"disconnect", "target":target})
                client.__exit__.assert_called_once()

    def test_no_retry_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            factory = MagicMock()
            factory.return_value.send.side_effect = OSError("lost link")
            m = Manager(self.registry(directory), factory=factory)
            with patch("ditoo_mic.device.models.Device.transport"):
                with self.assertRaises(OSError):
                    m.dispatch({"op":"send", "target":Device("COM5").to_dict(),
                                "frame":Frame(0x74,b"\x32").encode().hex()})
            factory.return_value.send.assert_called_once()
            self.assertFalse(m.sessions)

    def test_cli_to_server(self):
        target = Device("COM5").to_dict()
        calls = []
        def fake_rpc(op, **kwargs):
            calls.append(op)
            if op == "open":
                return {"device":target}
            if op == "request":
                return {"hex":"32"}
            raise AssertionError(op)
        out = io.StringIO()
        with patch("ditoo_mic.daemon.rpc.ensure_server"), patch("ditoo_mic.daemon.rpc.rpc", side_effect=fake_rpc), contextlib.redirect_stdout(out):
            self.assertEqual(main(["-s","COM5","volume-get"]), 0)
        self.assertEqual(json.loads(out.getvalue())["data"], {"volume":50})
        self.assertEqual(calls, ["open","request"])

    def test_dry_run_no_server(self):
        out = io.StringIO()
        with patch("ditoo_mic.cli.handlers.session") as session, contextlib.redirect_stdout(out):
            self.assertEqual(main(["--dry-run","brightness","30"]), 0)
            session.assert_not_called()

    def test_radio(self):
        self.assertEqual(validate_url("https://example.org/live"), "https://example.org/live")
        for bad in ("file:///etc/passwd", "--script=x", "https://user:pw@example.org"):
            with self.assertRaises(ValueError):
                validate_url(bad)
        process = MagicMock()
        process.poll.return_value = None
        radio = Radio()
        with patch("ditoo_mic.integrations.host_radio.shutil.which", return_value="mpv"), patch(
                "ditoo_mic.integrations.host_radio.subprocess.Popen", return_value=process) as launch:
            radio.play("https://example.org/live")
            self.assertEqual(launch.call_args.args[0][-2:], ["--","https://example.org/live"])
            radio.stop()
        process.terminate.assert_called_once()

    def test_offline(self):
        self.assertTrue(all(x["status"] == "pass" for x in offline_test()))
