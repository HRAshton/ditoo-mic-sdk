# Device operations

Use `ditoo capabilities` for argument schemas and `ditoo COMMAND --help` for precise syntax. The operations below are implemented; physical verification and model-specific support remain pending. Unless noted, arguments are positional.

## Display and clock

| Command | Arguments / purpose |
| --- | --- |
| clock-set | face (0..13), red, green, blue, variant, flag, humidity, weather, number |
| clock-format-get / clock-format-set | query / raw 0 or 1 |
| clock-preview / clock-preview-get | enabled 0/1 / query |
| light-set | RGB, brightness (0..100), effect (0..4), enabled (0/1) |
| button-light | left / right / middle |
| visualizer / special-display | raw preset |
| gallery-mode | select gallery |
| visualizer-custom / visualizer-custom-get | raw index / query |
| led-text / led-speed / led-mode | text / speed / enabled |
| brightness-get | query |
| slot-select / slot-clear / slot-current | slot index / erase slot / query |
| slot-duration-get / slot-duration-set | query / raw LE16 interval |
| gif-duration / gif-speed | raw LE16 value |

Use display-settings before changing full clock or lighting records. RGB values are 0..255. Refer to [ASSETS.md](ASSETS.md) for uploading data.

## Audio and microphone

| Command | Arguments / purpose |
| --- | --- |
| audio-source / audio-source-get | bluetooth or sd / query |
| track | previous / next |
| sd-status / sd-count / sd-info | query |
| sd-track | track ID (0..65535) |
| sd-position / sd-mode | raw position / mode ID |
| save-volume-get / save-volume-set | query / enabled |
| song-name-get / song-name-set | query / enabled |
| song-name-style-get / song-name-style | query / speed, RGB |
| mixer-start / mixer-stop | none |
| mixer-track | track, sample, enabled |
| mixer-new | group, value |
| sound-control-get / sound-control-set | query / enabled |

SD listing returns count, tracks (id and title), and next_start for pagination. Partial lists fail rather than return success.

Karaoke voice modes: 0 singing idol, 1 EDM C, 2 EDM D, 3 popular, 4 host, 5 studio, 6 original, 7 robot, 8 child. Modes 1 and 2 are excluded for DitooMic5. Recording commands require microSD. The legacy `streaming` flag maps to the app's live/PC switch. Mode changes did not read back on the tested device.

## Power and settings

| Command | Arguments / purpose |
| --- | --- |
| name-set | UTF-8 name (1..255 bytes) |
| device-info / firmware-get | raw device information |
| auto-connect-get / auto-connect-set | query / enabled |
| energy-get / energy-set | query / enabled |
| eye-guard-get / eye-guard-set | query / enabled |
| power-off-get / power-off-set | query / raw 16-bit timer |
| power-channel-get / power-channel-set | query / raw startup channel |
| power-schedule-get | nine records |
| power-schedule-set | index (0..8), enabled, mode, hour, minute, week_mask, RGB |
| startup-voice-volume-get / startup-voice-volume-set | query / volume |

Flags generally accept 0 or 1; raw fields may depend on firmware. Do not infer timing units for raw intervals.

## Alarms, sleep and events

| Command | Arguments / purpose |
| --- | --- |
| alarm-set | index (0..9), enabled, hour, minute, week_mask, mode, trigger_mode, frequency_tenths, volume |
| alarm-preview | enabled, scene, volume |
| alarm-preview-volume | volume |
| alarm-voice | record / play / stop, index |
| sleep-mode / sleep-color / sleep-light | enabled / RGB / light |
| sleep-scene-get | read scene |
| sleep-scene | mode, enabled, frequency_tenths, volume, RGB, light |
| sleep-timer | minutes, followed by sleep-scene arguments |
| sleep-preview / sleep-preview-volume | enabled, scene, volume / volume |
| celebration-set | index (0..9), enabled, month, day, hour, minute, gif, title |
| celebration-list | read ten records |
| planner-get / planner-stop | read enabled state / stop |

Week mask uses bit 0 for Sunday through bit 6 for Saturday for alarm schedules. Full schedule writes overwrite the selected record; preserve fields not being changed. Frequency fields do not establish FM tuner support. Celebration titles accept up to 16 UTF-16 code units. Do not record without explicit consent.

## Weather and notifications

```sh
ditoo weather-now 20 01d
ditoo weather-forecast 2026-01-01T12:00:00 '[[20,"01d"],[18,"02d"]]'
ditoo notify 1 "Hello"
```

Weather values are supplied by the caller, not fetched by the SDK. Use temperatures in the device's configured display unit. Icons use 01,02,03,04,09,10,11,13,50 with d or n suffixes.

| Command | Arguments / purpose |
| --- | --- |
| weather-now | signed temperature (-128..127), icon |
| weather-forecast | ISO timestamp, JSON array of 1..255 temperature/icon pairs |
| weather-display-get / weather-display-set | query / five raw flags, interval |
| temperature-unit-get / temperature-unit | query / raw flag |
| notify | raw type, UTF-8 text (up to 128 bytes) |
| notification-preview | icon index |
| notification-reset | reset configuration |

## Games and utilities

| Command | Arguments |
| --- | --- |
| tool-get | stopwatch, scoreboard, noise or countdown |
| stopwatch | stop / start / reset |
| scoreboard | enabled, red (0..999), blue (0..999) |
| noise | on / off |
| countdown | enabled, minutes (0..59), seconds (0..59) |
| game-start / game-stop | index (1..15) / none |
| key-down / key-up | left / right / up / down / switch |

Always release game keys after pressing them. Use offline previews first for unfamiliar commands.
