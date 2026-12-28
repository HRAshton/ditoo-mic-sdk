import unittest
from unittest.mock import patch
from ditoo_mic import Client, Frame, PixelFrame, encode_slot_animation
from ditoo_mic.features.display.assets import planner_asset, indexed_asset
from ditoo_mic.features.display.commands import display_settings
from ditoo_mic.features.power import decode_power
from ditoo_mic.protocol import ProtocolError


class Transport:
    def __init__(self,chunks):
        self.chunks=iter(chunks)
        self.sent=[]
    def connect(self): pass
    def close(self): pass
    def send(self,data): self.sent.append(data)
    def recv(self,size):
        try: return next(self.chunks)
        except StopIteration: raise TimeoutError("mock timeout")


def ack(op,payload=b""):
    return Frame(4,bytes([op,85])+payload).encode()


class AssetTests(unittest.TestCase):
    def test_slot_resend(self):
        encoded=encode_slot_animation([PixelFrame.solid((255,0,0),100)]*8)
        t=Transport([ack(0xb1),ack(0x8c,bytes([1,0,0]))])
        with Client(t) as c, patch("ditoo_mic.features.display.slots.sleep"):
            result=c.save_encoded_animation(encoded,0,allow_experimental=True)
        self.assertFalse(result["saved_verified"])
        self.assertEqual(result["retransmissions"],1)
        self.assertEqual(t.sent[1],t.sent[-1])

    def test_slot_requires_optin(self):
        t=Transport([])
        with Client(t) as c:
            with self.assertRaises(ValueError):
                c.save_encoded_animation(b"abc",0)
        self.assertFalse(t.sent)

    def test_slot_bad_resend(self):
        t=Transport([ack(0xb1),ack(0x8c,bytes([1,1,0]))])
        with Client(t) as c, patch("ditoo_mic.features.display.slots.sleep"):
            with self.assertRaises(ProtocolError):
                c.save_encoded_animation(b"abc",0,allow_experimental=True)

    def test_planner(self):
        p=planner_asset(b"abc",count=2,index=1,start_hour=7,start_minute=0,end_hour=8,
                        end_minute=0,voice=True,play_mode=0,week_mask=127)
        self.assertEqual(p[0].payload,bytes([2,1,7,0,8,0,0,1,0,127,3,0])+b"abc")
        self.assertEqual(indexed_asset("notification",8,b"x")[0].payload,b"\x09\x01\x00x")

    def test_settings(self):
        result=display_settings(bytes(range(20)))
        self.assertEqual(result["brightness"],6)
        self.assertEqual(result["clock"]["face"],15)
        self.assertEqual(decode_power(bytes([1,2,7,30,127,1,2,3])+bytes(64))[0]["hour"],7)
        with self.assertRaises(ProtocolError): decode_power(bytes(71))
