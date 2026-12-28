"""display.commands device commands."""
from ...protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ...protocol import Frame, ProtocolError

def display_settings(data):
    if len(data)<20:
        raise ProtocolError("NewMode display status requires 20 data bytes")
    return {"mode":data[0],"raw_channel":data[1],"special_preset":data[2],
            "lighting":{"red":data[3],"green":data[4],"blue":data[5],
                        "brightness":data[6],"effect":data[7],"enabled":data[8]==1},
            "brightness":data[6],"visualizer":data[9],"raw_music_value":data[10],
            "clock":{"variant":data[11],"red":data[12],"green":data[13],"blue":data[14],
                     "face":data[15],"raw_flag":data[16],"humidity":data[17]==1,
                     "weather":data[18]==1,"number":data[19]==1},
            "raw_hex":data.hex(" ")}


COMMANDS = {
    "visualizer-custom": Feature("Select custom rhythm animation (raw index)",0xB6,
                                 (number("index",0,254),),one),
    "visualizer-custom-get": Feature("Read custom rhythm selection",0xB6,(),lambda: bytes([255]),True),
    "visualizer": Feature("Select music visualizer by raw preset", 0x45, (number("preset"),),
                          lambda v: bytes([4,v])+bytes(8)),
    "special-display": Feature("Select special display preset", 0x45, (number("preset"),),
                               lambda v: bytes([3,v])),
    "gallery-mode": Feature("Select device gallery channel", 0x45, (), lambda: bytes([2])),
    "slot-select": Feature("Select saved channel", 0xBD, (number("slot",0,254),), lambda i: ext(0x17,i)),
    "slot-current": Feature("Query active saved channel", 0xBD, (), lambda: ext(0x17,255), True, decoder=lambda data: {"slot": data[0]} if data else None),
    "slot-clear": Feature("Erase selected saved channel", 0xBD, (number("slot",0,254),), lambda i: ext(0x16,i)),
    "slot-duration-get": Feature("Read saved channel interval (raw LE16)", 0xBD, (), lambda: ext(0x15), True, decoder=lambda data: {"duration": int.from_bytes(data[:2], "little")} if len(data)>=2 else None),
    "slot-duration-set": Feature("Set saved channel interval (raw LE16)", 0xBD, (number("duration",0,65535),),
                                 lambda v: ext(0x14)+u16(v)),
    "gif-duration": Feature("Set GIF play duration (raw LE16)", 0xBD, (number("duration",0,65535),),
                            lambda v: ext(0x1B)+u16(v)),
    "gif-speed": Feature("Set GIF speed (raw LE16)", 0x16, (number("speed",0,65535),), u16),
    "brightness-get": Feature("Read brightness", 0x31, (), empty, True),
}
