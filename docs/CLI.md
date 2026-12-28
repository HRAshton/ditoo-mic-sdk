# CLI contract (v0.5)

Usage: `ditoo [global options] COMMAND [arguments]`. Place global options before the command.

| Option | Meaning |
| --- | --- |
| --address | Classic device MAC; defaults to DITOO_ADDRESS |
| --port | Outgoing SPP COM port, defaults to DITOO_PORT; mutually exclusive with address/selector |
| --channel | RFCOMM channel; if omitted, resolve with SDP |
| --timeout | Socket timeout seconds, default 5 |
| --model | DitooMic (default) or DitooMic5 |
| --dry-run | Encode only; no device connection |

`ditoo capabilities` returns versioned JSON with implemented commands, effects and argument hints. `ditoo COMMAND --help` provides exact argument syntax. Help is human-readable; other command results are JSON.

| Command | Arguments |
| --- | --- |
| capabilities | none |
| ports | none; optional serial dependency |
| solid | RRGGBB |
| image | path [--resize] |
| animation | path [--resize] |
| clock | none |
| slot-preview | path --slot N; always offline, encoded blob input |
| alarm-get | none |
| sleep-get | none |
| power-off-get | none |
| mic-status | none |
| karaoke-get | none |
| karaoke-set | --streaming 0/1 --original 0/1 --lower-background 0/1 --mode 0..8 |
| record | status, start, stop, play, stop-playback |
| volume-get | none |
| volume-set | 0..100 |
| brightness | 0..100 |
| playback-get | none |
| playback-set | 0 or 1 |
| display-status | none |
| time-set | ISO 8601 wall-clock datetime |

The 0..100 level limits are SDK validation policy, not a firmware guarantee. Time is sent as provided without timezone conversion.

## Machine use

```json
{"command":"mic-status","ok":true,"packet_hex":"01 05 00 bd 20 00 e2 00 02","status":"dry-run"}
```

- dry-run: packet only.
- response: response_hex contains data after the acknowledgement header (and extended subcommand if applicable).
- sent: acknowledged=false; OS accepted the write, firmware confirmation unknown.
- errors: ok=false, error and type; no automatic retries.

Exit codes: 0 success (including a send or dry run), 2 invalid arguments, 3 transport/timeout, 4 protocol failure. Other unhandled failures use Python's normal error exit. Use JSON parser rather than matching human text.

For AI agents: discover commands, validate model, preview packet, obtain authorization for mutations, send once and verify by querying when possible. Do not interpret undocumented response bytes as confirmed device state. MCP and formal tool schemas are future work; use subprocess argv rather than shell interpolation.

Display commands emit packets_hex (array) including the design-mode switch. slot-preview emits packet_hex (array); it never connects. Image files require the images extra. The port and address options are mutually exclusive, including environment defaults. Unset a stale environment variable before switching transports.


## Additional device operations

Global options precede command. All arguments below are positional; use
`--dry-run` to encode without connecting. `capabilities` includes JSON
input_schema for the following feature registry commands.

| Command | Arguments |
| --- | --- |
| tool-get | stopwatch / scoreboard / noise / countdown |
| stopwatch | stop / start / reset |
| scoreboard | enabled (0/1), red (0..999), blue (0..999) |
| noise | on / off |
| countdown | enabled (0/1), minutes (0..59), seconds (0..59) |
| game-start | game index 1..15 |
| game-stop | none |
| key-down / key-up | left / right / up / down / switch |
| track | previous / next |
| audio-source | bluetooth / sd |
| sd-count / sd-info | none; raw replies |
| sd-track | id (0..65535) |
| sd-position | raw position (0..65535) |
| sd-mode | raw mode ID (0..255) |
| sleep-mode | enabled (0/1) |
| sleep-color | red, green, blue (0..255 each) |
| sleep-light | level (0..100) |
| power-off-set | raw timer (0..65535); unit unverified |
| weather-now | signed temperature (-128..127), weather icon (01d..50n from supported set) |
| temperature-unit | raw flag 0/1 |
| discover | list paired Linux Bluetooth devices, no active scan |
| sdp | MAC address; query Linux SPP channels |

