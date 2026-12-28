"""notifications device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

def notification(code, text):
    data = text.encode("utf-8")
    if len(data) > 128:
        raise ValueError("notification must be at most 128 UTF-8 bytes")
    return bytes([code, len(data)]) + data


COMMANDS = {
    "notification-preview": Feature("Preview notification icon (app index)",0x50,
                                    (number("index",0,254),),lambda i: one(i+int(i>=8))),
    "notification-reset": Feature("Reset notification configuration", 0x84,(),empty),
    "notify": Feature("Send explicit notification with raw APK icon/type code", 0x50,
                      (number("code"), Argument("text", str)), notification),
}
