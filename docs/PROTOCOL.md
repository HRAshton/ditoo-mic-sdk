# Wire protocol notes

Evidence: static review of Divoom Android v3.8.50 (build 650), decompiled Java. Paths below are relative to sources/com/divoom/Divoom/. No physical-device testing has been performed by this SDK.

## Transport and framing

Bluetooth Classic RFCOMM. DeviceFunction.java under utils/DeviceFunction/ identifies DitooMic (23) and DitooMic5 (35), defaults to BlueModeEnum.NewMode and assigns DitooSoundConsole. OldMode escaping is not used by these profiles.

bluetooth/u.java methods c(), k(), l() distinguish NewMode and OldMode. NewMode:

```text
01 | length LE16 | opcode U8 | payload N bytes | sum LE16 | 02
length = N + 3
sum = (sum(length bytes + opcode + payload)) mod 65536
total wire bytes = length + 4
```

No escaping. Do not split on 02 because it can occur inside payload. Decode by length; validate boundaries and checksum. SDK reader supports fragmentation/coalescing and fails closed on malformed input.

Example: wireless mic status `01 05 00 BD 20 00 E2 00 02`.

## Replies

bluetooth/u.java h() parses command-check opcode 04, echoed command at offset 4, status byte at offset 5 (55 observed for success), extended subcommand at offset 6. Method i() dispatches the extended data. SDK expects this acknowledgement shape. Exact non-success variants, unsolicited events and firmware-specific responses need captures. No request IDs exist.

## Mic and karaoke

Command BD = SPP_DIVOOM_EXTERN_CMD. Subcommand values from bluetooth/SppProc$EXT_CMD_TYPE.java.

| Request opcode/payload | Meaning | Evidence |
| --- | --- | --- |
| BD 20 00 | Wireless microphone query | CmdManager method referencing SPP_SECOND_WIRELESS_MIC_CTRL |
| BD 1D 00 | Record status | CmdManager.R0 |
| BD 1D 01 | Start recording | CmdManager.n3; SoundControlFragment |
| BD 1D 02 | Stop recording | same |
| BD 1D 03 | Play recording | same |
| BD 1D 04 | Stop playback | same |
| BD 1E 00 | Get karaoke | CmdManager.Q0 |
| BD 1E 01 s o b m 00 x 8 | Set karaoke | CmdManager.m3; SoundControlFragment |

The four config fields are streaming, original sound, lower background, mode. Total extended payload is 14 bytes. Response after the extended subcommand contains four config bytes (u.java i()). Mic and record return a byte, but semantic state mapping is intentionally not asserted here.

Voice modes per view/fragment/soundControl/SoundControlFragment.java:
0 singing idol; 1 EDM C; 2 EDM D; 3 popular; 4 host; 5 studio; 6 original; 7 robot; 8 child. The DitooMic5 UI omits modes 1 and 2. Recording and playback are gated by TF/microSD availability in the app. Streaming UI warns a PC connection is needed.

## Shared commands

| Request | Payload | Evidence |
| --- | --- | --- |
| 08 | volume U8 | CmdManager, SPP_SET_VOL |
| 09 | empty | SPP_GET_VOL |
| 0A | 0/1 | SPP_SET_PLAY_STATUS |
| 0B | empty | SPP_GET_PLAY_STATUS |
| 18 | year mod 100, year div 100, month, day, hour, minute, second, weekday Sunday=0 | CmdManager.X0 |
| 46 | empty | SPP_GET_BOX_MODE |
| 74 | brightness U8 | CmdManager.z2 |

The app shares these commands across device families. Presence is not proof of model-specific firmware support. Brightness and volume range 0..100 is a conservative SDK policy; capture UI-to-wire mapping before claiming percent units. Raw replies remain raw until documented.

## Evidence convention

APK-derived: command builder or model-specific UI path inspected. Shared: builder present but model compatibility not proven. Hardware-confirmed: reproducible capture and observation on named model/firmware. Offline tests are never hardware confirmation. Keep source/version/method references in new command docs.


## Transient display (independent hardware evidence)

Source: https://github.com/nowheremanx/ditoo-claude-meter/blob/main/docs/PROTOCOL.md
reports physical Ditoo Mic tests. This SDK implements the described wire format
independently; it has not reproduced those tests on its own hardware.

- 45 05 selects design view; 45 00 selects clock. Wait 1.5 s after selecting design.
- 44 payload: 00 0A 0A 04 followed by an inner frame.
- Inner frame: AA, total inner length LE16 (including AA and length), delay LE16
  (0 for still image), palette flag 00, palette count U8 (0 means 256), RGB palette,
  256 row-major indices packed LSB-first at max(1, ceil(log2(palette_count))) bits.
- 49 payload: total encoded animation length LE16, zero-based chunk index U8,
  up to 200 bytes of concatenated inner frames. Durations are per frame in ms.
  Limit 51,200 bytes and 255 frames is SDK policy, not a tested firmware limit.
- 44 and 49 have no ACK in the cited tests. Mode and brightness can be read from
  46 response data offsets 0 and 6 respectively (after 04/opcode/status).
