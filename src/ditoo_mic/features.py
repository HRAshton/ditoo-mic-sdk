"""Additional APK-derived commands. See docs/PROTOCOL.md.

The command registry drives both library and CLI validation. Raw replies
remain raw until captured on hardware. No automatic retries of mutations.
"""
from dataclasses import dataclass
from datetime import datetime, date
import json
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


def ext(subcommand, *data):
    return bytes([subcommand, *data])


def binary(name):
    return number(name, 0, 1)


def rgb():
    return (number("red"), number("green"), number("blue"))


def name_payload(name):
    data = name.encode("utf-8")
    if not 1 <= len(data) <= 255 or "\0" in name:
        raise ValueError("device name must be 1..255 UTF-8 bytes without NUL")
    return bytes([len(data)]) + data


def led_text_payload(text):
    data = text.encode("utf-16-le")
    if len(data) > 510:
        raise ValueError("LED text exceeds 255 UTF-16 code units")
    return bytes([1, len(data)//2]) + data


def sleep_payload(mode, enabled, frequency, volume, red, green, blue, light):
    return bytes([mode, 255 if enabled else 0, frequency % 100, frequency // 100,
                  volume, red, green, blue, light])


SLEEP_ARGS = (number("mode"), binary("enabled"), number("frequency_tenths", 0, 12799),
              number("volume", 0, 100), *rgb(), number("light", 0, 100))


def celebration_payload(index,enabled,month,day,hour,minute,gif,title):
    # 2000 is a leap year, so Feb 29 is accepted as an annual date.
    date(2000,month,day)
    text=title.encode("utf-16-be")
    if len(text)>32 or "\0" in title:
        raise ValueError("celebration title exceeds 16 UTF-16 code units or contains NUL")
    return bytes([index,enabled,month,day,hour,minute,gif])+text.ljust(32,b"\0")


def forecast_payload(when, points_json):
    d=datetime.fromisoformat(when)
    points=json.loads(points_json)
    if not isinstance(points,list) or not 1<=len(points)<=255:
        raise ValueError("forecast requires 1..255 [temperature,icon] pairs")
    values=[]
    for point in points:
        if not isinstance(point,list) or len(point)!=2:
            raise ValueError("expected [temperature,icon]")
        temp,icon=point
        if type(temp) is not int or not -128<=temp<=127 or icon not in WEATHER_ICONS:
            raise ValueError("invalid forecast point")
        values.extend([temp&255,WEATHER_ICONS.index(icon)+1])
    return u16(d.year)+bytes([d.month,d.day,d.hour,d.minute,len(points),*values,0,0,0])


FEATURES = {
    "celebration-set": Feature("Set annual celebration slot with title",0x54,
                               (number("index",0,9),binary("enabled"),number("month",1,12),
                                number("day",1,31),number("hour",0,23),number("minute",0,59),
                                binary("gif"),Argument("title",str)),celebration_payload),
    "weather-forecast": Feature("Send caller-provided forecast; JSON [temperature,icon] pairs",0x5D,
                                (Argument("when",str),Argument("points_json",str)),forecast_payload),
    "weather-display-set": Feature("Set five raw weather display flags and interval LE16",0x5E,
                                   (number("mode1"),number("mode2"),number("mode3"),
                                    number("mode4"),number("mode5"),number("interval",0,65535)),
                                   lambda a,b,c,d,e,t: bytes([a,b,c,d,e])+u16(t)),
    "sleep-scene-get": Feature("Read complete sleep scene",0xA2,(),empty,True),
    "notification-preview": Feature("Preview notification icon (app index)",0x50,
                                    (number("index",0,254),),lambda i: one(i+int(i>=8))),
    "alarm-voice": Feature("Record/play/stop custom alarm voice; explicit action",0x82,
                          (choice("action","record","play","stop"),number("index",0,9)),
                          lambda a,i: bytes([("record","play","stop").index(a),i])),
    "led-mode": Feature("Start/stop LED movie mode",0x6E,(binary("enabled"),),one),
    "visualizer-custom": Feature("Select custom rhythm animation (raw index)",0xB6,
                                 (number("index",0,254),),one),
    "visualizer-custom-get": Feature("Read custom rhythm selection",0xB6,(),lambda: bytes([255]),True),
    "clock-preview-get": Feature("Read clock preview flag",0x26,(),lambda: bytes([255]),True),

    "clock-set": Feature("Set complete clock configuration; face 0..13", 0x45,
                         (number("face", 0, 13), *rgb(), number("variant"), binary("flag"),
                          binary("humidity"), binary("weather"), binary("number")),
                         lambda face,r,g,b,variant,flag,h,w,n: bytes([0,variant,face,flag,h,w,n,r,g,b])),
    "clock-format-get": Feature("Query clock format flag", 0x2D, (), lambda: bytes([255]), True),
    "clock-format-set": Feature("Set raw 12/24-hour flag", 0x2D, (binary("flag"),), one),
    "clock-preview": Feature("Set clock preview flag", 0x26, (binary("enabled"),), one),
    "light-set": Feature("Set display lighting RGB, brightness and effect", 0x45,
                         (*rgb(), number("brightness",0,100), number("effect",0,4), binary("enabled")),
                         lambda r,g,b,l,e,on: bytes([1,r,g,b,l,e,on,0,0,0])),
    "button-light": Feature("Keyboard light selection", 0x23, (choice("selection","left","right","middle"),),
                            lambda v: one(("left","right","middle").index(v))),
    "visualizer": Feature("Select music visualizer by raw preset", 0x45, (number("preset"),),
                          lambda v: bytes([4,v])+bytes(8)),
    "special-display": Feature("Select special display preset", 0x45, (number("preset"),),
                               lambda v: bytes([3,v])),
    "gallery-mode": Feature("Select device gallery channel", 0x45, (), lambda: bytes([2])),
    "led-text": Feature("Send LED text (device font support required)", 0x86,
                        (Argument("text",str),), led_text_payload),
    "led-speed": Feature("Set LED scrolling speed (raw APK byte)", 0x86, (number("speed",1,255),), lambda i: bytes([0,i])),
    "slot-select": Feature("Select saved channel", 0xBD, (number("slot",0,254),), lambda i: ext(0x17,i)),
    "slot-current": Feature("Query active saved channel", 0xBD, (), lambda: ext(0x17,255), True),
    "slot-clear": Feature("Erase selected saved channel", 0xBD, (number("slot",0,254),), lambda i: ext(0x16,i)),
    "slot-duration-get": Feature("Read saved channel interval (raw LE16)", 0xBD, (), lambda: ext(0x15), True),
    "slot-duration-set": Feature("Set saved channel interval (raw LE16)", 0xBD, (number("duration",0,65535),),
                                 lambda v: ext(0x14)+u16(v)),
    "gif-duration": Feature("Set GIF play duration (raw LE16)", 0xBD, (number("duration",0,65535),),
                            lambda v: ext(0x1B)+u16(v)),
    "gif-speed": Feature("Set GIF speed (raw LE16)", 0x16, (number("speed",0,65535),), u16),
    "name-set": Feature("Set Bluetooth device name", 0x75, (Argument("name",str),), name_payload),
    "brightness-get": Feature("Read brightness", 0x31, (), empty, True),
    "device-info": Feature("Read extended device information (raw)", 0xBD, (), lambda: ext(0x2B,0), True),
    "audio-source-get": Feature("Query work mode", 0x13, (), empty, True),
    "sd-status": Feature("Query microSD presence", 0x15, (), empty, True),
    "temperature-unit-get": Feature("Query temperature flag", 0x2B, (), lambda: bytes([255]), True),
    "power-schedule-get": Feature("Read power schedules", 0x1F, (), lambda: bytes([0]), True),
    "power-schedule-set": Feature("Set full power schedule", 0x1F,
                                  (number("index",0,8),binary("enabled"),number("mode"),number("hour",0,23),
                                   number("minute",0,59),number("week_mask",0,127),*rgb()),
                                  lambda *v: bytes([1,*v])),
    "power-channel-get": Feature("Query startup display channel", 0x8A, (), lambda: bytes([0]), True),
    "power-channel-set": Feature("Set startup channel (raw)", 0x8A, (number("channel"),), lambda v: bytes([1,v])),
    "save-volume-get": Feature("Query save-volume flag", 0xBD, (), lambda: ext(0x19,255), True),
    "save-volume-set": Feature("Set save-volume flag", 0xBD, (binary("enabled"),), lambda v: ext(0x19,v)),
    "auto-connect-get": Feature("Query firmware auto-connect flag", 0xBD, (), lambda: ext(0x1A,255), True),
    "auto-connect-set": Feature("Set firmware auto-connect flag", 0xBD, (binary("enabled"),), lambda v: ext(0x1A,v)),
    "energy-get": Feature("Query energy saving flag", 0xB3, (), empty, True),
    "energy-set": Feature("Set energy saving flag", 0xB2, (binary("enabled"),), one),
    "eye-guard-get": Feature("Query eye protection flag", 0x22, (), lambda: bytes([255]), True),
    "eye-guard-set": Feature("Set eye protection flag", 0x22, (binary("enabled"),), one),
    "sound-control-get": Feature("Query sound control flag", 0xA8, (), empty, True),
    "sound-control-set": Feature("Set sound control flag", 0xA7, (binary("enabled"),), one),
    "song-name-get": Feature("Query song display flag", 0x83, (), lambda: bytes([255]), True),
    "song-name-set": Feature("Set song display flag", 0x83, (binary("enabled"),), one),
    "song-name-style-get": Feature("Query lyric display style", 0xBD, (), lambda: ext(0x1C,0), True),
    "song-name-style": Feature("Set lyric speed and RGB", 0xBD, (number("speed"),*rgb()),
                               lambda speed,r,g,b: ext(0x1C,1,speed,r,g,b)),
    "sleep-scene": Feature("Set sleep scene, raw mode/frequency", 0x41, SLEEP_ARGS, sleep_payload),
    "sleep-timer": Feature("Set sleep timer, raw mode/frequency", 0x40, (number("minutes"),*SLEEP_ARGS),
                           lambda minutes,*v: bytes([minutes])+sleep_payload(*v)),
    "sleep-preview": Feature("Preview sleep sound", 0xA3,
                             (binary("enabled"),number("scene"),number("volume",0,100)),lambda *v: bytes(v)),
    "sleep-preview-volume": Feature("Set sleep preview volume", 0xA4,(number("volume",0,100),),one),
    "alarm-preview": Feature("Preview alarm sound", 0xA5,
                             (binary("enabled"),number("scene"),number("volume",0,100)),lambda *v: bytes(v)),
    "alarm-preview-volume": Feature("Set alarm preview volume", 0xA6,(number("volume",0,100),),one),
    "startup-voice-volume-get": Feature("Query startup voice volume", 0xBB,(),lambda: bytes([0,0]),True),
    "startup-voice-volume-set": Feature("Set startup voice volume", 0xBB,(number("volume",0,100),),
                                       lambda v: bytes([1,v])),
    "mixer-start": Feature("Start firmware mixer", 0x6A,(),lambda: bytes([0,0,1])),
    "mixer-stop": Feature("Stop firmware mixer", 0x6A,(),lambda: bytes([0,0,0])),
    "mixer-track": Feature("Set raw firmware mixer track/sample", 0x6A,
                           (number("track"),number("sample"),binary("enabled")),lambda *v: bytes(v)),
    "mixer-new": Feature("Set newer mixer group/value", 0xBC,(number("group"),number("value")),lambda *v: bytes(v)),
    "notification-reset": Feature("Reset notification configuration", 0x84,(),empty),
    "weather-display-get": Feature("Query weather display configuration", 0x73,(),empty,True),

    "alarm-set": Feature("Set complete alarm record; raw mode/trigger/frequency fields", 0x43,
                         (number("index", 0, 9), number("enabled", 0, 1), number("hour", 0, 23),
                          number("minute", 0, 59), number("week_mask", 0, 127), number("mode"),
                          number("trigger_mode"), number("frequency_tenths", 0, 12799), number("volume", 0, 100)),
                         lambda index, enabled, hour, minute, week, mode, trigger, freq, vol:
                         Alarm(index, bool(enabled), hour, minute, week, mode, trigger, freq, vol).frame().payload),
    "planner-get": Feature("Read planner enabled state", 0x57, (), lambda: bytes([0]), True),
    "planner-stop": Feature("Disable active planner", 0x57, (), lambda: bytes([1])),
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
