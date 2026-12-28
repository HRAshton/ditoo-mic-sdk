"""Core device commands in the shared registry."""
from dataclasses import asdict
from datetime import datetime
from ..protocol.registry import CommandSpec, ArgumentSpec, number, choice, binary, empty, one
from ..commands import Command, KaraokeConfig, RecordAction, VoiceMode, clock, extended, level, record
from .alarms import decode_alarms
from .display.commands import display_settings
from .display.packets import clock_mode
from .karaoke import decode_karaoke, decode_mic, decode_recording


def decode_status(data):
    if len(data) < 7:
        return None
    return {"mode": data[0], "brightness": data[6]}


def decode_volume(data):
    return {"volume": data[0]} if data else None


def action_value(action):
    return RecordAction[action.upper().replace("-", "_")]


def karaoke_payload(model, streaming, original, lower_background, mode):
    return KaraokeConfig(bool(streaming), bool(original), bool(lower_background),
                         VoiceMode(mode)).frame(model).payload


COMMANDS = {
    "display-settings": CommandSpec("Read full display configuration", Command.GET_DISPLAY_MODE,
                                    (), empty, True, display_settings),
    "display-status": CommandSpec("Read display mode", Command.GET_DISPLAY_MODE, (), empty, True, decode_status),
    "alarm-get": CommandSpec("Read alarm data", 0x42, (), empty, True,
                             lambda data: [asdict(a) for a in decode_alarms(data)] if len(data)==100 else None),
    "power-off-get": CommandSpec("Read auto-power-off data", 0xAC, (), empty, True),
    "sleep-get": CommandSpec("Read sleep mode", 0x79, (), lambda: bytes([255]), True),
    "mic-status": CommandSpec("Query microphone status", Command.EXTENDED, (),
                               lambda: extended(0x20).payload, True, decode_mic),
    "karaoke-get": CommandSpec("Query karaoke settings", Command.EXTENDED, (),
                                lambda: extended(0x1E).payload, True, decode_karaoke),
    "karaoke-set": CommandSpec("Set karaoke settings", Command.EXTENDED,
                                (binary("streaming"),binary("original"),binary("lower_background"),number("mode",0,8)),
                                empty, model_encoder=karaoke_payload),
    "record": CommandSpec("Recording/playback control", Command.EXTENDED,
                           (choice("action", *(x.name.lower().replace("_","-") for x in RecordAction)),),
                           lambda action: record(action_value(action)).payload,
                           decoder=decode_recording, query_when=lambda action: action_value(action)==RecordAction.STATUS),
    "volume-get": CommandSpec("Read volume", Command.GET_VOLUME, (), empty, True, decode_volume),
    "volume-set": CommandSpec("Set volume", Command.SET_VOLUME, (number("value",0,100),),
                               lambda v: level(Command.SET_VOLUME,v).payload),
    "brightness": CommandSpec("Set brightness", Command.BRIGHTNESS, (number("value",0,100),),
                               lambda v: level(Command.BRIGHTNESS,v).payload),
    "playback-get": CommandSpec("Read playback state", Command.GET_PLAYBACK, (), empty, True),
    "playback-set": CommandSpec("Set playback state", Command.SET_PLAYBACK, (binary("state"),), one),
    "time-set": CommandSpec("Set wall clock", Command.SET_TIME, (ArgumentSpec("when",str),),
                            lambda when: clock(datetime.fromisoformat(when)).payload),
    "clock": CommandSpec("Return to clock channel", 0x45, (), lambda: clock_mode().payload),
}
