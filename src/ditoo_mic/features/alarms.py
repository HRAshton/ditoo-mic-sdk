"""alarms device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

from dataclasses import dataclass


@dataclass(frozen=True)
class Alarm:
    index: int
    enabled: bool
    hour: int
    minute: int
    week_mask: int
    mode: int
    trigger_mode: int
    frequency_tenths: int
    volume: int

    def frame(self):
        if type(self.enabled) is not bool:
            raise ValueError("enabled must be boolean")
        fields = [(self.index, 9), (self.hour, 23), (self.minute, 59),
                  (self.week_mask, 127), (self.mode, 255), (self.trigger_mode, 255),
                  (self.frequency_tenths, 12799), (self.volume, 100)]
        if any(type(n) is not int or not 0 <= n <= limit for n, limit in fields):
            raise ValueError("alarm field out of range")
        return Frame(0x43, bytes([self.index, int(self.enabled), self.hour, self.minute,
                                  self.week_mask, self.mode, self.trigger_mode,
                                  self.frequency_tenths % 100,
                                  self.frequency_tenths // 100, self.volume]))


def decode_alarms(data: bytes):
    """Ten 10-byte records for NewMode, rather than OldMode's three."""
    if len(data) != 100:
        raise ProtocolError("expected ten 10-byte alarm records")
    result = []
    for offset in range(0, len(data), 10):
        index, enabled, hour, minute, week, mode, trigger, lo, hi, volume = data[offset:offset+10]
        if enabled not in (0, 1):
            raise ProtocolError("invalid alarm enabled flag")
        # The app indexes records by position, not by the first byte.
        result.append(Alarm(offset // 10, bool(enabled), hour, minute, week,
                            mode, trigger, lo + 100 * hi, volume))
    return result


COMMANDS = {
    "alarm-voice": Feature("Record/play/stop custom alarm voice; explicit action",0x82,
                          (choice("action","record","play","stop"),number("index",0,9)),
                          lambda a,i: bytes([("record","play","stop").index(a),i])),
    "alarm-preview": Feature("Preview alarm sound", 0xA5,
                             (binary("enabled"),number("scene"),number("volume",0,100)),lambda *v: bytes(v)),
    "alarm-preview-volume": Feature("Set alarm preview volume", 0xA6,(number("volume",0,100),),one),
    "alarm-set": Feature("Set complete alarm record; raw mode/trigger/frequency fields", 0x43,
                         (number("index", 0, 9), number("enabled", 0, 1), number("hour", 0, 23),
                          number("minute", 0, 59), number("week_mask", 0, 127), number("mode"),
                          number("trigger_mode"), number("frequency_tenths", 0, 12799), number("volume", 0, 100)),
                         lambda index, enabled, hour, minute, week, mode, trigger, freq, vol:
                         Alarm(index, bool(enabled), hour, minute, week, mode, trigger, freq, vol).frame().payload),
}
