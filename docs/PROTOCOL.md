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
