# Additional device commands

These operations are derived from build 650 of the official Android app.
All require hardware verification, and shared commands may be firmware-gated.
Use ditoo capabilities for argument schemas and COMMAND --help for exact syntax.

| Group | Commands | APK evidence |
| --- | --- | --- |
| Clock | clock-set, clock-format-get/set, clock-preview | CmdManager.E2/Y0/r3/F2, LightClockFragment |
| Lighting | light-set, button-light, visualizer, special-display, gallery-mode | CmdManager.A2/s2/D2/G2/y2, LightAuraFragment |
| LED text | led-text, led-text-slot | CmdManager.B1/C1 |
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
