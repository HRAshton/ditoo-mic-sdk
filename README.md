# DitooMic SDK

Unofficial, Python 3.11+ (no mandatory third-party dependencies) library and JSON CLI for Divoom DitooMic / DitooMic5. BSD-2-Clause. This is an early protocol implementation, not a hardware-certified release.

## Install

```sh
python -m venv .venv
source .venv/bin/activate
pip install -e .
ditoo --help
ditoo capabilities
```

Alternatively use `python -m ditoo_mic` or `pipx install .`. No PyPI publication is implied.

## Offline first

```sh
ditoo --dry-run mic-status
ditoo --dry-run karaoke-set --streaming 0 --original 1 --lower-background 0 --mode 6
ditoo --dry-run brightness 35
```

Dry-run encodes packets without connecting or changing any device. JSON goes to stdout; inspect the exit code and status field.

## Connect (Linux first)

Pair your own DitooMic using the OS Bluetooth UI or BlueZ's bluetoothctl. Classic RFCOMM is distinct from BLE. Choose the Bluetooth Classic address (often advertised as DitooMic-Audio); confirm the Serial Port Profile channel with SDP, e.g. `sdptool browse AA:BB:CC:DD:EE:FF` if available. Channel 1 is a configurable starting point, not guaranteed. Close the official app if it holds the connection.

```sh
export DITOO_ADDRESS=AA:BB:CC:DD:EE:FF
ditoo --channel 1 mic-status
ditoo karaoke-get
ditoo volume-get
ditoo brightness 35
ditoo time-set 2026-12-28T12:30:00
```

Native socket support is platform-dependent. Windows can use the optional serial backend below. macOS native Bluetooth, Android and BLE are not implemented. Paired-device auto-selection is supported on Linux and for identified or registered Windows ports. Host-side internet radio is optional.

## Python library

```python
from ditoo_mic import Client, RFCOMMTransport, KaraokeConfig, VoiceMode

with Client(RFCOMMTransport("AA:BB:CC:DD:EE:FF", channel=1)) as device:
    print(device.get_mic_status().hex())
    config = device.get_karaoke()
    print(config)
    device.set_karaoke(KaraokeConfig(
        streaming=config.streaming,
        original=config.original,
        lower_background=config.lower_background,
        mode=VoiceMode.ROBOT,
    ))
```

The setter sends all karaoke fields. Read the current state before changing one field, and read back afterward. Setters report a transport write only, not successful device execution. Use one client and one in-flight request. Reconnect after timeout or protocol errors. The CLI uses a shared local server by default; direct Python clients should not compete with it.

## Current scope

| Capability | Status |
| --- | --- |
| Frame codec, incremental parser, CLI dry-run | Implemented, offline tests included |
| Wireless mic query; karaoke get/set; recording/playback | APK-derived implementation; hardware verification pending |
| Volume, brightness, clock, playback, display status | Shared APK command builders; hardware verification pending |
| Pixel art, GIF animation, clock channel | Implemented; independent hardware-tested protocol, SDK hardware validation pending |
| Alarm, auto-power-off, sleep state | Raw queries implemented; response schemas unverified |
| Persistent animation slots | Experimental live transfer and slot management |
| Windows COM port | Optional pyserial backend; hardware validation pending |

Recording requires microSD according to the Android UI. Obtain consent before recording, and never enable recording or streaming automatically. Atmosphere sound effects in the official app are phone-side playback, not a firmware command.

## Documentation

- [CLI and agent integration](docs/CLI.md)
- [Wire protocol and source provenance](docs/PROTOCOL.md)

## Development

```sh
pip install -e .
python -m unittest discover -s tests -v
```

No Bluetooth hardware is needed by the unit tests. This repo contains original Python code and protocol notes, not the vendor APK, decompiled Java, assets or firmware.

## Windows (PowerShell)

Pair DitooMic in Windows Bluetooth settings. In More Bluetooth settings / COM Ports,
add an **outgoing** port for the device's Serial Port service if available.
Install the serial extra and list the ports:

```powershell
py -m pip install -e ".[all]"
ditoo ports
ditoo --port COM5 display-status
$env:DITOO_PORT = "COM5"
ditoo mic-status
```

COM5 is an example, not a fixed address. If the firmware does not expose SPP
to Windows as a COM port, this backend cannot connect. A port existing is
not proof that it reaches display firmware; verify with display-status.
Close the official phone app/disconnect its Bluetooth if queries time out.
No Windows hardware test has been performed.

## Display and GIFs

```sh
pip install -e ".[images]"
ditoo --dry-run solid ff8800
ditoo solid ff8800
ditoo image sprite.png
ditoo animation animation.gif --resize
ditoo clock
```

Image input is 16x16 by default; resize fits inside 16x16 using nearest-neighbor,
with black padding. Transparent pixels are composited on black. GIF delays
are retained. The display commands switch to design mode and wait 1.5 seconds
before sending. Animations loop on the device. The transient display path
does not claim an acknowledgement or write a persistent custom slot.

```python
from ditoo_mic import Client, SerialTransport, PixelFrame
with Client(SerialTransport("COM5")) as device:
    device.show_animation([PixelFrame.solid((255, 0, 0), 300),
                           PixelFrame.solid((0, 0, 255), 300)])
```

For agent integration, use subprocess argv, capabilities, dry-run, explicit
device selection and JSON. Obtain consent before recording or enabling streaming.
Never treat a transport write as a confirmed device action. The CLI does not
require MCP. 


## Additional device commands (v0.3)

