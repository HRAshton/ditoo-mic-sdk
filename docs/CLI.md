# Command-line interface

```text
ditoo [global options] COMMAND [arguments]
```

Global options precede the command. Use `ditoo --help` for command discovery, `ditoo COMMAND --help` for arguments and `ditoo capabilities` for machine-readable command metadata.

## Connection options

| Option | Description |
| --- | --- |
| `-s, --serial` | MAC address, serial port or registered alias |
| `--address` | Bluetooth MAC; defaults to DITOO_ADDRESS |
| `--port` | Outgoing SPP port; defaults to DITOO_PORT |
| `--channel` | RFCOMM channel; otherwise resolve via SDP |
| `--model` | DitooMic or DitooMic5; otherwise infer from device identity or use DitooMic |
| `--timeout` | Device timeout in seconds; default 5 |
| `--no-server` | Direct connection for device operations |
| `--dry-run` | Encode supported commands without Bluetooth |

Use one device selector. Environment defaults also count as selectors. Explicitly unset conflicting environment variables.

## Device management

| Command | Purpose |
| --- | --- |
| devices [-l] | Paired or registered candidates and cached connection state |
| connect [DEVICE] | Connect, probe and register |
| disconnect [DEVICE] | Release connection, retain registration |
| reconnect [DEVICE] | Reopen connection |
| forget [DEVICE] | Remove registration and aliases, not OS pairing |
| alias NAME DEVICE | Assign alias to registered device |
| get-state | Cached state |
| wait-for-device [--wait SECONDS] | Wait for a responding device; default 30 seconds |
| start-server / kill-server | Manage local server |
| logcat | Recent server events, opcode and timestamp metadata |
| discover | Linux paired-device discovery |
| sdp MAC | Linux SPP channel discovery |
| ports | List serial ports |
| version | Package version |

One recognized paired or registered candidate is selected automatically. Multiple candidates require explicit selection. A cached connection is not proof of device liveness; use `display-status` or `doctor --hardware`.

## Device operations

| Command | Arguments |
| --- | --- |
| solid | RRGGBB |
| image / animation | PATH [--resize] |
| clock | none |
| display-status / display-settings | none |
| brightness / volume-set | integer 0..100 |
| volume-get | none |
| playback-get | none |
| playback-set | 0 or 1 |
| time-set | ISO 8601 wall-clock datetime |
| mic-status / karaoke-get | none |
| karaoke-set | --streaming 0/1 --original 0/1 --lower-background 0/1 --mode 0..8 |
| record | status, start, stop, play, stop-playback |
| alarm-get / sleep-get / power-off-get | none |
| sd-list | [--start 0..65535] [--limit 1..128] |
| celebration-list | none |
| firmware-get | none |

Other positional device commands are described in [SETTINGS.md](SETTINGS.md). Image, animation and asset operations are described in [ASSETS.md](ASSETS.md).

The 0..100 limits are SDK validation ranges, not verified percentages. The time setter uses supplied wall-clock fields without timezone conversion. Recording requires a suitable microSD card.

## JSON and exit codes

Normal results and handled errors use JSON on stdout. Help is human-readable; interactive prompts go to stderr.

```sh
ditoo --dry-run mic-status
```

```json
{"command":"mic-status","ok":true,"packet_hex":"01 05 00 bd 20 00 e2 00 02","status":"dry-run"}
```

| Result | Meaning |
| --- | --- |
| dry-run | Offline encoded request |
| response | response_hex contains bytes after the ACK header and extended subcommand; data includes decoded fields when available |
| sent | Request sent; acknowledged=false does not establish firmware success |
| transfer-sent | Experimental slot transfer completed on the host; saved_verified=false |
| ok=false | Handled error with error and type |

Multi-packet display and asset commands use packets_hex. Offline slot-preview uses packet_hex as an array. Management and diagnostic commands return operation-specific JSON.

| Exit | Meaning |
| --- | --- |
| 0 | Success, including dry-run or unconfirmed send |
| 2 | Invalid argument |
| 3 | Transport or timeout error |
| 4 | Protocol error or failed diagnostic checks |

Use subprocess argument arrays, parse JSON and inspect the result fields. Do not automatically retry a failed write. Query the device when possible to verify mutations.

## Local server

The default endpoint is a private Unix socket on Linux/macOS and loopback TCP at 127.0.0.1:47653 on Windows. The daemon authenticates both directions with HMAC challenge-response. It serializes device operations, rejects expired queued requests and does not automatically repeat mutations. An operation already dispatched cannot necessarily be cancelled.

| Environment variable | Purpose |
| --- | --- |
| DITOO_ADDRESS | Default Bluetooth MAC |
| DITOO_PORT | Default serial port |
| DITOO_HOME | Data directory; defaults to ~/.ditoo |
| DITOO_SERVER_PORT | Override endpoint with loopback TCP port |

Keep the data directory private (0700 on POSIX, private user ACL on Windows). The authentication key remains local; IPC authenticates messages but does not encrypt them. Stop the daemon before using direct transport. Event logs exclude raw payloads and stream URLs.

## Diagnostics

```sh
ditoo doctor [--hardware]
ditoo test
ditoo test --hardware --feature mic
ditoo test --hardware --interactive --feature display
```

The test feature selector accepts all, display, audio, mic and tools. See [TESTING.md](TESTING.md).

## Host audio

Install mpv and select the speaker as the system Bluetooth audio output. Supply a direct HTTP(S) stream URL:

```sh
ditoo radio play https://example.org/live
ditoo radio status
ditoo radio stop
```

Replace the example URL with a real stream. The daemon manages the player process and stops it on shutdown. Status reports process state, not audible output. This is host-side internet radio, not device FM control.
