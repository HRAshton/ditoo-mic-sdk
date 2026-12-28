"""Synchronous, single-owner device session. No background threads."""
from collections import deque
from .alarms import Alarm, decode_alarms
from datetime import datetime
from time import monotonic, sleep
from .commands import Command, KaraokeConfig, RecordAction, clock, extended, level, record
from .protocol import Frame, FrameReader, ProtocolError
from .transport import Transport
from .display import PixelFrame, image_packet, animation_packets, design_mode, clock_mode


class Client:
    def __init__(self, transport: Transport, *, model: str = "DitooMic", timeout: float = 5):
        if model not in ("DitooMic", "DitooMic5") or not 0 < timeout <= 300:
            raise ValueError("invalid model or timeout")
        self.transport = transport
        self.model = model
        self.timeout = timeout
        self.reader = FrameReader()
        self.pending: deque[Frame] = deque()
        self._dirty_opcodes: set[int] = set()
        self._failed = False

    def __enter__(self) -> "Client":
        self.reader = FrameReader()
        self.pending.clear()
        self.transport.connect()
        self._dirty_opcodes.clear()
        self._failed = False
        return self

    def __exit__(self, *exc: object) -> None:
        self.transport.close()

    def send(self, frame: Frame) -> None:
        """Write request bytes. Does not claim hardware acknowledgement."""
        # A write may leave an ACK on the wire even when it returns no data.
        self._dirty_opcodes.add(frame.opcode)
        self._write(frame)

    def _write(self, frame):
        if self._failed:
            raise ProtocolError("session desynchronized; reconnect before sending")
        try:
            self.transport.send(frame.encode())
        except (OSError, ValueError):
            self._failed = True
            raise

    def _synchronize(self):
        """Drain ordered replies using a read with a distinct opcode."""
        if self._failed:
            raise ProtocolError("session desynchronized; reconnect before requesting")
        if not self._dirty_opcodes:
            return
        for opcode, minimum in ((Command.GET_DISPLAY_MODE, 7),
                                (Command.GET_VOLUME, 1), (Command.GET_PLAYBACK, 1)):
            if opcode not in self._dirty_opcodes:
                try:
                    data = self._exchange(Frame(opcode))
                    if len(data) < minimum:
                        raise ProtocolError("short synchronization response")
                except (OSError, ValueError):
                    self._failed = True
                    raise
                self._dirty_opcodes.clear()
                return
        self._failed = True
        raise ProtocolError("no distinct synchronization opcode; reconnect")

    def request(self, frame: Frame) -> bytes:
        """Wait for matching 04 <opcode> 55 [subcommand] response.

        No correlation IDs exist. Use one client/session and one in-flight
        request. Reconnect after timeout; late replies can otherwise be stale.
        """
        self._synchronize()
        try:
            return self._exchange(frame)
        except (OSError, ValueError):
            self._failed = True
            raise

    def _exchange(self, frame):
        self.pending.clear()
        self._write(frame)
        end = monotonic() + self.timeout
        while monotonic() < end:
            if not self.pending:
                data = self.transport.recv(4096)
                if not data:
                    raise OSError("device disconnected")
                self.pending.extend(self.reader.feed(data))
            while self.pending:
                response = self.pending.popleft()
                if response.opcode != Command.ACK or not response.payload:
                    continue
                if response.payload[0] != frame.opcode:
                    continue
                if len(response.payload) < 2:
                    raise ProtocolError("truncated acknowledgement")
                data = response.payload[2:]
                if frame.opcode == Command.EXTENDED:
                    if not data or data[0] != frame.payload[0]:
                        continue
                    data = data[1:]
                if response.payload[1] != 0x55:
                    raise ProtocolError("device returned non-success status")
                return data
        raise TimeoutError("no matching device response")

    def get_karaoke(self) -> KaraokeConfig:
        return KaraokeConfig.from_response(self.request(extended(0x1E)))

    def set_karaoke(self, config: KaraokeConfig) -> None:
        self.send(config.frame(self.model))

    def recording(self, action: RecordAction) -> bytes | None:
        frame = record(action)
        if action == RecordAction.STATUS:
            return self.request(frame)
        self.send(frame)
        return None

    def get_mic_status(self) -> bytes:
        return self.request(extended(0x20))

    def get_volume(self) -> int:
        data = self.request(Frame(Command.GET_VOLUME))
        if not data:
            raise ProtocolError("missing volume")
        return data[0]

    def set_volume(self, value: int) -> None:
        self.send(level(Command.SET_VOLUME, value))

    def set_brightness(self, value: int) -> None:
        self.send(level(Command.BRIGHTNESS, value))

    def set_time(self, when: datetime) -> None:
        self.send(clock(when))


    def show_clock(self):
        self.send(clock_mode())

    def show_image(self, frame: PixelFrame, *, switch=True):
        self.show_packets([image_packet(frame)], switch=switch)

    def show_animation(self, frames, *, switch=True):
        self.show_packets(animation_packets(frames), switch=switch)

    def show_packets(self, frames, *, switch=True):
        if not frames or any(f.opcode not in (0x44, 0x49) for f in frames):
            raise ValueError("expected transient display packets")
        if switch:
            self.send(design_mode())
            sleep(1.5)
        for i, frame in enumerate(frames):
            if i:
                sleep(0.03)
            self.send(frame)

    def get_display_status(self):
        data = self.request(Frame(Command.GET_DISPLAY_MODE))
        if len(data) < 7:
            raise ProtocolError("display response too short")
        return {"mode": data[0], "brightness": data[6], "raw_hex": data.hex(" ")}

    def get_alarm(self):
        return self.request(Frame(0x42))

    def get_auto_power_off(self):
        return self.request(Frame(0xAC))

    def get_sleep_mode(self):
        return self.request(Frame(0x79, bytes([255])))

    def feature(self, name: str, *values) -> bytes | None:
        """Execute a validated registry feature; writes are not ACK-confirmed."""
        from .features import build_feature
        frame, query = build_feature(name, *values)
        if query:
            return self.request(frame)
        self.send(frame)
        return None


    def get_alarms(self):
        return decode_alarms(self.get_alarm())

    def set_alarm(self, alarm: Alarm):
        self.send(alarm.frame())

    def list_sd(self, start: int = 0, limit: int = 100):
        """Read one bounded page; 07 records followed by 14 end marker."""
        if type(start) is not int or type(limit) is not int or not 0 <= start <= 65535 or not 1 <= limit <= 128:
            raise ValueError("SD start must be 0..65535 and limit 1..128")
        data = self.request(Frame(0x7D))
        if len(data) < 2:
            raise ProtocolError("missing SD track count")
        count = int.from_bytes(data[:2], "little")
        end = min(count, start + limit)
        if start >= end:
            return {"count": count, "tracks": [], "next_start": None}
        self.pending.clear()
        self.send(Frame(0x07, start.to_bytes(2, "little") + (end - 1).to_bytes(2, "little")))
        tracks = {}
        deadline = monotonic() + self.timeout
        while monotonic() < deadline:
            if not self.pending:
                chunk = self.transport.recv(4096)
                if not chunk:
                    raise OSError("device disconnected during SD listing")
                self.pending.extend(self.reader.feed(chunk))
            while self.pending:
                reply = self.pending.popleft()
                if reply.opcode != 4 or len(reply.payload) < 2 or reply.payload[0] not in (0x07, 0x14):
                    continue
                if reply.payload[1] != 0x55:
                    raise ProtocolError("SD listing rejected")
                if reply.payload[0] == 0x14:
                    if set(tracks) != set(range(start, end)):
                        raise ProtocolError("SD listing ended before all requested IDs arrived")
                    return {"count": count, "tracks": [{"id": i, "title": tracks[i]} for i in sorted(tracks)],
                            "next_start": end if end < count else None}
                item = reply.payload[2:]
                if len(item) < 4:
                    raise ProtocolError("truncated SD track")
                index = int.from_bytes(item[:2], "little")
                length = int.from_bytes(item[2:4], "little")
                if index not in range(start, end) or len(item) != 4 + length or length % 2:
                    raise ProtocolError("invalid SD track index or UTF-16 length")
                try:
                    tracks[index] = item[4:].decode("utf-16-be")
                except UnicodeDecodeError as exc:
                    raise ProtocolError("invalid SD track title") from exc
        raise TimeoutError("SD list completion marker not received")


    def get_display_settings(self):
        from .settings import display_settings
        return display_settings(self.request(Frame(Command.GET_DISPLAY_MODE)))

    def get_power_schedules(self):
        from .settings import decode_power
        return decode_power(self.request(Frame(0x1F,bytes([0]))))

    def save_encoded_animation(self,encoded,slot,*,allow_experimental=False):
        from .slots import upload_slot
        return upload_slot(self,encoded,slot,allow_experimental=allow_experimental)

    def save_animation(self,frames,slot,*,allow_experimental=False):
        from .display import encode_slot_animation
        return self.save_encoded_animation(encode_slot_animation(frames),slot,
                                           allow_experimental=allow_experimental)

    def send_assets(self,frames,*,allow_experimental=False):
        """Send one complete experimental asset sequence."""
        if allow_experimental is not True:
            raise ValueError("asset writes require allow_experimental=True")
        frames=list(frames)
        if not frames or len(frames)>256 or any(f.opcode not in (0x51,0x52,0x55,0x56,0x3C,0xB7,0x7C,0x86,0x6E) for f in frames):
            raise ValueError("unsupported asset sequence")
        for frame in frames:
            self.send(frame)
            sleep(.03)
        return {"status":"sent","acknowledged":False}


    def list_celebrations(self):
        """Read all ten 53 records; the APK completes on record index 9."""
        from .settings import decode_celebration
        self._synchronize()
        self.pending.clear()
        self.send(Frame(0x53))
        records={}
        deadline=monotonic()+self.timeout
        while monotonic()<deadline:
            if not self.pending:
                chunk=self.transport.recv(4096)
                if not chunk:
                    raise OSError("device disconnected during celebration query")
                self.pending.extend(self.reader.feed(chunk))
            while self.pending:
                reply=self.pending.popleft()
                if reply.opcode!=4 or len(reply.payload)<2 or reply.payload[0]!=0x53:
                    continue
                if reply.payload[1]!=0x55:
                    raise ProtocolError("celebration query rejected")
                record=decode_celebration(reply.payload[2:])
                records[record["index"]]=record
                if len(records)==10:
                    return [records[i] for i in range(10)]
        raise TimeoutError("incomplete celebration query")

    def get_sleep_scene(self):
        from .settings import decode_sleep
        return decode_sleep(self.request(Frame(0xA2)))

    def show_led_text(self,text,glyphs,*,speed=3,allow_experimental=False):
        from .led import led_font_packets
        return self.send_assets(led_font_packets(text,glyphs,speed),
                                allow_experimental=allow_experimental)

    def recording_state(self):
        data=self.recording(RecordAction.STATUS)
        if not data:
            raise ProtocolError("missing recording state")
        return {"code":data[0],"state":{1:"recording",2:"playing",3:"idle"}.get(data[0],"unknown")}

    def mic_state(self):
        data=self.get_mic_status()
        if not data:
            raise ProtocolError("missing microphone status")
        return {"code":data[0],"warning":data[0]==0}