```sh
ditoo --dry-run countdown 1 5 0
ditoo stopwatch start
ditoo stopwatch stop
ditoo scoreboard 1 3 2
ditoo noise on
ditoo game-start 6
ditoo key-down left
ditoo key-up left
ditoo game-stop
ditoo audio-source sd
ditoo sd-count
ditoo sd-track 0
ditoo weather-now -5 13d
ditoo sleep-color 255 50 0
```

These are APK-derived builders; hardware behavior and raw query schemas remain
unverified. See [CLI](docs/CLI.md) and [protocol](docs/PROTOCOL.md) for exact
arguments. Weather data must be supplied by the caller; no cloud calls.

Linux pairing and channel discovery:

```sh
ditoo discover
ditoo sdp AA:BB:CC:DD:EE:FF
ditoo --address AA:BB:CC:DD:EE:FF --channel 1 display-status
```

Use the actual returned channel. BlueZ's bluetoothctl and sdptool must be
installed. On Windows, use the existing COM-port backend and ditoo ports.

Library extensions: `device.feature("scoreboard", 1, 3, 2)` or
`build_feature("countdown", 1, 5, 0)` for offline frame construction.
The registry supplies validation and JSON input schemas.

## Optional integrations

The CLI remains sufficient for scripts and coding agents. An optional,
local stdio MCP adapter exposes a small allowlist with writes disabled by
default. Install `pip install -e ".[mcp,serial]"`; see [MCP](docs/MCP.md).
No MCP dependency is required for the library or CLI.

To install the CLI in an isolated environment: `pipx install ".[all]"`.
To build a standalone executable on your target OS:
`pip install -e ".[all,build]"`, then `python scripts/build_cli.py`.
Output: dist/ditoo (or dist/ditoo.exe on Windows). Build and test on each
target OS; prebuilt binaries are not published.

Native macOS transport remains unsupported. Persistent and planner asset writes are experimental. The SDK does
not claim hardware support for undocumented commands.


## ADB-style workflow (v0.4)

Pair in your OS first. The first live CLI command starts an authenticated
local IPC server and selects one recognized paired or registered DitooMic.
Zero candidates fail; multiple candidates require explicit selection. The server
probes display status before sending mutations and keeps the connection open.

```sh
ditoo devices -l
ditoo brightness 35
ditoo get-state
ditoo logcat
ditoo disconnect
ditoo kill-server
```

On Windows, generic SPP COM names are not reliable identifiers. Register a
working outgoing COM port once:

```powershell
ditoo connect COM5
ditoo alias desk COM5
ditoo -s desk solid ff8800
ditoo wait-for-device
```

On Linux, use `ditoo connect AA:BB:CC:DD:EE:FF` or automatic paired-device
selection. SDP must resolve one channel; specify `--channel N` if ambiguous.
Set `--model DitooMic5` when a COM port cannot identify its model.
Use `ditoo forget COM5` to remove local registration (not OS pairing).
`--no-server` uses a direct connection; stop the server first if it owns
the speaker. A disconnect retains registration, so the next command can reconnect.
No WSL-specific bridge is included.

```python
from ditoo_mic import RemoteClient
with RemoteClient("desk") as device:
    print(device.get_display_status())
    device.set_brightness(35)
```

## Diagnostics and testing

```sh
ditoo doctor
ditoo test
ditoo test --hardware --feature mic
ditoo test --hardware --interactive --feature display
```

Hardware tests are opt-in; default tests are offline. Interactive display
checks restore brightness and return to clock only when the original view
was clock. Recording and streaming are never automatically tested.
Redirect JSON stdout to a report file. See [hardware test guide](docs/TESTING.md).

CI runs on opened/reopened/updated pull requests only, with cancellation of
superseded runs. It never connects to a physical device.

## Internet radio

Install mpv separately and select DitooMic as the OS Bluetooth audio output.
The SDK does not pair or reroute audio automatically.

```sh
ditoo radio play https://example.org/live-stream
ditoo radio status
ditoo radio stop
```

Replace the example URL with a real direct HTTP(S) station stream. This is
host-side internet radio, not an FM tuner command. Native FM is not confirmed
for DitooMic. The local server owns the mpv child and stops it on shutdown.


## Alarm, SD and notifications

```sh
ditoo alarm-get
ditoo --dry-run alarm-set 0 1 7 30 127 2 0 0 50
ditoo sd-list --start 0 --limit 100
ditoo --dry-run notify 1 "Hello"
ditoo planner-get
ditoo firmware-get
```

Alarm-set replaces a whole slot; read the prior configuration and preserve
raw mode, trigger and frequency fields when changing a time. No FM capability
is implied. SD listing returns a count, tracks and next_start for pagination.
Notifications are explicit text sends with a caller-supplied type code; the
SDK does not monitor notifications or private messages. See protocol docs.

## Device parity (v0.5)

See [device settings](docs/SETTINGS.md) and [asset transfer](docs/ASSETS.md).

```sh
ditoo display-settings
ditoo --dry-run clock-set 0 255 255 255 0 1 0 1 1
ditoo --dry-run light-set 255 0 0 50 0 1
ditoo --dry-run animation-save animation.gif --slot 0
ditoo animation-save animation.gif --slot 0 --experimental
ditoo slot-select 0
```

Persistent writes can overwrite the entire selected channel. Use an expendable slot. Transfer-sent does not mean a verified save. The app native encoding, ACK behavior and capacity still need device tests.

Additional device operations: celebration-list/set, sleep-scene-get, weather-forecast, weather-display-set, notification-preview, alarm-voice, led-mode/speed, and visualizer-custom. These remain APK-derived, not independently hardware certified.

## Development architecture

See [architecture](docs/ARCHITECTURE.md) for package responsibilities, the shared command registry, backend interface, domain views and test layout. Use package-root SDK imports or the canonical domain modules. Old flat implementation module paths are intentionally removed; CLI syntax is unchanged.
