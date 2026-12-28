"""sleep device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

def sleep_payload(mode, enabled, frequency, volume, red, green, blue, light):
    return bytes([mode, 255 if enabled else 0, frequency % 100, frequency // 100,
                  volume, red, green, blue, light])


SLEEP_ARGS = (number("mode"), binary("enabled"), number("frequency_tenths", 0, 12799),
              number("volume", 0, 100), *rgb(), number("light", 0, 100))

def decode_sleep(data):
    if len(data)<10:
        raise ProtocolError("sleep scene requires ten data bytes")
    return {"minutes":data[0],"mode":data[1],"enabled":data[2]!=0,
            "frequency_tenths":data[3]+100*data[4],"volume":data[5],
            "red":data[6],"green":data[7],"blue":data[8],"light":data[9]}


COMMANDS = {
    "sleep-scene-get": Feature("Read complete sleep scene",0xA2,(),empty,True, decoder=decode_sleep),
    "sleep-scene": Feature("Set sleep scene, raw mode/frequency", 0x41, SLEEP_ARGS, sleep_payload),
    "sleep-timer": Feature("Set sleep timer, raw mode/frequency", 0x40, (number("minutes"),*SLEEP_ARGS),
                           lambda minutes,*v: bytes([minutes])+sleep_payload(*v)),
    "sleep-preview": Feature("Preview sleep sound", 0xA3,
                             (binary("enabled"),number("scene"),number("volume",0,100)),lambda *v: bytes(v)),
    "sleep-preview-volume": Feature("Set sleep preview volume", 0xA4,(number("volume",0,100),),one),
    "sleep-mode": Feature("Set sleep mode", 0x79, (number("enabled", 0, 1),), one),
    "sleep-color": Feature("Set sleep RGB color", 0xAD, (number("red"), number("green"), number("blue")), lambda r, g, b: bytes([r, g, b])),
    "sleep-light": Feature("Set sleep light level", 0xAE, (number("level", 0, 100),), one),
}
