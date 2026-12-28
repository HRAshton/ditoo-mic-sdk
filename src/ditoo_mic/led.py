"""APK-derived 16x16 LED font upload, using caller-supplied glyphs."""
from .protocol import Frame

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
