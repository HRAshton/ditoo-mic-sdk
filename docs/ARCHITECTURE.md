# Architecture

The SDK separates device operations from transport, protocol and user interfaces.

```text
CLI / MCP / Python
        |
    DeviceAPI
    /       \
DirectBackend  RemoteBackend
    |                |
    |         authenticated RPC
    |                |
    |          daemon manager
    |                |
    +-------- DirectBackend
                     |
              ProtocolSession
                     |
                 Transport
```

## Package responsibilities

| Package / module | Responsibility |
| --- | --- |
| client.py | Public client facade and direct client |
| backend.py | Backend contract and direct execution |
| domains.py | Domain views and typed convenience methods |
| commands.py | Core opcodes, voice types and shared request builders |
| protocol/ | Frame codec, incremental parser, session, command specifications |
| transport/ | RFCOMM and serial I/O |
| device/ | Models, discovery, data directory and registry |
| features/ | Device-specific command specifications and response decoders |
| features/display/ | Pixel codec, image loading, display packets and asset transfers |
| daemon/ | Session ownership, RPC, authenticated IPC and remote backend |
| cli/ | Parser, command handlers, connection context and management |
| integrations/ | Host-side adapters |
| mcp_server.py | Optional stdio MCP interface |
| diagnostics.py | Offline smoke checks and opt-in hardware verification |

## Command execution

CommandSpec defines the opcode, encoder, arguments, optional response decoder and model-dependent behavior. ArgumentSpec supplies validation and JSON schemas. COMMAND_SPECS combines the feature domains and core commands; DOMAIN_COMMANDS groups their names. FEATURES is the positional feature registry used for CLI argument generation.

To add a device command, define it in its feature domain, add a decoder for known response fields, and add packet-vector and validation tests. Keep unverified values explicitly raw. Multi-response queries and asset transfers have separate handlers that use ProtocolSession's shared frame reception.

DeviceAPI composes a DeviceBackend. Client uses DirectBackend; RemoteClient uses RemoteBackend. Domain views share that facade and do not own transport state.

## Session ownership and security

ProtocolSession handles framing, matching acknowledgements and ordered write/read barriers. Direct transports are single-owner. The daemon serializes operations across clients and reuses sessions.

Local IPC uses connection-bound HMAC challenge-response and authenticated request deadlines. The private socket or loopback listener is not a remote service. Authentication does not encrypt payloads. Expired queued operations are rejected; in-flight device writes cannot be rolled back.

## Scope

Device protocol operations belong in the SDK. Host integrations are separate from wire definitions. Application-level projects such as video conversion, online services, editing and host automation belong outside the device API.

See [API.md](API.md) for usage and [TESTING.md](TESTING.md) for verification.
