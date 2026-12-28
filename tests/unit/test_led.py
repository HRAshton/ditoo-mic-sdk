import unittest
from ditoo_mic.features.lighting import led_font_packets

class TestLED(unittest.TestCase):
    def test_font_and_text(self):
        g=bytes(range(32))
        p=led_font_packets("A",{65:g},3)
        self.assertEqual([x.opcode for x in p],[0x6e,0x7c,0x86,0x86])
        self.assertEqual(p[1].payload,bytes([1,0,1,65,0])+g)
        self.assertEqual(p[2].payload,bytes([1,1,65,0]))
        self.assertEqual(p[3].payload,bytes([0,3]))
    def test_missing(self):
        with self.assertRaises(ValueError):
            led_font_packets("A",{})
    def test_batch_boundary(self):
        p=led_font_packets("AAAAA",{65:bytes(32)})
        self.assertEqual(p[2].payload,bytes([5,5,0]))