- The official phone app can hold the device even while the Classic socket opens.
  Disconnect the app if status queries time out.

The uploaded APK also shows the 44 header in CmdManager.A0. Its pixel codec
delegates to native NDKMain.pixelEncode via p057f4/h.java.

## NewAniSendMode2020 (experimental persistent custom slot)

DeviceFunction.java enables it for both DitooMic variants. The opcode is 8C,
not 49. CmdManager.P2 and L0, LightMakeNewModel.y/v/t and p057f4/h.java f()
show this envelope:

- 8C 00 + total encoded length LE32 + slot U8 (start)
- 8C 01 + total encoded length LE32 + chunk index LE16 + <=256 data bytes
- 8C 02 (finish)
- u.java handles a response with subcode 01 and a requested chunk index LE16.

slot-preview builds these packets for a caller-supplied already encoded blob.
It cannot establish that transient 49 inner frames equal the vendor native codec
output, and does not send them. See ASSETS.md for experimental live transfer and unresolved completion semantics.

## Additional shared read commands

42 empty (alarm, CmdManager.k); AC empty (auto-power-off); 79 FF (sleep mode,
CmdManager query). Payload response meanings and DitooMic firmware behavior
remain unverified. No guessed setter payloads are exposed.


## Tool, game and media operations (APK-derived)

Source is the same uploaded build 650; command names below refer to
bluetooth/CmdManager.java and SppProc$CMD_TYPE.java. Hardware testing pending.

| Opcode | Payload | Builder / call site |
| --- | --- | --- |
| 71 | tool ID (0 stopwatch, 1 score, 2 noise, 3 timer) | Z0, ToolServer |
| 72 | 00, action (0 stop, 1 start, 2 reset) | t3, StopwatchFragment |
| 72 | 01, enabled, red LE16, blue LE16 | u3, ScoreboardFragment |
| 72 | 02, 01 on / 02 off | v3, ToolServer |
| 72 | 03, enabled, minutes, seconds | s3, CountDownFragment |
| A0 | enabled, game index (1..15; 0 on exit) | q2, GameModel, GameHorizontalMainFragment |
| 17 / 21 | key (1 left, 2 right, 3 up, 4 down, 5 switch) | u1/v1, GameHorizontalMainFragment |
| 12 | 0 previous / 1 next | T2, SdModel |
| 05 | 0 Bluetooth / 3 SD | x3, SppProc$WORK_MODE |
| 7D / B4 | empty, SD count / info | r0 / p0, SdModel |
| 11 / B8 | track ID / position LE16 | e3 / f3, SdModel |
| B9 | SD play mode byte | R2 |
| 79 | 0 / 1 sleep mode | i3, SleepMainFragment |
| AD | RGB bytes | h3, SleepMainFragment |
| AE | light byte | j3 |
| AB | delayed power-off raw value LE16 | T1, LightSettingServer |
| 5F | signed temperature byte, icon byte | r1, WeatherModel.sendTemp |
| 2B | raw 0/1 flag | q3 |

WeatherUtils.returnType maps icons 01,02,03,04,09,10,11,13,50 to
1..9 with suffix d and 10..18 with suffix n. Temperature is sent as a
signed byte; confirm display-unit configuration before use. Raw SD
position, sleep level, power timer and mode limits require firmware tests.
Scoreboard range 0..999 and countdown 0..59 each are SDK constraints
matching the app UI. SD listing opcode 07 returns multiple records and
is not exposed by the single-response client.


## Alarm and SD response structures (build 650)

Alarm: CmdManager.y0 and AlarmViewModel.a construct ten-byte records:
index, enabled, hour, minute, week_mask, mode, trigger_mode,
frequency_tenths modulo 100, frequency_tenths divided by 100, volume.
These last frequency bytes are base-100, NOT little-endian binary.
AlarmViewModel.c/e map week bits 0=Sunday, 1=Monday through 6=Saturday.
p175r2/b.java a() parses ten records on NewMode (three on OldMode).
SDK validates write bounds but keeps raw mode and trigger values because
sound/animation mapping may vary by model. Frequency fields do not imply
DitooMic FM hardware. Custom alarm GIF/audio uploads are not implemented.

SD list: CmdManager.q0(start,end) sends opcode 07 plus inclusive start and
end LE16. u.java h() decodes count (7D, LE16), item (07), and completion
(14). SdModel.q parses each record after the ACK header: ID LE16,
title byte length LE16, UTF-16BE title. SDK reads one page of up to 128 items,
requires completion and all requested IDs, and does not expose partial
pages as success. No retry or physical validation yet.

Notifications: CmdManager.W and DivoomNotificationListenerService build
opcode 50 with type byte, UTF-8 length byte and text. H.z only logs bytes.
The app truncates to 128 bytes; SDK instead rejects oversize input to
avoid splitting a character. Type/icon ID semantics remain raw; no
automatic notification listener. Planner 57 00 queries enabled state; 57 01 disables it (CmdManager.W0, PlannerMainFragment). Earlier slot-query interpretation was incorrect. Firmware query 97 00 uses CmdManager.B; reply untyped.
