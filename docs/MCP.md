# MCP adapter

The optional stdio adapter exposes selected SDK operations to MCP clients. It uses the same local daemon as the CLI.

## Install

```sh
python -m pip install ".[mcp,serial]"
```

## Configure

Example configuration for a Windows SPP device (substitute the installed executable path and actual port):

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

On Linux set DITOO_ADDRESS instead of DITOO_PORT and optionally DITOO_CHANNEL. DITOO_MODEL overrides device model detection; DITOO_TIMEOUT defaults to 5 seconds. Set exactly one of the address and port variables.

## Tools

| Tool | Purpose |
| --- | --- |
| capabilities | Exposed tools and device command schemas |
| display_status | Display mode and brightness |
| mic_status | Raw microphone response; no recording |
| set_brightness | Brightness 0..100 |
| show_color | Solid RGB display |
| clock | Return to clock view |

Write tools default to dry_run=true. Live writes additionally require DITOO_MCP_ALLOW_WRITE=1 and dry_run=false. Sent requests are not firmware-confirmed.

The adapter does not expose recording, arbitrary packets, filesystem reads, remote network listeners or streaming. Close competing device-control applications before connecting. A local stdio MCP client verified display and microphone queries, brightness readback and restoration, color mode and clock restoration on the Windows DitooMic connection. Visual appearance still requires an observer.
