"""Karaoke response decoding and voice types."""
from dataclasses import asdict
from ..commands import KaraokeConfig, RecordAction, VoiceMode


def decode_karaoke(data):
    return asdict(KaraokeConfig.from_response(data))


def decode_recording(data):
    if not data:
        return None
    return {"code":data[0],"state":{1:"recording",2:"playing",3:"idle"}.get(data[0],"unknown")}


def decode_mic(data):
    return {"code":data[0],"warning":data[0]==0} if data else None
