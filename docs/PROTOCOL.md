# Bluetooth wire protocol

This document describes the packet formats implemented by the SDK for DitooMic and DitooMic5. Physical-device validation is incomplete; fields labeled raw have no guaranteed semantic interpretation. Hexadecimal bytes are shown without 0x prefixes. LE16 and LE32 are unsigned little-endian values; U8 is an unsigned byte.

## Framing

Bluetooth Classic RFCOMM/SPP carries a length-prefixed binary stream.

```text
01 | length LE16 | opcode U8 | payload | checksum LE16 | 02
length = payload byte count + 3
checksum = sum(length bytes + opcode + payload) modulo 65536
total wire bytes = length + 4
```

There is no byte escaping. Parse by length, not delimiters alone. FrameReader handles fragmented and coalesced packets and rejects invalid checksums or boundaries.

Example microphone status request: `01 05 00 BD 20 00 E2 00 02`.

## Acknowledgements

Response opcode 04 contains the original opcode, status (55 for success), then data. For extended BD replies, the first data byte is the subcommand. There are no request IDs. ProtocolSession uses a distinct read barrier to drain earlier write replies before subsequent queries; this assumes ordered firmware responses. Reconnect after failed synchronization. Sends without a response do not establish firmware success.

## Core commands

| Opcode | Payload / meaning |
| --- | --- |
| 08 / 09 | volume U8 / query |
| 0A / 0B | playback 0/1 / query |
| 18 | year mod 100, year div 100, month, day, hour, minute, second, weekday (Sunday=0) |
| 46 | display status query |
| 74 / 31 | brightness U8 / query |
| 97 | 00 firmware query |
| BD 20 00 | microphone status |
| BD 1D action | 0 status, 1 record, 2 stop, 3 play, 4 stop playback |
| BD 1E 00 | karaoke query |
| BD 1E 01 | original sound, lower background, live/PC mode, voice mode, eight zero bytes |

Karaoke readback contains the same four configuration bytes in wire order. The SDK's legacy `streaming` field maps to the app's live/PC switch. Microphone status byte 0 is a warning state; recording status 1/2/3 maps to recording/playing/idle. Other status codes remain unknown.

## Transient display

45 05 selects design mode; 45 00 selects clock. Allow 1.5 seconds after the design-mode switch.

44 payload: 00 0A 0A 04 followed by an inner pixel frame.

```text
AA | inner total length LE16 | duration LE16 | palette flag 00
   | palette count U8 | RGB palette | packed pixel indices
```

Length includes AA and the length field. Duration is zero for still images, milliseconds for animations. Palette count 0 represents 256 colors. Pack 256 row-major indices LSB-first using max(1, ceil(log2(palette count))) bits per pixel.

