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
from .basic import COMMANDS as basic_commands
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

COMMAND_SPECS = _merge(FEATURES, basic_commands)


def build_feature(name: str, *values, model="DitooMic"):
    try:
        spec = COMMAND_SPECS[name]
    except KeyError as exc:
        raise ValueError(f"unknown feature: {name}") from exc
    return spec.frame(*values, model=model), spec.is_query(*values)


def decode_response(name, data):
    return COMMAND_SPECS[name].decode(data)


DOMAIN_COMMANDS = {
    "clock": _merge(clock_commands, {n:basic_commands[n] for n in ("clock","time-set")}),
    "lighting": lighting_commands,
    "display": _merge(display_commands_commands, {n:basic_commands[n] for n in ("brightness","display-status","display-settings")}),
    "audio": _merge(audio_commands, {n:basic_commands[n] for n in ("volume-get","volume-set","playback-get","playback-set")}),
    "karaoke": {n:basic_commands[n] for n in ("mic-status","karaoke-get","karaoke-set","record")},
    "alarms": _merge(alarms_commands, {"alarm-get":basic_commands["alarm-get"]}),
    "sleep": _merge(sleep_commands, {"sleep-get":basic_commands["sleep-get"]}),
    "power": _merge(power_commands, {"power-off-get":basic_commands["power-off-get"]}),
    "planner": planner_commands,
    "celebrations": celebrations_commands,
    "weather": weather_commands,
    "notifications": notifications_commands,
    "games": games_commands,
    "tools": tools_commands,
    "settings": settings_commands,
}

# Publish scoped evidence through both the SDK registry and CLI schemas.
from dataclasses import replace
from ..evidence import COMMAND_EVIDENCE

for _name, _evidence in COMMAND_EVIDENCE.items():
    _spec = replace(COMMAND_SPECS[_name], evidence=_evidence)
    COMMAND_SPECS[_name] = _spec
    if _name in FEATURES:
        FEATURES[_name] = _spec
    for _domain in DOMAIN_COMMANDS.values():
        if _name in _domain:
            _domain[_name] = _spec
