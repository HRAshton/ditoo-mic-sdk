"""weather device commands."""
from ..protocol.registry import Argument, Feature, number, choice, binary, rgb, u16, empty, one, ext
from ..protocol import Frame, ProtocolError

from datetime import datetime
import json

WEATHER_ICONS = tuple(f"{n}{period}" for period in ("d", "n")
                      for n in ("01", "02", "03", "04", "09", "10", "11", "13", "50"))

def forecast_payload(when, points_json):
    d=datetime.fromisoformat(when)
    points=json.loads(points_json)
    if not isinstance(points,list) or not 1<=len(points)<=255:
        raise ValueError("forecast requires 1..255 [temperature,icon] pairs")
    values=[]
    for point in points:
        if not isinstance(point,list) or len(point)!=2:
            raise ValueError("expected [temperature,icon]")
        temp,icon=point
        if type(temp) is not int or not -128<=temp<=127 or icon not in WEATHER_ICONS:
            raise ValueError("invalid forecast point")
        values.extend([temp&255,WEATHER_ICONS.index(icon)+1])
    return u16(d.year)+bytes([d.month,d.day,d.hour,d.minute,len(points),*values,0,0,0])


COMMANDS = {
    "weather-forecast": Feature("Send caller-provided forecast; JSON [temperature,icon] pairs",0x5D,
                                (Argument("when",str),Argument("points_json",str)),forecast_payload),
    "weather-display-set": Feature("Set five raw weather display flags and interval LE16",0x5E,
                                   (number("mode1"),number("mode2"),number("mode3"),
                                    number("mode4"),number("mode5"),number("interval",0,65535)),
                                   lambda a,b,c,d,e,t: bytes([a,b,c,d,e])+u16(t)),
    "temperature-unit-get": Feature("Query temperature flag", 0x2B, (), lambda: bytes([255]), True),
    "weather-display-get": Feature("Query weather display configuration", 0x73,(),empty,True),
    "weather-now": Feature("Send current temperature and weather icon; not a weather service", 0x5F,
                           (number("temperature", -128, 127), choice("icon", *WEATHER_ICONS)),
                           lambda temp, icon: bytes([temp & 255, WEATHER_ICONS.index(icon) + 1])),
    "temperature-unit": Feature("Set display temperature unit (raw device flag)", 0x2B,
                                (number("flag", 0, 1),), one),
}
