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

from time import monotonic

def list_sd(self, start: int = 0, limit: int = 100):
    """Read one bounded page; 07 records followed by 14 end marker."""
    if type(start) is not int or type(limit) is not int or not 0 <= start <= 65535 or not 1 <= limit <= 128:
        raise ValueError("SD start must be 0..65535 and limit 1..128")
    # Some firmware does not answer the count query without a card.
    # Only return an empty list when presence is explicitly reported absent.
    presence = self.request(Frame(0x15))
    if not presence or presence[0] not in (0, 1):
        raise ProtocolError("invalid SD presence response")
    if presence[0] == 0:
        return {"count": 0, "tracks": [], "next_start": None}
    data = self.request(Frame(0x7D))
    if len(data) < 2:
        raise ProtocolError("missing SD track count")
    count = int.from_bytes(data[:2], "little")
    end = min(count, start + limit)
    if start >= end:
        return {"count": count, "tracks": [], "next_start": None}
    self.discard_buffered_frames()
    self.send(Frame(0x07, start.to_bytes(2, "little") + (end - 1).to_bytes(2, "little")))
    tracks = {}
    deadline = monotonic() + self.timeout
    for reply in self.read_frames(deadline, "device disconnected during SD listing"):
        if reply.opcode != 4 or len(reply.payload) < 2 or reply.payload[0] not in (0x07, 0x14):
            continue
        if reply.payload[1] != 0x55:
            raise ProtocolError("SD listing rejected")
        if reply.payload[0] == 0x14:
            if set(tracks) != set(range(start, end)):
                raise ProtocolError("SD listing ended before all requested IDs arrived")
            return {"count": count, "tracks": [{"id": i, "title": tracks[i]} for i in sorted(tracks)],
                    "next_start": end if end < count else None}
        item = reply.payload[2:]
        if len(item) < 4:
            raise ProtocolError("truncated SD track")
        index = int.from_bytes(item[:2], "little")
        length = int.from_bytes(item[2:4], "little")
        if index not in range(start, end) or len(item) != 4 + length or length % 2:
            raise ProtocolError("invalid SD track index or UTF-16 length")
        try:
            tracks[index] = item[4:].decode("utf-16-be")
        except UnicodeDecodeError as exc:
            raise ProtocolError("invalid SD track title") from exc
    raise TimeoutError("SD list completion marker not received")
