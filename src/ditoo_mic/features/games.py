"""games device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

KEYS = ("left", "right", "up", "down", "switch")


COMMANDS = {
    "game-start": Feature("Select game by APK UI index 1..15", 0xA0, (number("game", 1, 15),),
                          lambda game: bytes([1, game])),
    "game-stop": Feature("Exit game", 0xA0, (), lambda: bytes([0, 0])),
    "key-down": Feature("Game key press", 0x17, (choice("key", *KEYS),),
                        lambda key: one(KEYS.index(key) + 1)),
    "key-up": Feature("Game key release", 0x21, (choice("key", *KEYS),),
                      lambda key: one(KEYS.index(key) + 1)),
}
