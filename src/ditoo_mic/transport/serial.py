class SerialTransport:
    """OS-provided outgoing Bluetooth Classic SPP virtual serial port."""
    def __init__(self, port: str, timeout: float = 5):
        if not port or not 0 < timeout <= 300:
            raise ValueError("invalid port or timeout")
        self.port, self.timeout = port, timeout
        self.serial = None

    def connect(self):
        if self.serial is not None:
            raise RuntimeError("already connected")
        try:
            import serial
        except ImportError as exc:
            raise OSError("install ditoo-mic-sdk[serial]") from exc
        self.serial = serial.Serial(self.port, baudrate=115200,
                                    timeout=self.timeout, write_timeout=self.timeout)

    def send(self, data):
        if self.serial is None:
            raise OSError("not connected")
        if self.serial.write(data) != len(data):
            raise OSError("short serial write")

    def recv(self, size):
        if self.serial is None:
            raise OSError("not connected")
        if size <= 0:
            raise ValueError("size must be positive")
        first = self.serial.read(1)
        if not first:
            raise TimeoutError("serial response timed out")
        return first + self.serial.read(min(size - 1, self.serial.in_waiting))

    def close(self):
        if self.serial is not None:
            port, self.serial = self.serial, None
            port.close()


def serial_ports():
    """List OS ports; does not guarantee they provide DitooMic SPP."""
    try:
        from serial.tools import list_ports
    except ImportError as exc:
        raise OSError("install ditoo-mic-sdk[serial]") from exc
    return [{"port": p.device, "description": p.description}
            for p in list_ports.comports()]
