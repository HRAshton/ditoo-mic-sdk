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
