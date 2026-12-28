"""Device asset envelopes for NewMode 16x16, APK-derived and experimental."""
from ...protocol import Frame


def single_asset(opcode, prefix, encoded):
    if not 1 <= len(encoded) <= 65532 - len(prefix) - 2:
        raise ValueError("asset outside single-frame length limit")
    return Frame(opcode, bytes(prefix)+len(encoded).to_bytes(2,"little")+encoded)


def chunked_asset(opcode, prefix, encoded):
    if not 1 <= len(encoded) <= 51200:
        raise ValueError("asset outside 256 indexed 200-byte chunks")
    size = len(encoded).to_bytes(2,"little")
    return [Frame(opcode,bytes(prefix)+size+bytes([i//200])+encoded[i:i+200])
            for i in range(0,len(encoded),200)]


def planner_asset(encoded, *, count, index, start_hour, start_minute, end_hour, end_minute,
                  voice, play_mode, week_mask):
    limits = ((count,255),(index,254),(start_hour,23),(start_minute,59),
              (end_hour,23),(end_minute,59),(play_mode,255),(week_mask,127))
    if any(type(v) is not int or not 0 <= v <= limit for v,limit in limits) or not 0 <= index < count:
        raise ValueError("invalid planner record")
    if type(voice) is not bool:
        raise ValueError("voice must be boolean")
    header = [count,index,start_hour,start_minute,end_hour,end_minute,0,int(voice),play_mode,week_mask]
    return [single_asset(0x56,header,encoded)]


def indexed_asset(kind,index,encoded):
    if type(index) is not int or not 0 <= index <= 254:
        raise ValueError("invalid asset index")
    if kind == "notification":
        return [single_asset(0x3C,[index+int(index>=8)],encoded)]
    opcodes={"alarm":0x51,"celebration":0x55,"visualizer":0xB7}
    if kind not in opcodes:
        raise ValueError("unknown asset kind")
    return chunked_asset(opcodes[kind],[index],encoded)


def boot_asset(enabled,encoded):
    if type(enabled) is not bool:
        raise ValueError("enabled must be boolean")
    return chunked_asset(0x52,[int(enabled)],encoded)
