"""Single-owner transport session; framing and ACK synchronization."""
from collections import deque
from time import monotonic
from ..commands import Command
from ..transport import Transport
from ..device.models import SUPPORTED_MODELS
from .frame import Frame, FrameReader, ProtocolError

class ProtocolSession:
    def __init__(self, transport: Transport, *, model: str = "DitooMic", timeout: float = 5):
        if model not in SUPPORTED_MODELS or not 0 < timeout <= 300:
            raise ValueError("invalid model or timeout")
        self.transport = transport
        self.model = model
        self.timeout = timeout
        self.reader = FrameReader()
        self.pending: deque[Frame] = deque()
        self._dirty_opcodes: set[int] = set()
        self._failed = False

    def __enter__(self) -> "ProtocolSession":
        self.reader = FrameReader()
        self.pending.clear()
        self.transport.connect()
        self._dirty_opcodes.clear()
        self._failed = False
        return self

    def __exit__(self, *exc: object) -> None:
        self.transport.close()

    def send(self, frame: Frame) -> None:
        """Write request bytes. Does not claim hardware acknowledgement."""
        # A write may leave an ACK on the wire even when it returns no data.
        self._dirty_opcodes.add(frame.opcode)
        self._write(frame)

    def _write(self, frame):
        if self._failed:
            raise ProtocolError("session desynchronized; reconnect before sending")
        try:
            self.transport.send(frame.encode())
        except (OSError, ValueError):
            self._failed = True
            raise

    def _synchronize(self):
        """Drain ordered replies using a read with a distinct opcode."""
        if self._failed:
            raise ProtocolError("session desynchronized; reconnect before requesting")
        if not self._dirty_opcodes:
            return
        for opcode, minimum in ((Command.GET_DISPLAY_MODE, 7),
                                (Command.GET_VOLUME, 1), (Command.GET_PLAYBACK, 1)):
            if opcode not in self._dirty_opcodes:
                try:
                    data = self._exchange(Frame(opcode))
                    if len(data) < minimum:
                        raise ProtocolError("short synchronization response")
                except (OSError, ValueError):
                    self._failed = True
                    raise
                self._dirty_opcodes.clear()
                return
        self._failed = True
        raise ProtocolError("no distinct synchronization opcode; reconnect")

    def request(self, frame: Frame) -> bytes:
        """Wait for matching 04 <opcode> 55 [subcommand] response.

        No correlation IDs exist. Use one client/session and one in-flight
        request. Reconnect after timeout; late replies can otherwise be stale.
        """
        self._synchronize()
        try:
            return self._exchange(frame)
        except (OSError, ValueError):
            self._failed = True
            raise

    def _exchange(self, frame):
        self.pending.clear()
        self._write(frame)
        end = monotonic() + self.timeout
        unexpected = set()
        try:
            for response in self.read_frames(end):
                if response.opcode != Command.ACK or not response.payload:
                    unexpected.add(response.opcode)
                    continue
                if response.payload[0] != frame.opcode:
                    unexpected.add(response.payload[0])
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
        except TimeoutError as exc:
            detail = ", ".join(f"0x{op:02x}" for op in sorted(unexpected)) or "none"
            raise TimeoutError(
                f"no response for opcode 0x{frame.opcode:02x}; unrelated opcodes: {detail}"
            ) from exc
        raise TimeoutError(f"no response for opcode 0x{frame.opcode:02x}")


    def discard_buffered_frames(self):
        """Discard decoded, already buffered frames (not a transport drain)."""
        self.pending.clear()

    def receive_frame(self, disconnect_message="device disconnected"):
        """Return one decoded frame or None for an incomplete packet."""
        if not self.pending:
            data = self.transport.recv(4096)
            if not data:
                raise OSError(disconnect_message)
            self.pending.extend(self.reader.feed(data))
        return self.pending.popleft() if self.pending else None

    def read_frames(self, deadline, disconnect_message="device disconnected"):
        """Read a bounded response sequence while retaining fragmented frames."""
        while monotonic() < deadline:
            frame = self.receive_frame(disconnect_message)
            if frame is not None:
                yield frame
            while self.pending:
                yield self.pending.popleft()
