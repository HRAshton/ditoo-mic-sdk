"""Unofficial DitooMic SDK."""
from .client import Client
from .commands import Command, KaraokeConfig, RecordAction, VoiceMode
from .protocol import Frame, ProtocolError, encode, decode
from .transport import RFCOMMTransport, SerialTransport, Transport

__all__ = ["Client", "Command", "KaraokeConfig", "RecordAction", "VoiceMode",
           "Frame", "ProtocolError", "encode", "decode", "RFCOMMTransport", "SerialTransport", "Transport", "PixelFrame", "image_packet", "animation_packets"]

from .features.display import PixelFrame, image_packet, animation_packets

from .features import FEATURES, build_feature

__all__ += ["FEATURES", "build_feature"]

from .daemon.client import RemoteClient

__all__ += ["RemoteClient"]

from .features.alarms import Alarm, decode_alarms

__all__ += ["Alarm", "decode_alarms"]

from .features.display.commands import display_settings
from .features.power import decode_power
from .features.display import encode_slot_animation
from .features.display.assets import planner_asset, indexed_asset, boot_asset

__all__ += ["display_settings", "decode_power", "encode_slot_animation", "planner_asset", "indexed_asset", "boot_asset"]

from .client import DeviceAPI
from .backend import DeviceBackend
from .protocol.registry import ArgumentSpec, CommandSpec

__all__ += ["DeviceAPI", "DeviceBackend", "ArgumentSpec", "CommandSpec"]

from .features import COMMAND_SPECS, DOMAIN_COMMANDS, decode_response

__all__ += ["COMMAND_SPECS", "DOMAIN_COMMANDS", "decode_response"]
