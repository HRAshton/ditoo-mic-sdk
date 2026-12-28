"""planner device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError



COMMANDS = {
    "planner-get": Feature("Read planner enabled state", 0x57, (), lambda: bytes([0]), True, decoder=lambda data: {"enabled": bool(data[0])} if data else None),
    "planner-stop": Feature("Disable active planner", 0x57, (), lambda: bytes([1])),
}
