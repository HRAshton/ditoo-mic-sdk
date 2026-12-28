from dataclasses import dataclass

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class PixelFrame:
    pixels: tuple[RGB, ...]
    duration_ms: int = 100

    def __post_init__(self):
        if len(self.pixels) != 256:
            raise ValueError("exactly 256 row-major RGB pixels required")
        if any(len(c) != 3 or any(type(v) is not int or not 0 <= v <= 255 for v in c)
               for c in self.pixels):
            raise ValueError("RGB channels must be integers in 0..255")
        if type(self.duration_ms) is not int or not 1 <= self.duration_ms <= 65535:
            raise ValueError("duration must be 1..65535 milliseconds")

    @classmethod
    def solid(cls, rgb: RGB, duration_ms: int = 100):
        return cls((rgb,) * 256, duration_ms)

def encode_pixels(frame: PixelFrame, *, still=False):
    palette = {}
    indices = []
    for rgb in frame.pixels:
        if rgb not in palette:
            palette[rgb] = len(palette)
        indices.append(palette[rgb])
    depth = max(1, (len(palette) - 1).bit_length())
    packed = sum(index << (n * depth) for n, index in enumerate(indices))
    body = ((0 if still else frame.duration_ms).to_bytes(2, "little")
            + bytes((0, len(palette) % 256))
            + bytes(v for color in palette for v in color)
            + packed.to_bytes(256 * depth // 8, "little"))
    return bytes([0xaa]) + (len(body) + 3).to_bytes(2, "little") + body

MAX_SLOT_BYTES = 512_000


def encode_slot_animation(frames):
    """Encode a slot animation. A two-frame slot 0 sample displayed successfully.

    The sample remained visible after a power cycle. Other payloads remain unverified.
    """
    data = bytearray()
    for frame in frames:
        data.extend(encode_pixels(frame))
        if len(data) > MAX_SLOT_BYTES:
            raise ValueError("slot animation exceeds SDK 512,000-byte limit")
    if not data:
        raise ValueError("at least one frame required")
    return bytes(data)
