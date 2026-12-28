"""Optional stdio MCP adapter. CLI remains the primary interface.

No arbitrary packets, recording, streaming, file reads or network listener.
Explicit environment configuration is required for live operations.
"""
import os
from .client import Client
from .commands import Command, level
from .protocol import Frame
from .transport import RFCOMMTransport, SerialTransport
from .features import FEATURES
from .display import PixelFrame, design_mode, image_packet


def _client():
    address = os.getenv("DITOO_ADDRESS")
    port = os.getenv("DITOO_PORT")
    if bool(address) == bool(port):
        raise ValueError("set exactly one of DITOO_ADDRESS or DITOO_PORT")
    timeout = float(os.getenv("DITOO_TIMEOUT", "5"))
    transport = (SerialTransport(port, timeout) if port else
                 RFCOMMTransport(address, int(os.getenv("DITOO_CHANNEL", "1")), timeout))
    return Client(transport, model=os.getenv("DITOO_MODEL", "DitooMic"), timeout=timeout)


def _write_enabled():
    if os.getenv("DITOO_MCP_ALLOW_WRITE") != "1":
        raise PermissionError("live MCP writes disabled; set DITOO_MCP_ALLOW_WRITE=1")


def main():
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise SystemExit("Install ditoo-mic-sdk[mcp] to use this adapter") from exc
    # FastMCP sync tools may run on worker threads; serialize device ownership.
    from threading import Lock
    lock = Lock()
    server = FastMCP("ditoo-mic")

    @server.tool()
    def capabilities() -> dict:
        """List exposed features and whether live writes are enabled."""
        return {"schema_version": 1, "writes_enabled": os.getenv("DITOO_MCP_ALLOW_WRITE") == "1",
                "tools": ["display_status", "mic_status", "set_brightness", "show_color", "clock"],
                "library_features": {name: spec.schema() for name, spec in FEATURES.items()}}

    @server.tool()
    def display_status() -> dict:
        """Read display mode and brightness from the configured device."""
        with lock, _client() as device:
            return device.get_display_status()

    @server.tool()
    def mic_status() -> dict:
        """Read wireless mic status as raw response bytes; does not record."""
        with lock, _client() as device:
            return {"response_hex": device.get_mic_status().hex(" ")}

    @server.tool()
    def set_brightness(value: int, dry_run: bool = True) -> dict:
        """Set brightness 0..100; defaults to an offline preview."""
        frame = level(Command.BRIGHTNESS, value)
        result = {"packet_hex": frame.encode().hex(" "), "status": "dry-run"}
        if not dry_run:
            _write_enabled()
            with lock, _client() as device:
                device.send(frame)
            result.update(status="sent", acknowledged=False)
        return result

    @server.tool()
    def show_color(red: int, green: int, blue: int, dry_run: bool = True) -> dict:
        """Show a solid RGB color; defaults to offline preview."""
        frame = PixelFrame.solid((red, green, blue))
        result = {"packets_hex": [p.encode().hex(" ") for p in (design_mode(), image_packet(frame))],
                  "status": "dry-run"}
        if not dry_run:
            _write_enabled()
            with lock, _client() as device:
                device.show_image(frame)
            result.update(status="sent", acknowledged=False)
        return result

    @server.tool()
    def clock(dry_run: bool = True) -> dict:
        """Return to clock view; defaults to offline preview."""
        frame = Frame(0x45, bytes([0]))
        result = {"packet_hex": frame.encode().hex(" "), "status": "dry-run"}
        if not dry_run:
            _write_enabled()
            with lock, _client() as device:
                device.show_clock()
            result.update(status="sent", acknowledged=False)
        return result

    server.run(transport="stdio")
