# CLI contract (v0.3)

Usage: `ditoo [global options] COMMAND [arguments]`. Place global options before the command.

| Option | Meaning |
| --- | --- |
| --address | Classic device MAC; defaults to DITOO_ADDRESS |
| --port | Outgoing SPP COM port, defaults to DITOO_PORT; mutually exclusive with address |
| --channel | RFCOMM channel, default 1 |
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
