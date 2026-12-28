# Additional device commands

These operations are derived from build 650 of the official Android app.
All require hardware verification, and shared commands may be firmware-gated.
Use ditoo capabilities for argument schemas and COMMAND --help for exact syntax.

| Group | Commands | APK evidence |
| --- | --- | --- |
| Clock | clock-set, clock-format-get/set, clock-preview | CmdManager.E2/Y0/r3/F2, LightClockFragment |
| Lighting | light-set, button-light, visualizer, special-display, gallery-mode | CmdManager.A2/s2/D2/G2/y2, LightAuraFragment |
| LED text | led-text, led-speed, led-mode | CmdManager.B1/C1/g1; D3.c.D/F |
| Saved channels | slot-select/current/clear/duration-get/duration-set, gif-duration, gif-speed | CmdManager.q1/u/g/v/X1/S1 |
| Device | name-set, brightness-get, device-info, audio-source-get, sd-status, temperature-unit-get | CmdManager.B0/M/y/s0/V0 |
| Power | power-schedule-get/set, power-channel-get/set, startup-voice-volume-get/set | CmdManager.f0/C0/g0/W2/S0/I1 |
| Settings | save-volume-get/set, auto-connect-get/set, energy-get/set, eye-guard-get/set, sound-control-get/set, song-name-get/set, song-name-style-get/style | LightSettingsFragment and CmdManager |
| Sleep | sleep-scene, sleep-timer, sleep-preview, sleep-preview-volume | SleepViewModel.e/f, CmdManager.F0/G0 |
| Alarm | alarm-preview, alarm-preview-volume | CmdManager.w0/x0 |
| DJ mixer | mixer-start/stop/track/new | MixDeviceCmd, CmdManager.L2/K2 |
| Other | notification-reset, weather-display-get, planner-get, planner-stop | CmdManager.l1, SPP_GET_NET_TEMP_DISP_INFO, PlannerMainFragment |

Clock face indices are 0..13 (ClockDitooMic); clock-set takes face, RGB,
raw variant, flag, humidity, weather, number. Full record writes may replace
prior settings. Lighting takes RGB, brightness, effect and enabled.
Slot-clear erases saved channel contents. The app maintains its inventory
locally; it is not a device list endpoint. LED text uses UTF-16LE; the
vendor app can send custom font data separately, so arbitrary fonts are not
guaranteed. Raw flags, intervals and scene IDs remain deliberately raw.

Power schedule uses index, enabled, mode, hour, minute, week mask, RGB.
Sleep uses mode, enabled, frequency (tenths), volume, RGB, light, with
minutes as the first parameter for sleep-timer. The frequency field is
present in the shared payload and does not imply an FM tuner.

Correction: planner opcode 57 00 reads the enabled state; 57 01 disables
the current planner. It does not read individual slots.


## Additional configuration

- celebration-set INDEX ENABLED MONTH DAY HOUR MINUTE GIF TITLE: 54 with
  seven bytes and 32 bytes UTF-16BE title, padded with zeros. CmdManager.I2,
  SendModel.d and MemorialGetInfo. The CLI validates month/day and title length.
- celebration-list: 53 empty; ten 39-byte records, each containing its index.
  The SDK accepts a complete set only; no partial response counts as success.
- weather-forecast ISO_TIMESTAMP JSON_PAIRS: 5D, year LE16, month/day/hour/minute,
  count, signed temperature and icon pairs, three trailing zero bytes.
  CmdManager.N2 and WeatherModel.sendTempChange. No weather service calls.
- weather-display-set MODE1 MODE2 MODE3 MODE4 MODE5 INTERVAL: 5E, five raw
  values and LE16 interval (CmdManager.E1).
- sleep-scene-get: A2 empty; duration/mode/enable/base100 frequency/volume/RGB/light
  from u.java and SleepViewModel.
- notification-preview INDEX: 50 one byte with reserved icon 8 skipped (CmdManager.b0).
- alarm-voice record|play|stop INDEX: 82 action 0/1/2 + slot; record only with consent.
- led-mode ENABLED: 6E flag. led-speed sets scrolling speed, not slot selection.
- visualizer-custom INDEX: B6 index; FF query. CmdManager.a2/Q.
