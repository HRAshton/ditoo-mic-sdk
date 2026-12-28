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

Experimental asset/font uploads require explicit opt-in. They may overwrite data and cannot be verified by a successful send alone. Do not include them in unattended hardware tests.

Recording or custom alarm voice capture must be explicitly authorized and performed without private audio. Never automate firmware upgrades or factory resets.

## Reporting results

Record model, firmware, OS, transport, command, packet and response where available, expected behavior and actual observation. Redact device identifiers and private audio. A timeout is not proof that a feature is unsupported, and a successful write is not proof of persistence.
