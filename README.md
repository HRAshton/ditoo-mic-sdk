# DitooMic SDK

Python library and command-line interface for controlling Divoom DitooMic and DitooMic5 speakers over Bluetooth Classic.

## Features

- 16×16 pixel art, animations, clock faces, lighting and scrolling text.
- Audio playback, microSD tracks, karaoke effects and microphone controls.
- Alarms, power schedules, sleep scenes, celebrations, weather display, games and utilities.
- Automatic device selection, saved aliases and persistent local connections.
- JSON CLI output, offline packet previews and hardware diagnostics.
- Optional MCP adapter and host-side internet radio.

Persistent animation slot 0 displayed a test animation on a Windows DitooMic.
The heart remained visible after a power cycle and slot reselection. Other custom pixel assets and font
uploads remain experimental. Selected queries and reversible settings have
been tested. Firmware-specific behavior may vary. See [hardware verification](docs/TESTING.md#local-e2e-evidence).

## Requirements

Python 3.11 or newer.

| Platform | Device connection |
| --- | --- |
| Linux | Bluetooth Classic RFCOMM; BlueZ tools for discovery |
| Windows | Outgoing Bluetooth SPP COM port; pyserial |
| macOS | Offline tools and tests; native Bluetooth transport not implemented |

Install from the project directory:

```sh
python -m pip install ".[all]"
```

Optional extras: `serial` (serial transport), `images` (Pillow), `mcp` (MCP adapter), `build` (standalone executable). `all` includes serial and images. The core library has no mandatory third-party dependencies.

## Quick start

Pair the speaker using the operating system. Close other applications that may own its device-control connection.

### Linux

```sh
ditoo devices -l
ditoo display-status
ditoo brightness 40
```

A single recognized paired or registered device is selected automatically. For explicit selection:

```sh
ditoo discover
ditoo sdp AA:BB:CC:DD:EE:FF
ditoo connect AA:BB:CC:DD:EE:FF
ditoo alias desk AA:BB:CC:DD:EE:FF
ditoo -s desk display-status
```

If SDP reports multiple channels, use the correct `--channel N` before the command.

### Windows (PowerShell)

Pair the speaker, identify its outgoing SPP port, then register that port:

```powershell
ditoo ports
ditoo connect COM5
ditoo alias desk COM5
ditoo -s desk display-status
ditoo brightness 40
```

Replace COM5 with the actual port. Generic Bluetooth serial port names do not reliably identify the speaker. Specify `--model DitooMic5` when registering that model if it cannot be detected.

### Device commands

```sh
ditoo --dry-run solid ff0000
ditoo solid ff0000
ditoo image icon.png
ditoo animation loop.gif --resize
ditoo clock
ditoo countdown 1 5 0
ditoo scoreboard 1 3 2
ditoo volume-get
ditoo capabilities
```

Live device commands start the local server automatically and reuse its connection. Select a specific device with `-s` when more than one is available. Use `ditoo kill-server` to release all connections.

## Python

```python
from ditoo_mic import RemoteClient, PixelFrame

with RemoteClient("desk") as device:
    device.display.set_brightness(40)
    device.display.show_image(PixelFrame.solid((255, 0, 0)))
    print(device.audio.get_volume())
    print(device.display.get_status())
    device.clock.show()
```

For direct ownership of the transport:

```python
from ditoo_mic import Client, SerialTransport

with Client(SerialTransport("COM5")) as device:
    print(device.audio.get_volume())
```

On Linux use `RFCOMMTransport(address, channel)` instead. Stop the daemon before opening a competing direct connection.

## Diagnostics

```sh
ditoo doctor
ditoo test
ditoo test --hardware
```

Offline tests need no speaker. Hardware checks are opt-in. A successful send does not confirm that the firmware applied the command.

## Documentation

| Guide | Contents |
| --- | --- |
| [CLI](docs/CLI.md) | Connection, command syntax, JSON results and configuration |
| [Python API](docs/API.md) | Clients, domain views, raw and decoded operations |
| [Device settings](docs/SETTINGS.md) | Configuration, audio, schedules, games and utilities |
| [Assets](docs/ASSETS.md) | Pixel images, animation and experimental stored assets |
| [MCP](docs/MCP.md) | Optional local tool adapter |
| [Protocol](docs/PROTOCOL.md) | Framing, command payloads and response formats |
| [Architecture](docs/ARCHITECTURE.md) | Package responsibilities and extension points |
| [Testing](docs/TESTING.md) | Offline and physical-device verification |

## Development

```sh
python -m pip install -e ".[all,mcp]"
python -m unittest discover -s tests -v
```

Build a standalone CLI on the target OS:

```sh
python -m pip install -e ".[all,build]"
python scripts/build_cli.py
```

Output: `dist/ditoo` or `dist/ditoo.exe`. For isolated CLI installation use `pipx install ".[all]"`.

CI runs on pull requests only, across Windows, Linux and macOS with Python 3.11–3.13.

## License

[BSD 2-Clause](LICENSE).
