"""Transient 16x16 display encoding; see docs/PROTOCOL.md for evidence."""
from dataclasses import dataclass
from .protocol import Frame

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


def design_mode():
    return Frame(0x45, bytes([5]))


def clock_mode():
    return Frame(0x45, bytes([0]))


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


def image_packet(frame: PixelFrame):
    return Frame(0x44, bytes.fromhex("00 0a 0a 04") + encode_pixels(frame, still=True))


def animation_packets(frames):
    frames = list(frames)
    if not 2 <= len(frames) <= 255:
        raise ValueError("animation requires 2..255 frames (SDK limits)")
    data = b"".join(encode_pixels(frame) for frame in frames)
    if len(data) > 51200:
        raise ValueError("animation exceeds 256 indexed 200-byte chunks")
    size = len(data).to_bytes(2, "little")
    return [Frame(0x49, size + bytes([i // 200]) + data[i:i + 200])
            for i in range(0, len(data), 200)]


def slot_upload_packets(encoded: bytes, slot: int):
    """Offline 0x8C packet construction for already vendor-encoded bytes.

    Native encoder equivalence and live resend/commit handling unverified.
    """
    if type(slot) is not int or not 0 <= slot <= 255:
        raise ValueError("slot must fit one byte")
    if not 1 <= len(encoded) <= 256 * 65536:
        raise ValueError("encoded blob exceeds 16-bit chunk index")
    size = len(encoded).to_bytes(4, "little")
    return ([Frame(0x8C, bytes([0]) + size + bytes([slot]))]
            + [Frame(0x8C, bytes([1]) + size + (i // 256).to_bytes(2, "little")
                     + encoded[i:i + 256]) for i in range(0, len(encoded), 256)]
            + [Frame(0x8C, bytes([2]))])


def load_image(path, *, resize=False, max_frames=255):
    """Load PNG, GIF, WebP etc. Optional Pillow; alpha over black."""
    try:
        from PIL import Image, ImageSequence
    except ImportError as exc:
        raise ValueError("install ditoo-mic-sdk[images]") from exc
    frames = []
    with Image.open(path) as image:
        for item in ImageSequence.Iterator(image):
            if len(frames) >= max_frames:
                raise ValueError(f"more than {max_frames} frames")
            duration = max(1, int(item.info.get("duration") or 100))
            rgba = item.convert("RGBA")
            if rgba.size != (16, 16):
                if not resize:
                    raise ValueError("image must be 16x16; use --resize")
                rgba.thumbnail((16, 16), Image.Resampling.NEAREST)
            canvas = Image.new("RGBA", (16, 16), (0, 0, 0, 255))
            canvas.alpha_composite(rgba, ((16 - rgba.width)//2, (16 - rgba.height)//2))
            frames.append(PixelFrame(tuple(canvas.convert("RGB").getdata()), duration))
    if not frames:
        raise ValueError("no image frames")
    return frames


MAX_SLOT_BYTES = 512_000


def encode_slot_animation(frames):
    """Candidate native pixel blob; persistent format equivalence unverified."""
    data = bytearray()
    for frame in frames:
        data.extend(encode_pixels(frame))
        if len(data) > MAX_SLOT_BYTES:
            raise ValueError("slot animation exceeds SDK 512,000-byte limit")
    if not data:
        raise ValueError("at least one frame required")
    return bytes(data)
