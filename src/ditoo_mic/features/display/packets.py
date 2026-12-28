from ...protocol import Frame
from .pixels import PixelFrame, encode_pixels

def design_mode():
    return Frame(0x45, bytes([5]))


def clock_mode():
    return Frame(0x45, bytes([0]))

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

    A two-frame slot 0 sample displayed successfully after a power cycle.
    Other payloads remain unverified.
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
