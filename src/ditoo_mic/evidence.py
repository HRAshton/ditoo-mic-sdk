"""Observed behavior on one Windows DitooMic connection.

These labels describe the scope of the local hardware run. An ACK alone
does not establish the meaning of every response field or write behavior.
"""

_RESPONSES = """
clock-preview-get clock-format-get visualizer-custom-get slot-current
slot-duration-get brightness-get audio-source-get sd-status save-volume-get
song-name-get song-name-style-get sd-info sleep-scene-get power-schedule-get
power-channel-get energy-get startup-voice-volume-get planner-get
 temperature-unit-get weather-display-get sound-control-get
display-settings display-status alarm-get power-off-get sleep-get mic-status
karaoke-get volume-get playback-get tool-get
""".split()

COMMAND_EVIDENCE = {
    name: "DitooMic/Windows: response observed; field semantics may need validation"
    for name in _RESPONSES
}
COMMAND_EVIDENCE.update({
    "brightness": "DitooMic/Windows: changed and restored with brightness readback",
    "volume-set": "DitooMic/Windows: changed and restored with volume readback",
    "clock-format-set": "DitooMic/Windows: changed and restored with flag readback",
    "temperature-unit": "DitooMic/Windows: changed and restored with flag readback",
    "save-volume-set": "DitooMic/Windows: changed and restored with flag readback",
    "auto-connect-get": "DitooMic/Windows: response observed once; later probe timed out",
    "energy-set": "DitooMic/Windows: flag changed and restored with readback",
    "startup-voice-volume-set": "DitooMic/Windows: volume changed and restored with readback",
    "alarm-set": "DitooMic/Windows: disabled alarm edited and restored with readback",
    "power-schedule-set": "DitooMic/Windows: disabled schedule edited and restored with readback",
    "scoreboard": "DitooMic/Windows: disabled scoreboard score changed and restored",
    "noise": "DitooMic/Windows: on/off readback and restoration matched",
    "clock-set": "DitooMic/Windows: clock color changed and restored with readback",
    "light-set": "DitooMic/Windows: lighting color changed and restored with readback",
    "slot-select": "DitooMic/Windows: slot 0 selected and blinking heart visually confirmed",
    "game-start": "DitooMic/Windows: user saw a start screen during the test sequence; gameplay unverified",
    "notify": "DitooMic/Windows: user saw an Instagram-like logo during the test sequence",
    "led-text": "DitooMic/Windows: text did not appear in the isolated test",
    "clock": "DitooMic/Windows: clock mode read back after display test",
    "record": "DitooMic/Windows: status action responded; other actions unverified",
})
