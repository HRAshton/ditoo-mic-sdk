import unittest
from ditoo_mic import Client, Frame, Alarm, decode_alarms, build_feature, ProtocolError


class MockTransport:
    def __init__(self, chunks):
        self.chunks = iter(chunks)
        self.sent = []
    def connect(self):
        pass
    def close(self):
        pass
    def send(self, data):
        self.sent.append(data)
    def recv(self, size):
        return next(self.chunks, b"")


def ack(opcode, data=b""):
    return Frame(4, bytes([opcode, 0x55]) + data).encode()


class ExtendedTests(unittest.TestCase):
    def test_alarm_roundtrip(self):
        a = Alarm(0, True, 7, 30, 0x7F, 2, 0, 0, 50)
        self.assertEqual(a.frame().payload, bytes([0,1,7,30,127,2,0,0,0,50]))
        self.assertEqual(decode_alarms(a.frame().payload + bytes(90))[0], a)
        with self.assertRaises(ProtocolError):
            decode_alarms(bytes(99))

    def test_notification_length(self):
        f, _ = build_feature("notify", 1, "Hi")
        self.assertEqual(f.payload, b"\x01\x02Hi")
        with self.assertRaises(ValueError):
            build_feature("notify", 1, "é" * 65)

    def test_sd_multi_response(self):
        def item(i, title):
            text = title.encode("utf-16-be")
            return ack(7, i.to_bytes(2,"little") + len(text).to_bytes(2,"little") + text)
        combined = item(0, "A") + item(1, "B") + ack(0x14)
        t = MockTransport([ack(0x15, b"\x01"), ack(0x7D, b"\x03\x00"), combined[:9], combined[9:]])
        with Client(t) as c:
            result = c.list_sd(0, 2)
        self.assertEqual(result, {"count":3, "tracks":[{"id":0,"title":"A"},{"id":1,"title":"B"}],"next_start":2})
        self.assertEqual(t.sent[2], Frame(7, bytes([0,0,1,0])).encode())

    def test_sd_incomplete(self):
        t = MockTransport([ack(0x15, b"\x01"), ack(0x7D, b"\x01\x00"), ack(0x14)])
        with Client(t) as c:
            with self.assertRaises(ProtocolError):
                c.list_sd()

    def test_sd_without_card_does_not_request_count(self):
        t = MockTransport([ack(0x15, b"\x00")])
        with Client(t) as c:
            self.assertEqual(c.list_sd(), {"count": 0, "tracks": [], "next_start": None})
        self.assertEqual(t.sent, [Frame(0x15).encode()])

    def test_sd_rejects_unknown_presence(self):
        t = MockTransport([ack(0x15, b"\xff")])
        with Client(t) as c:
            with self.assertRaises(ProtocolError):
                c.list_sd()
