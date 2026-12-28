"""Experimental persistent slot transfer based on the Android 8C protocol."""
from time import monotonic, sleep
from .packets import slot_upload_packets
from .pixels import MAX_SLOT_BYTES
from ...protocol import ProtocolError


def upload_slot(client, encoded: bytes, slot: int, *, allow_experimental=False):
    if allow_experimental is not True:
        raise ValueError("persistent writes require allow_experimental=True")
    if type(slot) is not int or not 0 <= slot <= 254 or not 1 <= len(encoded) <= MAX_SLOT_BYTES:
        raise ValueError("invalid slot index or asset size")
    frames = slot_upload_packets(encoded, slot)
    chunks = frames[1:-1]
    client._synchronize()
    client.pending.clear()

    def read_reply():
        if not client.pending:
            data = client.transport.recv(4096)
            if not data:
                raise OSError("device disconnected during slot upload")
            client.pending.extend(client.reader.feed(data))
        return client.pending.popleft() if client.pending else None

    client.send(frames[0])
    deadline = monotonic() + client.timeout
    # APK B1 ACK posts the event starting custom uploads. A matching
    # 8C start reply is also accepted if a firmware returns one.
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
        client.send(frame)
        sleep(.02)
    client.send(frames[-1])
    # No reliable completion ACK is identified by the app. Handle only
    # explicit resend requests, then return an unverified transfer result.
    retries = {}
    deadline = monotonic() + max(client.timeout, 1) * 3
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
        client.send(chunks[index])
    raise TimeoutError("slot retransmission window exceeded; save state unknown")
