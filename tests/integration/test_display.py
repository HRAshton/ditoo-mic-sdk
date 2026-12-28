import contextlib
import io
import json
import unittest
from unittest.mock import patch
from ditoo_mic.features.display import PixelFrame, image_packet, animation_packets, slot_upload_packets
from ditoo_mic.protocol import decode
from ditoo_mic import Client
from ditoo_mic.cli import main
from ditoo_mic.transport import SerialTransport


class DisplayTests(unittest.TestCase):
    def test_quadrants(self):
        colors = [(255,0,0), (0,255,0), (0,0,255), (255,255,255)]
        frame = PixelFrame(tuple(colors[(y//8)*2+x//8] for y in range(16) for x in range(16)))
        wire = image_packet(frame).encode()
        self.assertEqual(len(wire), 94)
        self.assertEqual(wire[:14], bytes.fromhex("01 5a 00 44 00 0a 0a 04 aa 53 00 00 00 00"))
        self.assertEqual(decode(wire).opcode, 0x44)

    def test_chunks(self):
        frames = [PixelFrame.solid((0,0,i), 100+i) for i in range(10)]
        packets = animation_packets(frames)
        blob = b"".join(p.payload[3:] for p in packets)
        self.assertEqual(len(blob), int.from_bytes(packets[0].payload[:2], "little"))
        self.assertEqual([p.payload[2] for p in packets], list(range(len(packets))))
        self.assertEqual(blob[3:5], bytes([100,0]))

    def test_slot_preview(self):
        packets = slot_upload_packets(bytes(300), 2)
        self.assertEqual(packets[0].payload, bytes.fromhex("00 2c 01 00 00 02"))
        self.assertEqual(packets[2].payload[:7], bytes.fromhex("01 2c 01 00 00 01 00"))
        self.assertEqual(packets[-1].payload, bytes([2]))

    def test_cli_solid(self):
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            self.assertEqual(main(["--dry-run", "solid", "ff0000"]), 0)
        self.assertEqual(len(json.loads(s.getvalue())["packets_hex"]), 2)

    def test_serial(self):
        t = SerialTransport("COM5")
        with patch.dict("sys.modules", {"serial": __import__("types").SimpleNamespace(Serial=lambda *a, **k: port)}):
            from unittest.mock import MagicMock
            port = MagicMock()
            port.write.return_value = 2
            port.read.side_effect = [b"a", b"bc"]
            port.in_waiting = 2
            t.connect()
            t.send(b"ab")
            self.assertEqual(t.recv(10), b"abc")
            t.close()
            port.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
