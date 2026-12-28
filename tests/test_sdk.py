import contextlib
import io
import json
import unittest
from datetime import datetime
from ditoo_mic import Client, Frame, KaraokeConfig, VoiceMode, encode, decode, ProtocolError
from ditoo_mic.commands import Command, clock, extended, record, RecordAction
from ditoo_mic.protocol import FrameReader
from ditoo_mic.cli import main


class FakeTransport:
    def __init__(self, chunks):
        self.chunks = iter(chunks)
        self.sent = []
        self.closed = False

    def connect(self):
        pass

    def send(self, data):
        self.sent.append(data)

    def recv(self, size):
        return next(self.chunks, b"")

    def close(self):
        self.closed = True


class ProtocolTests(unittest.TestCase):
    def test_mic_query(self):
        self.assertEqual(extended(0x20).encode(), bytes.fromhex("01 05 00 bd 20 00 e2 00 02"))

    def test_no_escaping(self):
        frame = Frame(0xBD, bytes([1, 2, 3]))
        self.assertEqual(decode(frame.encode()), frame)

    def test_checksum(self):
        data = bytearray(encode(8, b"\x05"))
        data[-3] ^= 1
        with self.assertRaises(ProtocolError):
            decode(data)

    def test_fragmented_and_coalesced(self):
        a, b = Frame(4, b"abc"), Frame(4, b"def")
        reader = FrameReader()
        self.assertEqual(reader.feed(a.encode()[:3]), [])
        self.assertEqual(reader.feed(a.encode()[3:] + b.encode()), [a, b])

    def test_karaoke(self):
        cfg = KaraokeConfig(True, False, True, VoiceMode.ROBOT)
        self.assertEqual(cfg.frame().payload, bytes.fromhex("1e 01 01 00 01 07") + bytes(8))
        self.assertEqual(KaraokeConfig.from_response(bytes([1, 0, 1, 7])), cfg)
        with self.assertRaises(ValueError):
            KaraokeConfig(False, False, False, VoiceMode.EDM_C).frame("DitooMic5")

    def test_time(self):
        self.assertEqual(clock(datetime(2026, 12, 28, 3, 4, 5)).payload,
                         bytes([26, 20, 12, 28, 3, 4, 5, 1]))

    def test_record_actions(self):
        for action in RecordAction:
            self.assertEqual(record(action).payload, bytes([0x1D, action]))

    def test_ack_and_close(self):
        response = encode(4, bytes.fromhex("bd 55 20 01"))
        t = FakeTransport([response[:2], response[2:]])
        with Client(t) as client:
            self.assertEqual(client.get_mic_status(), b"\x01")
        self.assertEqual(t.sent, [extended(0x20).encode()])
        self.assertTrue(t.closed)

    def test_cli_dry_run(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(main(["--dry-run", "mic-status"]), 0)
        self.assertEqual(json.loads(stream.getvalue())["status"], "dry-run")

    def test_cli_error(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(main(["--dry-run", "brightness", "101"]), 2)
        self.assertFalse(json.loads(stream.getvalue())["ok"])


if __name__ == "__main__":
    unittest.main()
