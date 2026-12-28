"""lighting device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

def led_text_payload(text):
    data = text.encode("utf-16-le")
    if len(data) > 510:
        raise ValueError("LED text exceeds 255 UTF-16 code units")
    return bytes([1, len(data)//2]) + data


def led_font_packets(text: str, glyphs: dict[int, bytes], speed: int = 3):
    """Glyphs are 16 little-endian 16-bit columns (32 bytes per UTF-16 unit)."""
    units = text.encode("utf-16-le")
    count = len(units) // 2
    if not 1 <= count <= 255 or type(speed) is not int or not 0 <= speed <= 255:
        raise ValueError("text must contain 1..255 UTF-16 units; speed must be 0..255")
    records = []
    for i in range(0, len(units), 2):
        unit = units[i:i+2]
        glyph = glyphs.get(int.from_bytes(unit, "little"))
        if not isinstance(glyph, bytes) or len(glyph) != 32:
            raise ValueError("missing or invalid 32-byte glyph for UTF-16 unit")
        records.append(unit + glyph)
    packets = [Frame(0x6E, bytes([1]))]
    for i in range(0, count, 5):
        batch = records[i:i+5]
        packets.append(Frame(0x7C, bytes([count, i, len(batch)]) + b"".join(batch)))
    if count % 5 == 0:
        packets.append(Frame(0x7C, bytes([count, count, 0])))
    packets += [Frame(0x86, bytes([1,count])+units),Frame(0x86,bytes([0,speed]))]
    return packets


COMMANDS = {
    "led-mode": Feature("Start/stop LED movie mode",0x6E,(binary("enabled"),),one),
    "light-set": Feature("Set display lighting RGB, brightness and effect", 0x45,
                         (*rgb(), number("brightness",0,100), number("effect",0,4), binary("enabled")),
                         lambda r,g,b,l,e,on: bytes([1,r,g,b,l,e,on,0,0,0])),
    "button-light": Feature("Keyboard light selection", 0x23, (choice("selection","left","right","middle"),),
                            lambda v: one(("left","right","middle").index(v))),
    "led-text": Feature("Send LED text (device font support required)", 0x86,
                        (Argument("text",str),), led_text_payload),
    "led-speed": Feature("Set LED scrolling speed (raw device byte)", 0x86, (number("speed",1,255),), lambda i: bytes([0,i])),
}
