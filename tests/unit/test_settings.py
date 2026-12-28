import unittest
from ditoo_mic import Frame, build_feature


class SettingsTests(unittest.TestCase):
    def test_vectors(self):
        vectors = [
            ("clock-set",(13,255,0,64,0,1,0,1,1),0x45,"00 00 0d 01 00 01 01 ff 00 40"),
            ("light-set",(1,2,3,50,4,1),0x45,"01 01 02 03 32 04 01 00 00 00"),
            ("slot-select",(2,),0xbd,"17 02"),
            ("slot-duration-set",(300,),0xbd,"14 2c 01"),
            ("name-set",("Mic",),0x75,"03 4d 69 63"),
            ("led-text",("A😀",),0x86,"01 03 41 00 3d d8 00 de"),
            ("power-schedule-set",(2,1,0,7,30,127,1,2,3),0x1f,"01 02 01 00 07 1e 7f 01 02 03"),
            ("sleep-timer",(15,2,1,987,20,1,2,3,10),0x40,"0f 02 ff 57 09 14 01 02 03 0a"),
            ("planner-get",(),0x57,"00"),
            ("planner-stop",(),0x57,"01"),
        ]
        for name,args,op,payload in vectors:
            with self.subTest(name=name):
                frame,_=build_feature(name,*args)
                self.assertEqual(frame,Frame(op,bytes.fromhex(payload)))
