"""Transport seam for tests, native RFCOMM and future platform adapters."""
import socket
from typing import Protocol


class Transport(Protocol):
    def connect(self) -> None: ...
    def send(self, data: bytes) -> None: ...
    def recv(self, size: int) -> bytes: ...
    def close(self) -> None: ...


class RFCOMMTransport:
    """Native Python Bluetooth Classic socket; Linux is the initial target."""
    def __init__(self, address: str, channel: int = 1, timeout: float = 5.0):
        if not 1 <= channel <= 30 or not 0 < timeout <= 300:
            raise ValueError("invalid RFCOMM channel or timeout")
        self.address = address
        self.channel = channel
        self.timeout = timeout
        self.socket: socket.socket | None = None

    def connect(self) -> None:
        if self.socket is not None:
            raise RuntimeError("already connected")
        if not hasattr(socket, "AF_BLUETOOTH") or not hasattr(socket, "BTPROTO_RFCOMM"):
            raise OSError("native RFCOMM unavailable on this Python/platform")
        sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        try:
            sock.settimeout(self.timeout)
            sock.connect((self.address, self.channel))
        except BaseException:
            sock.close()
            raise
        self.socket = sock

    def _socket(self) -> socket.socket:
        if self.socket is None:
            raise OSError("not connected")
        return self.socket

    def send(self, data: bytes) -> None:
        self._socket().sendall(data)

    def recv(self, size: int) -> bytes:
        return self._socket().recv(size)

    def close(self) -> None:
        if self.socket is not None:
            sock, self.socket = self.socket, None
            sock.close()
