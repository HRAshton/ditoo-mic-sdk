"""Synchronous, single-owner device session. No background threads."""
from collections import deque
from datetime import datetime
from time import monotonic
from .commands import Command, KaraokeConfig, RecordAction, clock, extended, level, record
from .protocol import Frame, FrameReader, ProtocolError
from .transport import Transport


class Client:
    def __init__(self, transport: Transport, *, model: str = "DitooMic", timeout: float = 5):
        if model not in ("DitooMic", "DitooMic5") or not 0 < timeout <= 300:
            raise ValueError("invalid model or timeout")
        self.transport = transport
        self.model = model
        self.timeout = timeout
        self.reader = FrameReader()
        self.pending: deque[Frame] = deque()

    def __enter__(self) -> "Client":
        self.reader = FrameReader()
        self.pending.clear()
        self.transport.connect()
        return self

    def __exit__(self, *exc: object) -> None:
        self.transport.close()

    def send(self, frame: Frame) -> None:
        """Write request bytes. Does not claim hardware acknowledgement."""
        self.transport.send(frame.encode())

    def request(self, frame: Frame) -> bytes:
        """Wait for matching 04 <opcode> 55 [subcommand] response.

        No correlation IDs exist. Use one client/session and one in-flight
        request. Reconnect after timeout; late replies can otherwise be stale.
        """
        self.pending.clear()
        self.send(frame)
        end = monotonic() + self.timeout
        while monotonic() < end:
            if not self.pending:
                data = self.transport.recv(4096)
                if not data:
                    raise OSError("device disconnected")
                self.pending.extend(self.reader.feed(data))
            while self.pending:
                response = self.pending.popleft()
                if response.opcode != Command.ACK or not response.payload:
                    continue
                if response.payload[0] != frame.opcode:
                    continue
                if len(response.payload) < 2:
                    raise ProtocolError("truncated acknowledgement")
                data = response.payload[2:]
                if frame.opcode == Command.EXTENDED:
                    if not data or data[0] != frame.payload[0]:
                        continue
                    data = data[1:]
                if response.payload[1] != 0x55:
                    raise ProtocolError("device returned non-success status")
                return data
        raise TimeoutError("no matching device response")

    def get_karaoke(self) -> KaraokeConfig:
        return KaraokeConfig.from_response(self.request(extended(0x1E)))

    def set_karaoke(self, config: KaraokeConfig) -> None:
        self.send(config.frame(self.model))

    def recording(self, action: RecordAction) -> bytes | None:
        frame = record(action)
        if action == RecordAction.STATUS:
            return self.request(frame)
        self.send(frame)
        return None

    def get_mic_status(self) -> bytes:
        return self.request(extended(0x20))

    def get_volume(self) -> int:
        data = self.request(Frame(Command.GET_VOLUME))
        if not data:
            raise ProtocolError("missing volume")
        return data[0]

    def set_volume(self, value: int) -> None:
        self.send(level(Command.SET_VOLUME, value))

    def set_brightness(self, value: int) -> None:
        self.send(level(Command.BRIGHTNESS, value))

    def set_time(self, when: datetime) -> None:
        self.send(clock(when))
