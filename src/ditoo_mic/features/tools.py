"""tools device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

TOOLS = ("stopwatch", "scoreboard", "noise", "countdown")

def countdown(enabled, minutes, seconds):
    if enabled and minutes == seconds == 0:
        raise ValueError("active countdown must be nonzero")
    return bytes([3, enabled, minutes, seconds])


COMMANDS = {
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
}
