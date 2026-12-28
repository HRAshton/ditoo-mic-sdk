"""Persistent slot transfer using the 8C protocol.

Slot 0 displayed a test animation on Windows DitooMic before and after a
power cycle. Other payloads remain unverified.
"""
from time import monotonic, sleep
from .packets import slot_upload_packets
from .pixels import MAX_SLOT_BYTES
from ...protocol import ProtocolError
from ...protocol.session import ProtocolSession


def upload_slot(session: ProtocolSession, encoded: bytes, slot: int, *, allow_experimental=False):
    if allow_experimental is not True:
        raise ValueError("persistent writes require allow_experimental=True")
    if type(slot) is not int or not 0 <= slot <= 254 or not 1 <= len(encoded) <= MAX_SLOT_BYTES:
        raise ValueError("invalid slot index or asset size")
    frames = slot_upload_packets(encoded, slot)
    chunks = frames[1:-1]
    session._synchronize()
    session.discard_buffered_frames()

    def read_reply():
        return session.receive_frame("device disconnected during slot upload")

    session.send(frames[0])
    deadline = monotonic() + session.timeout
    # A B1 ACK initiates the transfer; accept a matching 8C start reply too.
    while monotonic() < deadline:
        reply = read_reply()
        if reply is None or reply.opcode != 4 or len(reply.payload) < 2:
            continue
        data = reply.payload
        if data[0] not in (0xB1, 0x8C):
            continue
        if data[1] != 0x55:
            raise ProtocolError("slot initialization rejected")
        if data[0] == 0xB1 or data[2:3] == bytes([0]):
            break
    else:
        raise TimeoutError("no slot initialization acknowledgement")
    for frame in chunks:
        session.send(frame)
        sleep(.02)
    session.send(frames[-1])
    # No reliable completion ACK is established. Handle only
    # explicit resend requests, then return an unverified transfer result.
    retries = {}
    deadline = monotonic() + max(session.timeout, 1) * 3
    while monotonic() < deadline:
        try:
            reply = read_reply()
        except TimeoutError:
            return {"status":"transfer-sent","saved_verified":False,"chunks":len(chunks),
                    "retransmissions":sum(retries.values())}
        if reply is None or reply.opcode != 4 or len(reply.payload) < 2:
            continue
        data = reply.payload
        if data[0] != 0x8C:
            continue
        if data[1] != 0x55:
            raise ProtocolError("slot transfer rejected")
        if data[2:3] != bytes([1]):
            continue
        if len(data) < 5:
            raise ProtocolError("truncated slot resend index")
        index = int.from_bytes(data[3:5],"little")
        if index >= len(chunks):
            raise ProtocolError("slot resend index outside transfer")
        retries[index] = retries.get(index,0) + 1
        if retries[index] > 3 or sum(retries.values()) > 64:
            raise ProtocolError("slot resend budget exhausted")
        session.send(chunks[index])
    raise TimeoutError("slot retransmission window exceeded; save state unknown")
