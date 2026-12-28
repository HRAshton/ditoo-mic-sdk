# Testing and hardware verification

## Offline

Install with pip install -e ".[all,mcp]". Run:

```sh
python -m unittest discover -s tests -v
ditoo test
ditoo --dry-run solid ff0000
ditoo --dry-run countdown 1 5 30
```

Unit tests cover framing, validation and pixel encoding. Integration tests exercise CLI, registry, mocked persistent sessions, failed writes, radio process arguments, actual loopback daemon authentication and shutdown, and multi-frame SD listing. GitHub Actions runs on pull requests only (Windows, Linux,
macOS across Python 3.11–3.13). CI does not validate Bluetooth hardware.

## Physical device / E2E

Use your own paired speaker, close the phone app and select the correct
device with -s or register its port using connect. Confirm model/firmware/OS,
and note the port or RFCOMM channel without publishing private identifiers.

```sh
ditoo devices -l
ditoo doctor --hardware
ditoo test --hardware > hardware-report.json
ditoo test --hardware --interactive --feature display
```

The hardware suite performs read-only display, volume, playback, mic, karaoke,
alarm, sleep and power queries by default. Interactive brightness tests
verify readback and restore the original value; display tests require an
initial clock view and explicit consent before replacing the display.
Restore operations can fail on disconnect; inspect results. Recording and
streaming are always skipped. Failures are reported rather than treated
as proof that a feature is unsupported.

Manual checks (use dry-run first, restore prior settings where possible):

| Feature | Procedure | Verify |
| --- | --- | --- |
| Connection | connect; devices; display-status; disconnect; display-status | auto reconnect and valid status |
| Display | solid ff0000; image sprite.png; animation demo.gif; clock | visual color, image, loop and clock |
| Audio | volume-get; volume-set 20; track next | audible change and readback; restore original volume |
| Karaoke | karaoke-get; karaoke-set with all prior flags and changed mode | audible effect; restore config |
| Tools | stopwatch start/stop; countdown 1 0 10; scoreboard 1 2 3; noise on/off | display and timing; exit to clock |
| Games | game-start 1; key-down left; key-up left; game-stop | game selection and movement |
| SD | sd-count; sd-info; sd-list; sd-track ID | known card/track; restore audio source |
| Sleep | sleep-mode; sleep-color; sleep-light | known prior settings and visible change |
| Weather | weather-now 20 01d | icon/temperature match configured units |
| Radio | choose Bluetooth audio output; radio play URL; radio stop | actual station audio; stop |
| Recording | only with explicit consent, microSD and no private audio; record start/stop/play/stop-playback | recording and playback; do not publish audio |

Do not use the automated suite for recording, firmware updates, factory resets,
or persistent slot uploads. Export JSON output, record observations separately
and report firmware-specific discrepancies. A successful packet transmission
without readback is not proof the device applied it.

## Remaining verification limits

Persistent 8C animation transfer and planner writes are experimental and require hardware verification; native macOS transport is not implemented. Alarm setters, SD listing and explicit notifications are APK-derived and require hardware verification. Do not
guess these payloads based on shared opcode names. Internet radio is host audio,
not native FM. Windows generic COM devices require one-time registration.

For v0.5, compare display-settings and power-schedule-get against the official app. Test persistent transfers only on an expendable slot and verify persistence by power cycling; record ACK/resend behavior. See ASSETS.md. No physical verification is claimed.

Do not automate alarm-voice recording. Check celebration-list against the app, then configure an expendable annual date slot and restore the original. Verify forecast and LED scrolling with caller-provided inputs.

LED font upload: supply original 16x16 glyph data as 32-byte hex strings in a JSON object keyed by decimal UTF-16 units. Preview with `ditoo --dry-run led-font-text A --glyphs glyphs.json`; live use requires `--experimental`. Compare scrolling output and speed with the app. No proprietary font resources are bundled.

## Test layout

`tests/unit/` contains validation/encoding and registry checks; `tests/integration/` contains CLI, mocked device/session, multi-response and real local IPC tests. Both are discovered by `python -m unittest discover -s tests -v`. Physical-device checks remain opt-in via `ditoo test --hardware`.
