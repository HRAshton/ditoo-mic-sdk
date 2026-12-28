# Optional local MCP server

Most local agents can use the JSON CLI directly. This adapter is for
MCP clients needing native typed tool discovery. It shares the same SDK
and does not open a network listener.

Install: pip install -e ".[mcp,serial]"

Example stdio client configuration (Windows, substitute absolute executable
path and actual outgoing COM port; configuration format varies by client):

```json
{
  "mcpServers": {
    "ditoo": {
      "command": "ditoo-mcp",
      "env": {
        "DITOO_PORT": "COM5",
        "DITOO_MCP_ALLOW_WRITE": "0"
      }
    }
  }
}
```

Linux: use DITOO_ADDRESS and optionally DITOO_CHANNEL instead of DITOO_PORT.
DITOO_MODEL defaults to DitooMic; timeout defaults to 5 seconds.

Tools: capabilities, display_status, mic_status, set_brightness, show_color,
clock. Mutations default to dry_run=true. Live writes additionally require
DITOO_MCP_ALLOW_WRITE=1, then dry_run=false. A send is not confirmation.
MCP uses the same local daemon and persistent device connection as the CLI.
Calls are serialized by the daemon. Do not compete with the official phone app.

No recording, arbitrary packets, filesystem access, cloud access or
streaming tools are exposed. No persistent daemon is required. Integration
with MCP clients and real hardware is not yet verified.
