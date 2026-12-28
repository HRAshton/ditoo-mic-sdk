"""Unofficial DitooMic SDK."""
from .client import Client
from .commands import Command, KaraokeConfig, RecordAction, VoiceMode
from .protocol import Frame, ProtocolError, encode, decode
from .transport import RFCOMMTransport, SerialTransport, Transport

__all__ = ["Client", "Command", "KaraokeConfig", "RecordAction", "VoiceMode",
           "Frame", "ProtocolError", "encode", "decode", "RFCOMMTransport", "SerialTransport", "Transport", "PixelFrame", "image_packet", "animation_packets"]

from .display import PixelFrame, image_packet, animation_packets

from .features import FEATURES, build_feature

__all__ += ["FEATURES", "build_feature"]

from .server import RemoteClient

__all__ += ["RemoteClient"]

from .alarms import Alarm, decode_alarms

__all__ += ["Alarm", "decode_alarms"]
