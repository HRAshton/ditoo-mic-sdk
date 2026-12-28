"""Additional APK-derived commands. See docs/PROTOCOL.md.

The command registry drives both library and CLI validation. Raw replies
remain raw until captured on hardware. No automatic retries of mutations.
"""
from dataclasses import dataclass
from typing import Any
from .protocol import Frame
from .alarms import Alarm


@dataclass(frozen=True)
class Argument:
    name: str
    kind: type = int
    minimum: int | None = None
    maximum: int | None = None
    choices: tuple = ()

    def validate(self, value):
        if type(value) is not self.kind:
            raise ValueError(f"{self.name}: expected {self.kind.__name__}")
        if self.choices and value not in self.choices:
            raise ValueError(f"{self.name}: expected one of {self.choices}")
        if self.minimum is not None and value < self.minimum:
            raise ValueError(f"{self.name}: minimum {self.minimum}")
        if self.maximum is not None and value > self.maximum:
            raise ValueError(f"{self.name}: maximum {self.maximum}")
        return value

    def schema(self):
        result = {"type": "integer" if self.kind is int else "string"}
        if self.minimum is not None:
            result["minimum"] = self.minimum
        if self.maximum is not None:
            result["maximum"] = self.maximum
        if self.choices:
            result["enum"] = list(self.choices)
        return result


@dataclass(frozen=True)
class Feature:
    description: str
    opcode: int
    args: tuple[Argument, ...]
    encoder: Any
    query: bool = False

    def frame(self, *values):
        if len(values) != len(self.args):
            raise ValueError(f"expected {len(self.args)} arguments")
        return Frame(self.opcode, self.encoder(*(arg.validate(v) for arg, v in zip(self.args, values))))

    def schema(self):
        return {"description": self.description, "effect": "read" if self.query else "write",
                "evidence": "apk-derived; hardware verification pending",
                "input_schema": {"type": "object", "properties": {a.name: a.schema() for a in self.args},
                                 "required": [a.name for a in self.args], "additionalProperties": False}}


def number(name, minimum=0, maximum=255):
    return Argument(name, int, minimum, maximum)


def choice(name, *values):
    return Argument(name, type(values[0]), choices=values)


def u16(value):
    return value.to_bytes(2, "little")


def empty():
    return b""


def one(value):
    return bytes([value])


WEATHER_ICONS = tuple(f"{n}{period}" for period in ("d", "n")
                      for n in ("01", "02", "03", "04", "09", "10", "11", "13", "50"))
TOOLS = ("stopwatch", "scoreboard", "noise", "countdown")
KEYS = ("left", "right", "up", "down", "switch")


def countdown(enabled, minutes, seconds):
    if enabled and minutes == seconds == 0:
        raise ValueError("active countdown must be nonzero")
    return bytes([3, enabled, minutes, seconds])


def notification(code, text):
    data = text.encode("utf-8")
    if len(data) > 128:
        raise ValueError("notification must be at most 128 UTF-8 bytes")
    return bytes([code, len(data)]) + data


FEATURES = {
    "alarm-set": Feature("Set complete alarm record; raw mode/trigger/frequency fields", 0x43,
                         (number("index", 0, 9), number("enabled", 0, 1), number("hour", 0, 23),
                          number("minute", 0, 59), number("week_mask", 0, 127), number("mode"),
                          number("trigger_mode"), number("frequency_tenths", 0, 12799), number("volume", 0, 100)),
                         lambda index, enabled, hour, minute, week, mode, trigger, freq, vol:
                         Alarm(index, bool(enabled), hour, minute, week, mode, trigger, freq, vol).frame().payload),
    "planner-get": Feature("Read planner slot by raw APK index", 0x57,
                           (number("index"),), one, True),
    "notify": Feature("Send explicit notification with raw APK icon/type code", 0x50,
                      (number("code"), Argument("text", str)), notification),
    "firmware-get": Feature("Query firmware version (raw)", 0x97, (), lambda: bytes([0]), True),

    "tool-get": Feature("Read tool state (raw)", 0x71, (choice("tool", *TOOLS),),
                        lambda tool: one(TOOLS.index(tool)), True),
    "stopwatch": Feature("Start, stop or reset stopwatch", 0x72,
                         (choice("action", "stop", "start", "reset"),),
                         lambda action: bytes([0, ("stop", "start", "reset").index(action)])),
    "scoreboard": Feature("Set red/blue scoreboard and enabled flag", 0x72,
                          (number("enabled", 0, 1), number("red", 0, 999), number("blue", 0, 999)),
                          lambda enabled, red, blue: bytes([1, enabled]) + u16(red) + u16(blue)),
    "noise": Feature("Show or hide noise meter", 0x72, (choice("state", "on", "off"),),
                     lambda state: bytes([2, 1 if state == "on" else 2])),
    "countdown": Feature("Set countdown minutes and seconds", 0x72,
                         (number("enabled", 0, 1), number("minutes", 0, 59), number("seconds", 0, 59)),
                         countdown),
    "game-start": Feature("Select game by APK UI index 1..15", 0xA0, (number("game", 1, 15),),
                          lambda game: bytes([1, game])),
    "game-stop": Feature("Exit game", 0xA0, (), lambda: bytes([0, 0])),
    "key-down": Feature("Game key press", 0x17, (choice("key", *KEYS),),
                        lambda key: one(KEYS.index(key) + 1)),
    "key-up": Feature("Game key release", 0x21, (choice("key", *KEYS),),
                      lambda key: one(KEYS.index(key) + 1)),
    "track": Feature("Previous or next audio track", 0x12, (choice("direction", "previous", "next"),),
                     lambda direction: one(int(direction == "next"))),
    "audio-source": Feature("Select Bluetooth or microSD playback", 0x05, (choice("source", "bluetooth", "sd"),),
                            lambda source: one(0 if source == "bluetooth" else 3)),
    "sd-count": Feature("Read SD track count (raw)", 0x7D, (), empty, True),
    "sd-info": Feature("Read SD playback information (raw)", 0xB4, (), empty, True),
    "sd-track": Feature("Play SD track by device ID", 0x11, (number("id", 0, 65535),), u16),
    "sd-position": Feature("Set SD playback position (raw device units)", 0xB8,
                           (number("position", 0, 65535),), u16),
    "sd-mode": Feature("Set SD playback mode (raw mode ID)", 0xB9, (number("mode", 0, 255),), one),
    "sleep-mode": Feature("Set sleep mode", 0x79, (number("enabled", 0, 1),), one),
    "sleep-color": Feature("Set sleep RGB color", 0xAD, (number("red"), number("green"), number("blue")), lambda r, g, b: bytes([r, g, b])),
    "sleep-light": Feature("Set sleep light level", 0xAE, (number("level", 0, 100),), one),
    "power-off-set": Feature("Set delayed power-off raw timer (16-bit wire value)", 0xAB,
                             (number("timer", 0, 65535),), u16),
    "weather-now": Feature("Send current temperature and weather icon; not a weather service", 0x5F,
                           (number("temperature", -128, 127), choice("icon", *WEATHER_ICONS)),
                           lambda temp, icon: bytes([temp & 255, WEATHER_ICONS.index(icon) + 1])),
    "temperature-unit": Feature("Set display temperature unit (raw APK flag)", 0x2B,
                                (number("flag", 0, 1),), one),
}


def build_feature(name: str, *values) -> tuple[Frame, bool]:
    try:
        feature = FEATURES[name]
    except KeyError as exc:
        raise ValueError(f"unknown feature: {name}") from exc
    return feature.frame(*values), feature.query
