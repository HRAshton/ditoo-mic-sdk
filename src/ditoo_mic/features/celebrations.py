"""celebrations device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

from datetime import date

def celebration_payload(index,enabled,month,day,hour,minute,gif,title):
    # 2000 is a leap year, so Feb 29 is accepted as an annual date.
    date(2000,month,day)
    text=title.encode("utf-16-be")
    if len(text)>32 or "\0" in title:
        raise ValueError("celebration title exceeds 16 UTF-16 code units or contains NUL")
    return bytes([index,enabled,month,day,hour,minute,gif])+text.ljust(32,b"\0")

def decode_celebration(data):
    if len(data)!=39 or data[0]>9:
        raise ProtocolError("invalid celebration record")
    try:
        title=data[7:].decode("utf-16-be").rstrip("\0")
    except UnicodeDecodeError as exc:
        raise ProtocolError("invalid celebration title encoding") from exc
    return {"index":data[0],"enabled":data[1]==1,"month":data[2],"day":data[3],
            "hour":data[4],"minute":data[5],"gif":data[6]==1,"title":title}


COMMANDS = {
    "celebration-set": Feature("Set annual celebration slot with title",0x54,
                               (number("index",0,9),binary("enabled"),number("month",1,12),
                                number("day",1,31),number("hour",0,23),number("minute",0,59),
                                binary("gif"),Argument("title",str)),celebration_payload),
}

from time import monotonic

def list_celebrations(self):
    """Read all ten 53 records; the APK completes on record index 9."""
    self._synchronize()
    self.pending.clear()
    self.send(Frame(0x53))
    records={}
    deadline=monotonic()+self.timeout
    while monotonic()<deadline:
        if not self.pending:
            chunk=self.transport.recv(4096)
            if not chunk:
                raise OSError("device disconnected during celebration query")
            self.pending.extend(self.reader.feed(chunk))
        while self.pending:
            reply=self.pending.popleft()
            if reply.opcode!=4 or len(reply.payload)<2 or reply.payload[0]!=0x53:
                continue
            if reply.payload[1]!=0x55:
                raise ProtocolError("celebration query rejected")
            record=decode_celebration(reply.payload[2:])
            records[record["index"]]=record
            if len(records)==10:
                return [records[i] for i in range(10)]
    raise TimeoutError("incomplete celebration query")
