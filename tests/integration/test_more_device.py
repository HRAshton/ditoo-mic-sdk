import unittest
from ditoo_mic import build_feature,Frame,Client
from ditoo_mic.features.celebrations import decode_celebration
from ditoo_mic.features.sleep import decode_sleep


class Transport:
    def __init__(self, data):
        self.data=iter(data)
        self.sent=[]
    def connect(self): pass
    def close(self): pass
    def send(self,data): self.sent.append(data)
    def recv(self,size): return next(self.data,b"")


class MoreDeviceTests(unittest.TestCase):
    def test_celebration(self):
        frame,_=build_feature("celebration-set",0,1,12,25,7,0,1,"Hi")
        self.assertEqual(frame.opcode,0x54)
        self.assertEqual(len(frame.payload),39)
        self.assertEqual(decode_celebration(frame.payload)["title"],"Hi")
        with self.assertRaises(ValueError):
            build_feature("celebration-set",0,1,2,30,7,0,0,"X")

    def test_list(self):
        wire=b"".join(Frame(4,bytes([0x53,85,i,0,1,1,0,0,0])+bytes(32)).encode() for i in range(10))
        t=Transport([wire[:15],wire[15:]])
        with Client(t) as c:
            result=c.list_celebrations()
        self.assertEqual(len(result),10)
        self.assertEqual(result[-1]["index"],9)

    def test_forecast(self):
        frame,_=build_feature("weather-forecast","2026-12-28T12:00:00",'[[-5,"01d"],[2,"13n"]]')
        self.assertEqual(frame.payload,bytes.fromhex("ea 07 0c 1c 0c 00 02 fb 01 02 11 00 00 00"))

    def test_sleep(self):
        self.assertEqual(decode_sleep(bytes([30,2,255,87,9,25,1,2,3,40]))["frequency_tenths"],987)
