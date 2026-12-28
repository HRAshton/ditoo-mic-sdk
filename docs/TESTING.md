# Testing

## Automated tests

```sh
python -m pip install -e ".[all,mcp]"
python -m unittest discover -s tests -v
ditoo test
```

| Location | Coverage |
| --- | --- |
| tests/unit/ | Command specs, validation, pixel and binary formats |
| tests/integration/ | CLI, mocked transport, session synchronization, multi-response queries, local IPC, registry and host audio |

GitHub Actions runs on pull requests only, with cancellation of superseded runs. The matrix covers Linux, Windows and macOS, Python 3.11–3.13. Tests do not require physical Bluetooth hardware.

## Hardware verification

Pair the speaker, close competing device-control applications and identify the correct target. Record the OS, model and firmware version if available.

```sh
ditoo devices -l
ditoo doctor --hardware
ditoo test --hardware > hardware-report.json
ditoo test --hardware --interactive --feature display
```

Hardware checks are opt-in and read-only by default. The interactive suite requests consent before display and brightness changes. Brightness is restored and verified where possible; image/animation checks require an initial clock view and return to clock. Inspect restoration results after disconnects. Recording and streaming are excluded from automation.

## Manual checks

Use dry-run first. Read and retain original settings before mutation.

| Area | Verification |
| --- | --- |
| Connection | Connect, display-status, disconnect, display-status; verify reconnection |
| Display | Solid color, image, animated GIF and clock; visually confirm |
| Clock/lighting | Read display-settings; change selected fields and restore |
| Audio | Volume readback, playback and track controls; restore volume/source |
| Karaoke | Query settings, change a voice mode, listen and restore |
| SD | List a known card, verify titles/IDs and play a known track |
| Tools/games | Check stopwatch, countdown, scores, noise and press/release keys |
| Alarms/power/sleep | Read configuration and use an expendable schedule; restore |
| Celebrations/planner | Verify schedule behavior with an expendable entry |
| Weather | Verify supplied temperatures, icons and unit configuration |
| Notifications/LED | Verify text, icon, glyphs and scroll speed |
| Host radio | Select speaker output, play a real stream, stop |
| Stored assets | Use expendable slots, inspect after power cycle and capture resend behavior |

## Local E2E evidence

The local hardware runner requires an explicitly selected outgoing SPP port.
It queries registered reads, checks SD and celebration listing, and writes a
local JSON report without storing raw device identifiers or titles.
The runner exits with status 1 when any check errors or mismatches, after
writing the report. Skipped and visual-confirmation checks are reported separately.

~~~powershell
python scripts/hardware_e2e.py --port COM8 --report reports/hardware-main.json
python scripts/hardware_e2e.py --port COM8 --reversible --settings --display --report reports/hardware-main.json
~~~

The optional flags test brightness, volume, clock format, temperature units,
save-volume and karaoke settings with restoration attempts. Display checks
send a temporary image and animation, then restore clock mode. Inspect the
report for restoration failures. Visual appearance and audible effects still
require an observer. The runner excludes persistent assets, schedules,
recording and streaming.

On the Windows DitooMic connection tested in December 2026, brightness,
volume, clock format, temperature units and save-volume matched readback and
restored. Karaoke mode changes did not match readback, even after a delay.
Image and animation were sent and clock mode was restored. The SDK reports
scoped evidence in command schemas. Raw query responses alone do not verify
all field meanings. The model was assumed to be DitooMic and firmware could
not be identified.

The device reported no microSD card. SD listing now returns an empty page
when absence is confirmed. A populated card remains untested. Device-info,
eye-guard and firmware queries timed out. Auto-connect responded once and
timed out on a later run. These results do not establish lack of support on
other firmware.

The supplied Divoom Android 3.8.50 build 650 decompilation was consulted for
the query builders and sound-control field order. The karaoke wire order is
original sound, lower background, live/PC mode, then voice preset. The
legacy SDK `streaming` field represents the live/PC switch.

The extended runner verified energy, startup voice volume, a disabled alarm,
a disabled power schedule, scoreboard, noise, clock color and lighting
readbacks with restoration. Sound-control and disabled sleep-scene changes
did not match readback. During the game, LED text and notification sequence,
the user saw a start screen and an Instagram-like logo. Gameplay remains
unconfirmed. An isolated `HELLO 123` LED text test showed no text.

~~~powershell
python scripts/extended_hardware_e2e.py --port COM8 --allow-writes --report reports/extended-hardware.json
python scripts/transient_hardware_e2e.py --port COM8 --allow-writes --restore-slot 0 --report reports/transient-hardware.json
~~~

A two-frame heart uploaded to slot 0 displayed correctly, as confirmed by
the user. After an off/on cycle, slot 0 was selected without reuploading and
the user confirmed the blinking heart again. The upload overwrites that slot.
The opt-in runner is `scripts/slot0_hardware_e2e.py`. Recording was
authorized for three seconds but skipped because the device reported no
microSD card. Other stored assets remain unverified.

Experimental asset/font uploads require explicit opt-in. They may overwrite data and cannot be verified by a successful send alone. Do not include them in unattended hardware tests.

Recording or custom alarm voice capture must be explicitly authorized and performed without private audio. Never automate firmware upgrades or factory resets.

## Reporting results

Record model, firmware, OS, transport, command, packet and response where available, expected behavior and actual observation. Redact device identifiers and private audio. A timeout is not proof that a feature is unsupported, and a successful write is not proof of persistence.
