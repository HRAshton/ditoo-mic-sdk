"""Domain registries assembled into the stable command lookup."""
from ..protocol.registry import Argument, Feature, ArgumentSpec, CommandSpec, number, choice, binary, rgb, ext, u16, empty, one
from .clock import COMMANDS as clock_commands
from .lighting import COMMANDS as lighting_commands
from .display.commands import COMMANDS as display_commands_commands
from .audio import COMMANDS as audio_commands
from .alarms import COMMANDS as alarms_commands
from .sleep import COMMANDS as sleep_commands
from .power import COMMANDS as power_commands
from .planner import COMMANDS as planner_commands
from .celebrations import COMMANDS as celebrations_commands
from .weather import COMMANDS as weather_commands
from .notifications import COMMANDS as notifications_commands
from .games import COMMANDS as games_commands
from .tools import COMMANDS as tools_commands
from .settings import COMMANDS as settings_commands
from .weather import WEATHER_ICONS, forecast_payload
from .tools import TOOLS, countdown
from .games import KEYS
from .sleep import SLEEP_ARGS, sleep_payload
from .celebrations import celebration_payload
from .notifications import notification
from .lighting import led_text_payload
from .settings import name_payload


def _merge(*groups):
    result = {}
    for group in groups:
        if result.keys() & group.keys():
            raise RuntimeError("duplicate feature names")
        result.update(group)
    return result

FEATURES = _merge(clock_commands, lighting_commands, display_commands_commands, audio_commands, alarms_commands, sleep_commands, power_commands, planner_commands, celebrations_commands, weather_commands, notifications_commands, games_commands, tools_commands, settings_commands)


def build_feature(name: str, *values, model="DitooMic"):
    try:
        spec = FEATURES[name]
    except KeyError as exc:
        raise ValueError(f"unknown feature: {name}") from exc
    return spec.frame(*values, model=model), spec.is_query(*values)
