"""Typed readback of the APK NewMode settings layout."""
from .protocol import ProtocolError


def display_settings(data):
    if len(data)<20:
        raise ProtocolError("NewMode display status requires 20 data bytes")
    return {"mode":data[0],"raw_channel":data[1],"special_preset":data[2],
            "lighting":{"red":data[3],"green":data[4],"blue":data[5],
                        "brightness":data[6],"effect":data[7],"enabled":data[8]==1},
            "brightness":data[6],"visualizer":data[9],"raw_music_value":data[10],
            "clock":{"variant":data[11],"red":data[12],"green":data[13],"blue":data[14],
                     "face":data[15],"raw_flag":data[16],"humidity":data[17]==1,
                     "weather":data[18]==1,"number":data[19]==1},
            "raw_hex":data.hex(" ")}


def decode_power(data):
    if len(data)!=72:
        raise ProtocolError("expected nine eight-byte power schedule records")
    return [{"index":i,"enabled":row[0]==1,"mode":row[1],"hour":row[2],
             "minute":row[3],"week_mask":row[4],"red":row[5],"green":row[6],"blue":row[7]}
            for i in range(9) for row in [data[i*8:i*8+8]]]


def decode_sleep(data):
    if len(data)<10:
        raise ProtocolError("sleep scene requires ten data bytes")
    return {"minutes":data[0],"mode":data[1],"enabled":data[2]!=0,
            "frequency_tenths":data[3]+100*data[4],"volume":data[5],
            "red":data[6],"green":data[7],"blue":data[8],"light":data[9]}


def decode_celebration(data):
    if len(data)!=39 or data[0]>9:
        raise ProtocolError("invalid celebration record")
    try:
        title=data[7:].decode("utf-16-be").rstrip("\0")
    except UnicodeDecodeError as exc:
        raise ProtocolError("invalid celebration title encoding") from exc
    return {"index":data[0],"enabled":data[1]==1,"month":data[2],"day":data[3],
            "hour":data[4],"minute":data[5],"gif":data[6]==1,"title":title}
