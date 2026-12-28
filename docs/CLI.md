# CLI contract (v0.2)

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