49 animation payload: total encoded length LE16, chunk index U8, up to 200 bytes of concatenated inner frames. SDK limits are 255 frames and 51,200 bytes. Transient image/animation commands may not return ACKs. The format is also described in [independent hardware observations](https://github.com/nowheremanx/ditoo-claude-meter/blob/main/docs/PROTOCOL.md).

## Display and lighting settings

| Opcode / subcommand | Payload |
| --- | --- |
| 45 00 | variant, face, flag, humidity, weather, number, RGB |
| 45 01 | RGB, brightness, effect, enabled, 00 00 00 |
| 45 02 | gallery |
| 45 03 | special preset |
| 45 04 | visualizer preset, eight zeros |
| 23 | 0 left, 1 right, 2 middle |
| 2D / 26 / 22 | clock format / clock preview / eye guard; FF query or flag |
| 6E | LED mode flag |
| 86 00 | LED speed |
| 86 01 | UTF-16 code-unit count, UTF-16LE text |
| 7C | total glyph count, start index, batch count, records (UTF-16LE unit + 32-byte glyph) |
| 16 | GIF speed LE16 |
| B6 | rhythm index; FF query |

46 response: offsets 0 mode, 1 raw channel, 2 special preset, 3..5 lighting RGB, 6 brightness, 7 effect, 8 enabled, 9 visualizer, 10 raw music value, 11 clock variant, 12..14 clock RGB, 15 face, 16..19 flag/humidity/weather/number. Basic status requires seven bytes; complete display settings require twenty.

## Persistent transfers

8C uses the following envelopes:

| Phase | Payload |
| --- | --- |
| Start | 00, total length LE32, slot U8 |
| Data | 01, total length LE32, chunk index LE16, up to 256 bytes |
| Finish | 02 |
| Resend request | ACK 04 8C 55 01, requested chunk index LE16 |

The transfer waits for a successful B1 initialization ACK or matching 8C 00 reply. It sends chunks and finish, handles bounded resend requests, then reports transfer-sent after a quiet timeout. No reliable completion acknowledgement or stored-content readback is established. The SDK pixel encoding is a candidate for persisted assets, not a verified match.

| Asset | Opcode and envelope |
| --- | --- |
| Alarm / celebration / visualizer | 51 / 55 / B7: index, total length LE16, chunk index U8, up to 200 bytes |
| Startup/shutdown | 52: enabled, total length LE16, chunk index U8, up to 200 bytes |
| Notification | 3C: icon index (skip reserved 8), length LE16, encoded bytes |
| Planner | 56: count, index, start hour/minute, end hour/minute, 00, voice, play mode, week mask, length LE16, encoded bytes |

57 00 queries planner enable state; 57 01 stops it. See [ASSETS.md](ASSETS.md) for limits and write precautions.

## Extended settings

| BD subcommand | Payload after subcommand |
| --- | --- |
| 14 / 15 | saved-channel interval LE16 / query |
| 16 | clear slot |
| 17 | select slot; FF query |
| 19 / 1A | save volume / auto-connect; FF query or flag |
| 1B | GIF duration LE16 |
| 1C | 00 query or 01 speed RGB |
| 2B | 00 device information query |

## Audio and storage

| Opcode | Payload |
| --- | --- |
| 05 / 13 | source (0 Bluetooth, 3 SD) / query |
| 12 | 0 previous, 1 next |
| 15 / 7D / B4 | SD presence / count / information queries |
| 11 / B8 | track ID / playback position LE16 |
| B9 | raw SD mode |
| 6A | track, sample, enabled |
| BC | mixer group, value |
| 83 | song display flag; FF query |
| A7 / A8 | sound control flag / query |

SD list: 07 followed by inclusive start and end LE16. Count reply from 7D is LE16. Each 07 response contains track ID LE16, title byte length LE16, UTF-16BE title. 14 marks completion. SDK pages contain at most 128 records and require all requested IDs.

## Power, alarms, sleep

| Opcode | Payload |
| --- | --- |
| 75 | name byte length, UTF-8 name |
| 1F | 00 query or 01 index enabled mode hour minute week RGB |
| 8A | 00 query or 01 startup channel |
| B2 / B3 | energy flag / query |
| AB / AC | raw delayed power-off LE16 / query |
| BB | 00 00 query or 01 startup voice volume |
| 42 / 43 | alarm query / ten-byte alarm record |
| 79 | sleep mode 0/1; FF query |
| 41 / 40 | sleep scene / minutes followed by scene |
| A2 | sleep scene query |
| AD / AE | sleep RGB / light level |
| A3 / A5 | sleep/alarm preview: enabled, scene, volume |
| A4 / A6 | sleep/alarm preview volume |
| 82 | custom alarm voice action (0 record, 1 play, 2 stop), index |

Alarm records: index, enabled, hour, minute, week mask, mode, trigger mode, frequency remainder modulo 100, frequency quotient divided by 100, volume. The frequency is base-100, not binary LE16. Alarm query expects ten records (100 bytes). Week bits 0..6 map Sunday through Saturday. Power query expects nine eight-byte records: enabled, mode, hour, minute, week mask, RGB.

Sleep scene: mode, enabled (FF/00), base-100 frequency, volume, RGB, light. Sleep readback adds duration at the beginning.

## Events, weather, notifications and tools

| Opcode | Payload |
| --- | --- |
| 53 / 54 | celebration list query / index enabled month day hour minute GIF flag, 32-byte padded UTF-16BE title |
| 5D | year LE16, month day hour minute, point count, temperature/icon pairs, three zeros |
| 5E / 73 | five raw flags, interval LE16 / weather configuration query |
| 5F | signed temperature, weather icon |
| 2B | temperature flag; FF query |
| 50 | notification type, UTF-8 byte length, text; single-byte icon preview |
| 84 | notification reset |
| 71 | tool ID (0 stopwatch, 1 scoreboard, 2 noise, 3 countdown) |
| 72 | 00 action (stop/start/reset = 0/1/2); 01 enabled red LE16 blue LE16; 02 on/off (1/2); 03 enabled minutes seconds |
| A0 | enabled, game index |
| 17 / 21 | key down/up (left/right/up/down/switch = 1..5) |

Celebration listing expects ten indexed 39-byte records. Weather icons 01,02,03,04,09,10,11,13,50 map to 1..9 for day and 10..18 for night. Notification text is capped at 128 UTF-8 bytes. The device-specific interpretation of many scene IDs, timing units and other raw values remains unverified.

## Verification

Offline packet-vector tests validate SDK encoding and parsing, not firmware behavior. Record model, firmware, exact requests and observed responses during physical-device testing. See [TESTING.md](TESTING.md).
