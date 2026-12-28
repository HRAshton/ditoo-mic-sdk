# SDK architecture

The package separates hardware I/O, wire protocol, device features and user interfaces.

    CLI / MCP / Python
             |
         DeviceAPI
         /       \
    DirectBackend  RemoteBackend
         |             |
         |        authenticated daemon
         |             |
         +------ DirectBackend
                       |
                ProtocolSession
                       |
                  Transport

- protocol/frame.py: frame codec, checksum and incremental parser.
- protocol/session.py: single-owner ACK matching, frame reception and ordered write/read barrier.
- protocol/registry.py: CommandSpec, ArgumentSpec and validation.
- transport/: RFCOMM and serial implementations.
- device/: identity, discovery, paths and persisted registry.
- features/: domain command definitions and known response decoders.
- features/display/: pixel encoder, file input, packet builders, native assets and slot transfers.
- backend.py: explicit backend contract, direct device operations.
- client.py: shared public facade and direct Client constructor.
- domains.py: optional typed domain views over the same facade.
- daemon/: manager, authenticated RPC, endpoint implementation, remote facade.
- cli/: parser/metadata, handlers, management and entry point.
- integrations/: host-side compatibility adapters, not device wire definitions.
- tests/unit and tests/integration: offline tests; hardware checks remain opt-in.

The package-root SDK facade and CLI remain the recommended entry points.
Obsolete flat implementation modules have been removed; import directly from
the canonical packages when working with lower-level helpers. This is an
intentional pre-stable API change; no compatibility shims are maintained.
Client and RemoteClient share DeviceAPI, not concrete Client inheritance.
Persistent uploads must go through the public client save_animation or
save_encoded_animation methods; features/display/slots.py is a protocol-session
implementation, not a public client adapter.

## Extending the SDK

Place a simple CommandSpec in its device feature domain, including a decoder
only for established response fields. COMMAND_SPECS supplies one builder
to the CLI and SDK. For additional registry commands, positional arguments and
capability schemas derive from ArgumentSpec; core legacy CLI flags retain
their existing parsing and metadata. Unrecognized response fields stay raw.
FEATURES retains the original positional command registry.

feature() returns raw bytes for reads and None for writes. execute() returns
known decoded fields when available, otherwise raw bytes. Neither reports a
write as firmware-confirmed. Transfers requiring multiple replies have explicit
domain handlers and use shared protocol frame reception; they are not forced
into an artificial single-frame abstraction.

## Domain views

```python
from ditoo_mic import RemoteClient

with RemoteClient("desk") as device:
    print(device.display.get_status())
    device.display.set_brightness(40)
    print(device.audio.get_volume())
    device.clock.show()
    print(device.alarms.list())
    print(device.weather.commands)
    device.weather.execute("weather-now", 20, "01d")
```

The older flat methods are also supported. Full configuration records remain
full writes; domain views do not invent partial field updates.

No new firmware capabilities are claimed. Experimental asset guards, ordered
ACK assumptions, daemon authentication and request deadlines are retained.
Host radio remains a legacy CLI integration for compatibility. Future host
application projects belong in examples/ rather than device features.