Raw timer, SD position/mode and temperature unit values require knowledge
of the device configuration; no semantic unit is assumed. For games send
a corresponding key-up after key-down. Both display-status and volume-get
include decoded data when the expected response fields are present; the
raw response is retained.

## Packaging

Install via pipx or build a local binary as described in README. Optional
MCP setup is in [MCP.md](MCP.md).


## Device management and daemon

Global flags: -s / --serial MAC|COM|alias, --no-server (direct connection).
Explicit --address, --port, -s, and positional device selection are mutually
exclusive; unset conflicting DITOO_ADDRESS/DITOO_PORT environment defaults.
Model is discovered when possible, otherwise DitooMic. Explicit --model overrides.

| Command | Arguments |
| --- | --- |
| devices | -l optional; JSON always detailed |
| connect | optional device; probes and saves local registration |
| disconnect | optional device; closes cached connection |
| reconnect | optional device; closes/reopens |
| forget | optional device; removes registration and aliases |
| alias | NAME DEVICE |
| get-state | cached connected/offline |
| wait-for-device | --wait seconds (default 30) |
| start-server / kill-server | none |
| logcat | recent metadata, no raw packet/recording content |
| version | package version |
| doctor | --hardware optional |
| test | --hardware, --interactive, --feature all/display/audio/mic/tools |
| radio | play URL / stop / status |

Live commands start the server automatically. Dry-run device operations remain
offline and do not start it. The server uses a private Unix socket on Linux/macOS and loopback TCP on Windows (127.0.0.1:47653). DITOO_SERVER_PORT explicitly selects loopback TCP on any OS. Both endpoints use mutual HMAC challenge-response (authentication and integrity, not encryption); the reusable key in ~/.ditoo/server.key-v2 is never sent. DITOO_HOME must be private (0700 on POSIX, private user ACL on Windows). Stop an older daemon with its original CLI before upgrading. One server per port; no
remote exposure or WSL bridge. Connections are serialized; failed writes
are never retried automatically. Cached connected is not a live guarantee;
use display-status or doctor --hardware to probe. The core Client drains prior write ACKs with a distinct read barrier before a query, for both direct and daemon use. This relies on ordered firmware replies; reconnect after a failed barrier. Requests have authenticated deadlines and expired queued operations are rejected before dispatch. An already-started device operation is not cancellable and a timeout does not prove it did not execute.

The server logs opcode/action and timestamps, not raw payloads or stream URLs.
The CLI keeps JSON stdout; interactive prompts go to stderr. Hardware test
failures return exit 4. Radio status indicates the player process is running,
not that audio is audible. Radio needs mpv on the host PATH at server startup.


Additional structured operations:

| Command | Arguments |
| --- | --- |
| alarm-get | none; decoded records if response is exactly 100 bytes |
| alarm-set | index 0..9, enabled 0/1, hour, minute, week_mask, raw mode, raw trigger, frequency_tenths, volume |
| sd-list | --start 0..65535, --limit 1..128 (default 100) |
| notify | raw type code 0..255, text (max 128 UTF-8 bytes) |
| planner-get | none; reads enabled state |
| firmware-get | none; raw reply |

Alarm-set overwrites all fields of the selected slot. Preserve fields you
do not intend to change. SD-list returns count, tracks [{id,title}] and
next_start (null for last page); incomplete pages return protocol errors.
The dry-run shows the preliminary count request without reading hardware.

## Device configuration and native assets

See [SETTINGS.md](SETTINGS.md) and [ASSETS.md](ASSETS.md). The command registry supplies exact positional schemas; use capabilities and command --help. Planner-get no longer accepts a slot index: 57 00 queries the planner enabled state, 57 01 stops it. Experimental uploads require --experimental for live sends.

Celebration-list reads all ten records; celebration-set writes annual date/time, title and GIF flag. The old planner-get INDEX syntax has been removed. For weather-forecast, provide a timestamp and JSON list of [temperature,icon] pairs. See SETTINGS.md for exact wire fields.
