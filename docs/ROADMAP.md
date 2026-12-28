# Roadmap

## Milestone 1: foundation (this branch)

- Pure protocol codec and frame reader.
- Injectable synchronous transport; native RFCOMM backend.
- Mic, karaoke, recording and selected shared command builders.
- CLI dry-run, JSON, offline capability discovery and unit tests.
- Preserve original repository license.

## Milestone 2: device verification

Test on DitooMic first, then DitooMic5. Record model, firmware, OS, RFCOMM channel, packet hex, reply and observed behavior; redact addresses and personal recordings.

1. Pair via OS, discover channel, confirm mic-status and karaoke-get.
2. Compare response header and checksum against actual frames.
3. Read volume/display/playback before any mutation.
4. Test low brightness and volume; restore original state.
5. Read karaoke configuration, change only a single voice mode, read back, restore.
6. With explicit consent and a microSD card, test start/stop/play/stop-playback recording.
7. Verify error behavior for disconnect, timeout, unsolicited frames and invalid config.
8. Confirm DitooMic5 preset exclusions and record any firmware differences.

## Milestone 3: display SDK

Investigate SPP_SET_BOX_COLOR, SPP_SET_BOX_MODE, NewAniSendMode2020 and app encoder classes. Implement validated 16x16 RGB palette/index encoding, animation chunking, ACK pacing, image import and clock presets. Do not assume older 0x49 transfers match DitooMic's 2020 animation path.

## Milestone 4: remaining features

Alarm, sleep, planner, lighting/buttons, SD music browser, game controls, weather, timer, scoreboard and notifications. Separate app-side features (e.g. atmosphere audio) from firmware operations.

## Milestone 5: integrations

Linux SDP discovery; native macOS and Windows transports; optional Pillow rendering; typed response schemas; MCP server exposing allowlisted operations; packaging via pipx and optionally native executables. Consider a persistent local bridge for multiple integrations, with one connection owner and explicit authorization.
