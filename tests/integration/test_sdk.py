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
        self.assertEqual(cfg.frame().payload, bytes.fromhex("1e 01 00 01 01 07") + bytes(8))
        self.assertEqual(KaraokeConfig.from_response(bytes([0, 1, 1, 7])), cfg)
        with self.assertRaises(ValueError):
            KaraokeConfig(False, False, False, VoiceMode.EDM_C).frame("DitooMic5")

    def test_karaoke_wire_flag_order(self):
        for streaming in (False, True):
            for original in (False, True):
                for lower in (False, True):
                    config = KaraokeConfig(streaming, original, lower, VoiceMode.ROBOT)
                    wire = bytes([original, lower, streaming, 7])
                    self.assertEqual(config.frame().payload, bytes([0x1E, 1]) + wire + bytes(8))
                    self.assertEqual(KaraokeConfig.from_response(wire), config)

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

    def test_direct_write_read_barrier(self):
        config = KaraokeConfig(True, False, True, VoiceMode.ROBOT)
        stale = encode(4, bytes.fromhex("bd 55 1e 00 00 00 06"))
        barrier = encode(4, bytes([0x46, 0x55]) + bytes(7))
        fresh = encode(4, bytes.fromhex("bd 55 1e 00 01 01 07"))
        t = FakeTransport([stale[:4], stale[4:] + barrier, fresh])
        with Client(t) as client:
            client.set_karaoke(config)
            self.assertEqual(client.get_karaoke(), config)
        self.assertEqual(t.sent, [config.frame().encode(), Frame(0x46).encode(),
                                  extended(0x1e).encode()])

    def test_barrier_avoids_dirty_opcode(self):
        t = FakeTransport([encode(4, bytes([9,85,50])), encode(4, bytes([0x46,85])+bytes(7))])
        with Client(t) as client:
            client.send(Frame(0x46))
            client.get_display_status()
        self.assertEqual(t.sent, [Frame(0x46).encode(), Frame(9).encode(), Frame(0x46).encode()])

    def test_failed_barrier_requires_reconnect(self):
        t = FakeTransport([])
        with Client(t) as client:
            client.set_volume(20)
            with self.assertRaises(OSError):
                client.get_volume()
            with self.assertRaises(ProtocolError):
                client.set_volume(30)
        self.assertEqual(len(t.sent), 2)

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
