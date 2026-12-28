"""audio device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError



COMMANDS = {
    "audio-source-get": Feature("Query work mode", 0x13, (), empty, True),
    "sd-status": Feature("Query microSD presence", 0x15, (), empty, True, decoder=lambda data: {"present": data[0]==1} if data else None),
    "save-volume-get": Feature("Query save-volume flag", 0xBD, (), lambda: ext(0x19,255), True),
    "save-volume-set": Feature("Set save-volume flag", 0xBD, (binary("enabled"),), lambda v: ext(0x19,v)),
    "song-name-get": Feature("Query song display flag", 0x83, (), lambda: bytes([255]), True),
    "song-name-set": Feature("Set song display flag", 0x83, (binary("enabled"),), one),
    "song-name-style-get": Feature("Query lyric display style", 0xBD, (), lambda: ext(0x1C,0), True),
    "song-name-style": Feature("Set lyric speed and RGB", 0xBD, (number("speed"),*rgb()),
                               lambda speed,r,g,b: ext(0x1C,1,speed,r,g,b)),
    "mixer-start": Feature("Start firmware mixer", 0x6A,(),lambda: bytes([0,0,1])),
    "mixer-stop": Feature("Stop firmware mixer", 0x6A,(),lambda: bytes([0,0,0])),
    "mixer-track": Feature("Set raw firmware mixer track/sample", 0x6A,
                           (number("track"),number("sample"),binary("enabled")),lambda *v: bytes(v)),
    "mixer-new": Feature("Set newer mixer group/value", 0xBC,(number("group"),number("value")),lambda *v: bytes(v)),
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
}
