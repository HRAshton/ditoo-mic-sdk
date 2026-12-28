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

Native socket support is platform-dependent. Windows can use the optional serial backend below. macOS, Android, BLE and automatic Bluetooth discovery are not implemented. Audio streaming is not implemented.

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

The setter sends all karaoke fields. Read the current state before changing one field, and read back afterward. Setters report a transport write only, not successful device execution. Use one client and one in-flight request. Reconnect after timeout or protocol errors.

## Current scope

| Capability | Status |
| --- | --- |
| Frame codec, incremental parser, CLI dry-run | Implemented, offline tests included |
| Wireless mic query; karaoke get/set; recording/playback | APK-derived implementation; hardware verification pending |
| Volume, brightness, clock, playback, display status | Shared APK command builders; hardware verification pending |
| Pixel art, GIF animation, clock channel | Implemented; independent hardware-tested protocol, SDK hardware validation pending |
| Alarm, auto-power-off, sleep state | Raw queries implemented; response schemas unverified |
| Persistent animation slots | Offline 0x8C packet construction only |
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
