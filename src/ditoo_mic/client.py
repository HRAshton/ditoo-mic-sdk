"""Public SDK facade, shared by direct and daemon backends."""
from datetime import datetime
from .backend import DeviceBackend, DirectBackend
from .commands import Command, KaraokeConfig, RecordAction, clock, extended, level, record
from .protocol import Frame, ProtocolError
from .features.alarms import Alarm, decode_alarms
from .features.display import PixelFrame, image_packet, animation_packets, design_mode, clock_mode, encode_slot_animation
from .features import build_feature, decode_response
from .features.basic import decode_status, decode_volume
from .features.karaoke import decode_mic, decode_recording
from .domains import DomainAPI, DisplayAPI, ClockAPI, LightingAPI, AudioAPI, KaraokeAPI, AlarmAPI, PowerAPI
from .features.display.commands import display_settings
from .features.power import decode_power
from .features.sleep import decode_sleep
from .features.lighting import led_font_packets
from .transport import Transport


class DeviceAPI:
    def __init__(self, backend: DeviceBackend):
        self.backend = backend
        self.display = DisplayAPI(self, "display")
        self.clock = ClockAPI(self, "clock")
        self.lighting = LightingAPI(self, "lighting")
        self.audio = AudioAPI(self, "audio")
        self.karaoke = KaraokeAPI(self, "karaoke")
        self.alarms = AlarmAPI(self, "alarms")
        self.power = PowerAPI(self, "power")
        self.sleep = DomainAPI(self, "sleep")
        self.planner = DomainAPI(self, "planner")
        self.celebrations = DomainAPI(self, "celebrations")
        self.weather = DomainAPI(self, "weather")
        self.notifications = DomainAPI(self, "notifications")
        self.games = DomainAPI(self, "games")
        self.tools = DomainAPI(self, "tools")
        self.settings = DomainAPI(self, "settings")

    @property
    def model(self):
        return self.backend.model

    def __enter__(self):
        self.backend.__enter__()
        return self

    def __exit__(self, *exc):
        return self.backend.__exit__(*exc)

    def send(self, frame):
        return self.backend.send(frame)

    def request(self, frame):
        return self.backend.request(frame)

    def show_packets(self, frames, *, switch=True):
        return self.backend.show_packets(frames, switch=switch)

    def list_sd(self, start=0, limit=100):
        return self.backend.list_sd(start, limit)

    def list_celebrations(self):
        return self.backend.list_celebrations()

    def save_encoded_animation(self, encoded, slot, *, allow_experimental=False):
        return self.backend.save_encoded_animation(encoded, slot, allow_experimental=allow_experimental)

    def send_assets(self, frames, *, allow_experimental=False):
        return self.backend.send_assets(frames, allow_experimental=allow_experimental)

    def get_karaoke(self) -> KaraokeConfig:
        return KaraokeConfig.from_response(self.feature("karaoke-get"))

    def set_karaoke(self, config: KaraokeConfig) -> None:
        self.send(config.frame(self.model))

    def recording(self, action: RecordAction) -> bytes | None:
        frame = record(action)
        if action == RecordAction.STATUS:
            return self.request(frame)
        self.send(frame)
        return None

    def get_mic_status(self) -> bytes:
        return self.feature("mic-status")

    def get_volume(self) -> int:
        decoded = decode_volume(self.feature("volume-get"))
        if decoded is None:
            raise ProtocolError("missing volume")
        return decoded["volume"]

    def set_volume(self, value: int) -> None:
        self.feature("volume-set", value)

    def set_brightness(self, value: int) -> None:
        self.feature("brightness", value)

    def set_time(self, when: datetime) -> None:
        self.send(clock(when))

    def show_clock(self):
        self.feature("clock")

    def show_image(self, frame: PixelFrame, *, switch=True):
        self.show_packets([image_packet(frame)], switch=switch)

    def show_animation(self, frames, *, switch=True):
        self.show_packets(animation_packets(frames), switch=switch)

    def get_display_status(self):
        data = self.feature("display-status")
        result = decode_status(data)
        if result is None:
            raise ProtocolError("display response too short")
        return {**result, "raw_hex": data.hex(" ")}

    def get_alarm(self):
        return self.feature("alarm-get")

    def get_auto_power_off(self):
        return self.feature("power-off-get")

    def get_sleep_mode(self):
        return self.feature("sleep-get")

    def feature(self, name: str, *values) -> bytes | None:
        """Execute a validated registry feature; writes are not ACK-confirmed."""
        frame, query = build_feature(name, *values, model=self.model)
        if query:
            return self.request(frame)
        self.send(frame)
        return None

    def get_alarms(self):
        return decode_alarms(self.get_alarm())

    def set_alarm(self, alarm: Alarm):
        self.send(alarm.frame())

    def get_display_settings(self):
        return self.execute("display-settings")

    def get_power_schedules(self):
        return self.execute("power-schedule-get")

    def save_animation(self,frames,slot,*,allow_experimental=False):
        return self.save_encoded_animation(encode_slot_animation(frames),slot,
                                           allow_experimental=allow_experimental)

    def get_sleep_scene(self):
        return self.execute("sleep-scene-get")

    def show_led_text(self,text,glyphs,*,speed=3,allow_experimental=False):
        return self.send_assets(led_font_packets(text,glyphs,speed),
                                allow_experimental=allow_experimental)

    def recording_state(self):
        data=self.recording(RecordAction.STATUS)
        if not data:
            raise ProtocolError("missing recording state")
        return decode_recording(data)

    def mic_state(self):
        data=self.get_mic_status()
        if not data:
            raise ProtocolError("missing microphone status")
        return decode_mic(data)


    def execute(self, name, *values):
        """Execute a registered command and decode known response fields.

        Unverified/undecoded responses remain bytes. Writes return None,
        not an acknowledgement. feature() retains the original raw contract.
        """
        result = self.feature(name, *values)
        if result is None:
            return None
        decoded = decode_response(name, result)
        return result if decoded is None else decoded


class Client(DeviceAPI):
    """Direct, single-owner SDK client; existing constructor retained."""
    def __init__(self, transport: Transport, *, model="DitooMic", timeout=5):
        super().__init__(DirectBackend(transport, model=model, timeout=timeout))
        self.transport = transport
        self.timeout = timeout
