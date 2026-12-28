"""Discoverable domain views over the shared device API.

Domain views never own a transport, session, or independent command registry.
"""
from datetime import datetime
from .features import DOMAIN_COMMANDS
from .features.display import PixelFrame
from .commands import KaraokeConfig, RecordAction
from .features.alarms import Alarm


class DomainAPI:
    def __init__(self, device, domain):
        self._device = device
        self._domain = domain

    @property
    def commands(self) -> tuple[str, ...]:
        return tuple(DOMAIN_COMMANDS[self._domain])

    def execute(self, command, *args):
        if command not in DOMAIN_COMMANDS[self._domain]:
            raise ValueError(f"{command!r} is not a {self._domain} command")
        return self._device.execute(command, *args)


class DisplayAPI(DomainAPI):
    def show_image(self, frame: PixelFrame, *, switch=True):
        return self._device.show_image(frame, switch=switch)

    def show_animation(self, frames, *, switch=True):
        return self._device.show_animation(frames, switch=switch)

    def save_animation(self, frames, slot, *, allow_experimental=False):
        return self._device.save_animation(frames, slot, allow_experimental=allow_experimental)

    def get_status(self):
        return self._device.get_display_status()

    def set_brightness(self, value: int):
        return self._device.set_brightness(value)


class ClockAPI(DomainAPI):
    def show(self):
        return self._device.show_clock()

    def set_time(self, when: datetime):
        return self._device.set_time(when)

    def configure(self, face, red, green, blue, variant, flag, humidity, weather, number):
        """Write the entire clock record; preserve fields you do not intend to change."""
        return self.execute("clock-set",face,red,green,blue,variant,flag,humidity,weather,number)

    def set_format(self, flag: int):
        return self.execute("clock-format-set",flag)


class LightingAPI(DomainAPI):
    def configure(self, red, green, blue, brightness, effect, enabled):
        return self.execute("light-set",red,green,blue,brightness,effect,enabled)

    def show_text(self, text: str):
        return self.execute("led-text",text)


class AudioAPI(DomainAPI):
    def get_volume(self) -> int:
        return self._device.get_volume()

    def set_volume(self, value: int):
        return self._device.set_volume(value)

    def set_playback(self, state: int):
        return self.execute("playback-set",state)

    def list_sd(self, start=0, limit=100):
        return self._device.list_sd(start,limit)


class KaraokeAPI(DomainAPI):
    def get(self) -> KaraokeConfig:
        return self._device.get_karaoke()

    def set(self, config: KaraokeConfig):
        return self._device.set_karaoke(config)

    def recording(self, action: RecordAction):
        return self._device.recording(action)

    def mic_state(self):
        return self._device.mic_state()


class AlarmAPI(DomainAPI):
    def list(self) -> list[Alarm]:
        return self._device.get_alarms()

    def set(self, alarm: Alarm):
        return self._device.set_alarm(alarm)


class PowerAPI(DomainAPI):
    def get_schedules(self):
        return self._device.get_power_schedules()
