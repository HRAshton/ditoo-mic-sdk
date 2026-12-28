from dataclasses import dataclass, asdict
import re
from .discovery import spp_channels, MAC
from ..transport import RFCOMMTransport, SerialTransport

SUPPORTED_MODELS = ("DitooMic", "DitooMic5")

@dataclass(frozen=True)
class Device:
    id: str
    model: str = "DitooMic"
    channel: int | None = None
    name: str = ""

    def __post_init__(self):
        if not isinstance(self.id, str) or not (re.fullmatch(MAC, self.id) or
                re.fullmatch(r"COM[1-9]\d*", self.id, re.I) or
                re.fullmatch(r"/dev/[A-Za-z0-9_.-]+", self.id)):
            raise ValueError("device must be a Bluetooth MAC, COM port or /dev serial port")
        if self.model not in SUPPORTED_MODELS:
            raise ValueError("unknown device model")
        if self.channel is not None and (type(self.channel) is not int or not 1 <= self.channel <= 30):
            raise ValueError("invalid RFCOMM channel")
        if not self.id.startswith("/dev/"):
            object.__setattr__(self, "id", self.id.upper())

    def transport(self, timeout):
        if re.fullmatch(MAC, self.id):
            channel = self.channel
            if channel is None:
                channels = spp_channels(self.id)
                if len(channels) != 1:
                    raise ValueError("SPP channel not unique; specify --channel")
                channel = channels[0]
            return RFCOMMTransport(self.id, channel, timeout)
        return SerialTransport(self.id, timeout)

    def to_dict(self):
        return asdict(self)

def recognized_model(name):
    normalized = re.sub(r"[^a-z0-9]", "", name.lower())
    for model in ("DitooMic5", "DitooMic"):
        if normalized in (model.lower(), model.lower() + "audio"):
            return model
    return None
