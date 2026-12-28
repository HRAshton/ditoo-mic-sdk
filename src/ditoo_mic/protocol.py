"""NewMode wire framing; no byte escaping on DitooMic."""
from dataclasses import dataclass


class ProtocolError(ValueError):
    """Malformed or unexpected device message."""


@dataclass(frozen=True)
class Frame:
    opcode: int
    payload: bytes = b""

    def encode(self) -> bytes:
        return encode(self.opcode, self.payload)


def encode(opcode: int, payload: bytes = b"") -> bytes:
    payload = bytes(payload)
    if not 0 <= opcode <= 255 or len(payload) > 65532:
        raise ValueError("opcode or payload outside wire limits")
    body = (len(payload) + 3).to_bytes(2, "little") + bytes([opcode]) + payload
    return b"\x01" + body + (sum(body) & 65535).to_bytes(2, "little") + b"\x02"


def decode(data: bytes) -> Frame:
    if len(data) < 7 or data[0] != 1 or data[-1] != 2:
        raise ProtocolError("invalid frame boundaries")
    length = int.from_bytes(data[1:3], "little")
    if length < 3 or len(data) != length + 4:
        raise ProtocolError("invalid frame length")
    if sum(data[1:-3]) & 65535 != int.from_bytes(data[-3:-1], "little"):
        raise ProtocolError("invalid checksum")
    return Frame(data[3], data[4:-3])


class FrameReader:
    """Incremental framing for fragmented/coalesced RFCOMM reads.

    Strictly rejects malformed input; reconnect after a framing error.
    """
    def __init__(self) -> None:
        self.buffer = bytearray()

    def feed(self, data: bytes) -> list[Frame]:
        self.buffer.extend(data)
        frames = []
        while self.buffer:
            if self.buffer[0] != 1:
                raise ProtocolError("unexpected start byte")
            if len(self.buffer) < 3:
                break
            length = int.from_bytes(self.buffer[1:3], "little")
            if length < 3:
                raise ProtocolError("invalid frame length")
            total = length + 4
            if len(self.buffer) < total:
                break
            frames.append(decode(bytes(self.buffer[:total])))
            del self.buffer[:total]
        return frames
