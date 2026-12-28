"""Synchronous, single-owner device session. No background threads."""
from collections import deque
from datetime import datetime
from time import monotonic, sleep
from .commands import Command, KaraokeConfig, RecordAction, clock, extended, level, record
from .protocol import Frame, FrameReader, ProtocolError
from .transport import Transport
from .display import PixelFrame, image_packet, animation_packets, design_mode, clock_mode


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


    def show_clock(self):
        self.send(clock_mode())

    def show_image(self, frame: PixelFrame, *, switch=True):
        self.show_packets([image_packet(frame)], switch=switch)

    def show_animation(self, frames, *, switch=True):
        self.show_packets(animation_packets(frames), switch=switch)

    def show_packets(self, frames, *, switch=True):
        if not frames or any(f.opcode not in (0x44, 0x49) for f in frames):
            raise ValueError("expected transient display packets")
        if switch:
            self.send(design_mode())
            sleep(1.5)
        for i, frame in enumerate(frames):
            if i:
                sleep(0.03)
            self.send(frame)

    def get_display_status(self):
        data = self.request(Frame(Command.GET_DISPLAY_MODE))
        if len(data) < 7:
            raise ProtocolError("display response too short")
        return {"mode": data[0], "brightness": data[6], "raw_hex": data.hex(" ")}

    def get_alarm(self):
        return self.request(Frame(0x42))

    def get_auto_power_off(self):
        return self.request(Frame(0xAC))

    def get_sleep_mode(self):
        return self.request(Frame(0x79, bytes([255])))

    def feature(self, name: str, *values) -> bytes | None:
        """Execute a validated registry feature; writes are not ACK-confirmed."""
        from .features import build_feature
        frame, query = build_feature(name, *values)
        if query:
            return self.request(frame)
        self.send(frame)
        return None
