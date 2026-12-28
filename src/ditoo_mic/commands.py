"""Core device request builders and karaoke configuration."""
from dataclasses import dataclass
from datetime import datetime
from enum import IntEnum
from .protocol import Frame, ProtocolError


class Command(IntEnum):
    ACK = 0x04
    SET_VOLUME = 0x08
    GET_VOLUME = 0x09
    SET_PLAYBACK = 0x0A
    GET_PLAYBACK = 0x0B
    TRACK = 0x12
    SET_TIME = 0x18
    GET_DISPLAY_MODE = 0x46
    BRIGHTNESS = 0x74
    EXTENDED = 0xBD


class RecordAction(IntEnum):
    STATUS = 0
    START = 1
    STOP = 2
    PLAY = 3
    STOP_PLAYBACK = 4


class VoiceMode(IntEnum):
    SINGING_IDOL = 0
    EDM_C = 1
    EDM_D = 2
    POPULAR = 3
    HOST = 4
    STUDIO = 5
    ORIGINAL = 6
    ROBOT = 7
    CHILD = 8


@dataclass(frozen=True)
class KaraokeConfig:
    streaming: bool
    original: bool
    lower_background: bool
    mode: VoiceMode

    def frame(self, model: str = "DitooMic") -> Frame:
        if model not in ("DitooMic", "DitooMic5"):
            raise ValueError("unknown device model")
        mode = VoiceMode(self.mode)
        if model == "DitooMic5" and mode in (VoiceMode.EDM_C, VoiceMode.EDM_D):
            raise ValueError("EDM presets are excluded on DitooMic5")
        if any(type(value) is not bool for value in
               (self.streaming, self.original, self.lower_background)):
            raise ValueError("karaoke switches must be booleans")
        return Frame(Command.EXTENDED, bytes([
            0x1E, 1, self.original, self.lower_background, self.streaming, mode
        ]) + bytes(8))

    @classmethod
    def from_response(cls, data: bytes) -> "KaraokeConfig":
        if len(data) < 4 or any(x not in (0, 1) for x in data[:3]):
            raise ProtocolError("invalid karaoke configuration")
        try:
            # The Android sound-control screen sends original sound, lower
            # background, live/PC mode, then the voice preset.
            return cls(bool(data[2]), bool(data[0]), bool(data[1]), VoiceMode(data[3]))
        except ValueError as exc:
            raise ProtocolError("unknown voice mode") from exc


def extended(subcommand: int, action: int = 0) -> Frame:
    return Frame(Command.EXTENDED, bytes([subcommand, action]))


def record(action: RecordAction) -> Frame:
    return extended(0x1D, RecordAction(action))


def level(opcode: Command, value: int) -> Frame:
    if opcode not in (Command.SET_VOLUME, Command.BRIGHTNESS):
        raise ValueError("not a level command")
    if type(value) is not int or not 0 <= value <= 100:
        raise ValueError("level must be an integer in 0..100")
    return Frame(opcode, bytes([value]))


def clock(when: datetime) -> Frame:
    """Use wall-clock fields; timezone conversion is the caller's job."""
    return Frame(Command.SET_TIME, bytes([
        when.year % 100, when.year // 100, when.month, when.day,
        when.hour, when.minute, when.second, (when.weekday() + 1) % 7,
    ]))
