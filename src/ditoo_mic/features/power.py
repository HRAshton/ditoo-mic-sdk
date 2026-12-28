"""power device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

def decode_power(data):
    if len(data)!=72:
        raise ProtocolError("expected nine eight-byte power schedule records")
    return [{"index":i,"enabled":row[0]==1,"mode":row[1],"hour":row[2],
             "minute":row[3],"week_mask":row[4],"red":row[5],"green":row[6],"blue":row[7]}
            for i in range(9) for row in [data[i*8:i*8+8]]]


COMMANDS = {
    "power-schedule-get": Feature("Read power schedules", 0x1F, (), lambda: bytes([0]), True, decoder=decode_power),
    "power-schedule-set": Feature("Set full power schedule", 0x1F,
                                  (number("index",0,8),binary("enabled"),number("mode"),number("hour",0,23),
                                   number("minute",0,59),number("week_mask",0,127),*rgb()),
                                  lambda *v: bytes([1,*v])),
    "power-channel-get": Feature("Query startup display channel", 0x8A, (), lambda: bytes([0]), True),
    "power-channel-set": Feature("Set startup channel (raw)", 0x8A, (number("channel"),), lambda v: bytes([1,v])),
    "energy-get": Feature("Query energy saving flag", 0xB3, (), empty, True),
    "energy-set": Feature("Set energy saving flag", 0xB2, (binary("enabled"),), one),
    "startup-voice-volume-get": Feature("Query startup voice volume", 0xBB,(),lambda: bytes([0,0]),True),
    "startup-voice-volume-set": Feature("Set startup voice volume", 0xBB,(number("volume",0,100),),
                                       lambda v: bytes([1,v])),
    "power-off-set": Feature("Set delayed power-off raw timer (16-bit wire value)", 0xAB,
                             (number("timer", 0, 65535),), u16),
}
