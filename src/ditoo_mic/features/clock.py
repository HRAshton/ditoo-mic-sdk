"""clock device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError



COMMANDS = {
    "clock-preview-get": Feature("Read clock preview flag",0x26,(),lambda: bytes([255]),True),
    "clock-set": Feature("Set complete clock configuration; face 0..13", 0x45,
                         (number("face", 0, 13), *rgb(), number("variant"), binary("flag"),
                          binary("humidity"), binary("weather"), binary("number")),
                         lambda face,r,g,b,variant,flag,h,w,n: bytes([0,variant,face,flag,h,w,n,r,g,b])),
    "clock-format-get": Feature("Query clock format flag", 0x2D, (), lambda: bytes([255]), True),
    "clock-format-set": Feature("Set raw 12/24-hour flag", 0x2D, (binary("flag"),), one),
    "clock-preview": Feature("Set clock preview flag", 0x26, (binary("enabled"),), one),
}
