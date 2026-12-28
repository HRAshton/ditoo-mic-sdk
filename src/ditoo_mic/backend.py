"""Backend contract and direct Bluetooth implementation."""
from typing import Protocol
from time import sleep
from .protocol import Frame
from .protocol.session import ProtocolSession
from .features.audio import list_sd
from .features.celebrations import list_celebrations
from .features.display.slots import upload_slot
from .features.display import design_mode


class DeviceBackend(Protocol):
    model: str

    def __enter__(self): ...
    def __exit__(self, *exc): ...
    def send(self, frame: Frame) -> None: ...
    def request(self, frame: Frame) -> bytes: ...
    def show_packets(self, frames, *, switch=True): ...
    def list_sd(self, start=0, limit=100): ...
    def list_celebrations(self): ...
    def save_encoded_animation(self, encoded, slot, *, allow_experimental=False): ...
    def send_assets(self, frames, *, allow_experimental=False): ...


class DirectBackend:
    def __init__(self, transport, *, model="DitooMic", timeout=5):
        self.session = ProtocolSession(transport, model=model, timeout=timeout)
        self.model = model

    def __enter__(self):
        self.session.__enter__()
        return self

    def __exit__(self, *exc):
        return self.session.__exit__(*exc)

    def send(self, frame):
        return self.session.send(frame)

    def request(self, frame):
        return self.session.request(frame)

    def list_sd(self, start=0, limit=100):
        return list_sd(self.session, start, limit)

    def list_celebrations(self):
        return list_celebrations(self.session)

    def save_encoded_animation(self, encoded, slot, *, allow_experimental=False):
        return upload_slot(self.session, encoded, slot, allow_experimental=allow_experimental)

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

    def send_assets(self,frames,*,allow_experimental=False):
        """Send one complete experimental asset sequence."""
        if allow_experimental is not True:
            raise ValueError("asset writes require allow_experimental=True")
        frames=list(frames)
        if not frames or len(frames)>256 or any(f.opcode not in (0x51,0x52,0x55,0x56,0x3C,0xB7,0x7C,0x86,0x6E) for f in frames):
            raise ValueError("unsupported asset sequence")
        for frame in frames:
            self.send(frame)
            sleep(.03)
        return {"status":"sent","acknowledged":False}
