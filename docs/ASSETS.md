# Experimental native asset transfers

The original app calls p057f4/h.java g() for both ordinary and stored pixel
data, delegating to native NDKMain.pixelEncode. The independently documented
AA palette encoding is a candidate output, not a proven native match for
persistent assets. --encoded accepts an already native-encoded binary blob.
The SDK can encode existing GIF/PNG files; video conversion is external.

All live uploads require --experimental, or allow_experimental=True in
Python. Dry-run never opens Bluetooth. Stored writes can replace entire
channel contents. Android's channel inventory is phone-local, so there is
no verified device endpoint for listing/restoring individual stored assets.

Commands:

    ditoo --dry-run animation-save animation.gif --slot 0
    ditoo animation-save animation.gif --slot 0 --experimental
    ditoo slot-select 0
    ditoo --dry-run asset-set icon.png --kind notification --index 0
    ditoo --dry-run boot-asset startup.gif --enabled 1
    ditoo --dry-run planner-set icon.png --count 1 --index 0 --start-hour 7 --start-minute 0 --end-hour 8 --end-minute 0 --voice 0 --play-mode 0 --week-mask 127

All accept --encoded for a vendor-encoded blob; --resize for image loading.
The planner command sends one record; all records should be supplied with
consistent count and indexes. Readback is enabled state only.

## Protocol evidence

LightMakeNewModel.r/y starts 8C 00 (length LE32, slot), sends 8C 01
(length LE32, chunk index LE16, up to 256 bytes) and 8C 02 finish.
u.java h() posts B1 ACK event to initiate upload and handles 8C 01
with requested LE16 resend index. SDK waits for initialization, accepts
B1 or matching 8C 00 reply, handles bounded requested resends and reports
transfer-sent after a quiet timeout. The app updates its local database
without a proven completion ACK. No persistent-save verification is
claimed; 512,000 bytes is an SDK resource limit, not firmware capacity.

CmdManager.O2 and h.o(true), h.s(false) produce 56 planner:
count,index,start hour/minute,end hour/minute,0,voice,play mode,week mask,
data length LE16 and native encoded pixel bytes. Notification 3C follows
type index (skip reserved 8), length LE16, encoded data (CmdManager.Y).
Alarm 51, celebration 55, rhythm B7 and boot 52 use default 16x16 framing:
index or enabled byte, total length LE16, chunk index U8, <=200 data bytes.
These paths need physical testing and do not imply verified asset storage.
