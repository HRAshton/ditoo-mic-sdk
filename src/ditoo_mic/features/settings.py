"""settings device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

def name_payload(name):
    data = name.encode("utf-8")
    if not 1 <= len(data) <= 255 or "\0" in name:
        raise ValueError("device name must be 1..255 UTF-8 bytes without NUL")
    return bytes([len(data)]) + data


COMMANDS = {
    "name-set": Feature("Set Bluetooth device name", 0x75, (Argument("name",str),), name_payload),
    "device-info": Feature("Read extended device information (raw)", 0xBD, (), lambda: ext(0x2B,0), True),
    "auto-connect-get": Feature("Query firmware auto-connect flag", 0xBD, (), lambda: ext(0x1A,255), True),
    "auto-connect-set": Feature("Set firmware auto-connect flag", 0xBD, (binary("enabled"),), lambda v: ext(0x1A,v)),
    "eye-guard-get": Feature("Query eye protection flag", 0x22, (), lambda: bytes([255]), True),
    "eye-guard-set": Feature("Set eye protection flag", 0x22, (binary("enabled"),), one),
    "sound-control-get": Feature("Query sound control flag", 0xA8, (), empty, True),
    "sound-control-set": Feature("Set sound control flag", 0xA7, (binary("enabled"),), one),
    "firmware-get": Feature("Query firmware version (raw)", 0x97, (), lambda: bytes([0]), True),
}
