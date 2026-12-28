# Display and assets

The device display is 16×16 RGB pixels. PixelFrame holds 256 row-major RGB triples and a duration in milliseconds. The optional Pillow loader supports PNG, GIF, WebP and other formats supported by Pillow. It composites transparency over black. With --resize, images are fitted within 16×16 using nearest-neighbor scaling and centered on a black canvas.

## Temporary display

```sh
ditoo solid ff0000
ditoo image icon.png
ditoo animation loop.gif --resize
ditoo clock
```

Transient animation uploads accept 2–255 frames and up to 51,200 encoded bytes. Each frame duration is 1–65,535 ms. These are SDK limits, not measured firmware capacity.

## Persistent animation slots

Use an expendable slot. Uploading replaces channel contents; individual stored assets cannot be listed or restored reliably by the SDK.

```sh
ditoo --dry-run animation-save loop.gif --slot 0
ditoo animation-save loop.gif --slot 0 --allow-overwrite
ditoo slot-select 0
```

On the Windows DitooMic connection, a two-frame heart uploaded to slot 0
displayed correctly after selecting the slot, including after a power cycle
and reselection. Other payloads remain untested. `--experimental` remains an alias for
`--allow-overwrite`. The Python API retains `allow_experimental=True` for
compatibility. `--encoded` accepts an already device-encoded binary file
instead of an image. The SDK limits persistent data to 512,000 bytes; actual
storage capacity is unknown. The upload path supports up to 10,000 input image
frames within that byte limit.

`transfer-sent` and `saved_verified: false` mean the host sent the transfer and handled observed resend requests. They do not establish successful storage. Verify by selecting the slot and power cycling. `slot-clear SLOT` erases that channel.

For offline inspection of an already encoded blob:

```sh
ditoo slot-preview pixels.bin --slot 0
```

## Other stored assets (experimental)

| Command | Required arguments |
| --- | --- |
| asset-set PATH | --kind alarm, notification, celebration or visualizer; --index N |
| boot-asset PATH | --enabled 0/1 |
| planner-set PATH | --count N --index N --start-hour H --start-minute M --end-hour H --end-minute M --voice 0/1 --play-mode N --week-mask N |

These commands also accept --encoded and --resize. Live transfers require --experimental. Planner-set sends one record; supply consistent count and indexes for the complete schedule. Planner-get reads only enabled state.

```sh
ditoo --dry-run asset-set icon.png --kind notification --index 0
ditoo --dry-run planner-set icon.png --count 1 --index 0 --start-hour 7 --start-minute 0 --end-hour 8 --end-minute 0 --voice 0 --play-mode 0 --week-mask 127
```

## LED text and fonts

```sh
ditoo led-text "Hello"
ditoo led-speed 3
ditoo --dry-run led-font-text A --glyphs glyphs.json
```

Custom font uploads require --experimental for live writes. Supply a JSON object keyed by decimal UTF-16 code unit, with 32-byte hex glyph values representing sixteen little-endian 16-bit columns. Every text unit must have a glyph. Built-in font coverage is device-dependent.

See [PROTOCOL.md](PROTOCOL.md) for packet formats and [TESTING.md](TESTING.md) for hardware verification.
