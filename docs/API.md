# Python API

## Clients

```python
from ditoo_mic import Client, RemoteClient, RFCOMMTransport, SerialTransport
```

| Client | Usage |
| --- | --- |
| RemoteClient(selector=None, *, model=None, channel=None, timeout=5) | Shared local daemon; selector is MAC, port or alias |
| Client(transport, *, model="DitooMic", timeout=5) | Exclusive direct Bluetooth connection |
| RFCOMMTransport(address, channel, timeout=5) | Linux Bluetooth Classic |
| SerialTransport(port, timeout=5) | Outgoing serial/SPP port |

Use clients as context managers. The direct client closes its transport on exit. A remote client releases its local handle while the daemon retains the connection. Use one direct owner or the shared daemon, not both simultaneously.

## Domain views

```python
from ditoo_mic import RemoteClient, PixelFrame, KaraokeConfig, VoiceMode

with RemoteClient("desk") as device:
    device.display.show_image(PixelFrame.solid((0, 255, 0)))
    device.display.set_brightness(40)
    print(device.display.get_status())

    device.audio.set_volume(30)
    print(device.audio.list_sd(start=0, limit=20))
    device.clock.show()
    print(device.karaoke.get())
    device.karaoke.set(KaraokeConfig(False, True, False, VoiceMode.ORIGINAL))
    print(device.alarms.list())
    print(device.power.get_schedules())
```

Available domains: display, clock, lighting, audio, karaoke, alarms, power, sleep, planner, celebrations, weather, notifications, games, tools and settings.

Each view exposes `commands` (registered names) and `execute(name, *args)` (validated execution restricted to that domain). Typed convenience methods are provided for common operations. Full-record configuration methods require all fields; read and preserve unrelated values before writing.

## Command registry

```python
from ditoo_mic import COMMAND_SPECS, build_feature

spec = COMMAND_SPECS["countdown"]
print(spec.schema())
frame, expects_reply = build_feature("countdown", 1, 5, 0)
print(frame.encode().hex(" "))
```

`device.feature(name, *args)` returns raw response bytes for reads and None for writes. `device.execute(name, *args)` decodes known response fields and otherwise returns raw bytes.

Model-sensitive commands use the client's model. Offline builders accept `model="DitooMic5"` for model validation. The registry covers single-frame requests; multi-frame transfers and list queries have dedicated methods.

## Pixel data and stored assets

```python
from ditoo_mic.features.display import load_image

frames = load_image("loop.gif", resize=True)
with RemoteClient("desk") as device:
    device.display.show_animation(frames)
```

Persistent writes use `device.display.save_animation(frames, slot=0, allow_experimental=True)` or `device.save_encoded_animation(encoded, slot=0, allow_experimental=True)`. Read [ASSETS.md](ASSETS.md) before using them. They can overwrite an entire slot and do not verify storage.

## Low-level protocol

```python
from ditoo_mic import Frame

with RemoteClient("desk") as device:
    raw = device.request(Frame(0x46))
```

`send(frame)` sends without confirmation; `request(frame)` waits for a matching response. Use the registered command interface for validation and model constraints. The protocol has no request IDs and relies on ordered responses.

## Errors

Invalid inputs raise ValueError, transport failures raise OSError or TimeoutError, and invalid responses raise ProtocolError (a ValueError subtype). A failed synchronization requires reconnection. Do not retry mutations automatically after a timeout.

See [PROTOCOL.md](PROTOCOL.md) for wire formats and [ARCHITECTURE.md](ARCHITECTURE.md) for implementation boundaries.
