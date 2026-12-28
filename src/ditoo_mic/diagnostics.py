"""Offline smoke checks and opt-in hardware feature checks."""
from importlib.util import find_spec
import platform
import shutil
import sys
from .commands import extended
from .features.display import PixelFrame, image_packet, animation_packets
from .protocol import decode, Frame
from .features import build_feature


def doctor():
    return {"platform": platform.platform(), "python": platform.python_version(),
            "serial": find_spec("serial") is not None, "images": find_spec("PIL") is not None,
            "bluetoothctl": bool(shutil.which("bluetoothctl")), "sdptool": bool(shutil.which("sdptool")),
            "mpv": bool(shutil.which("mpv")), "hardware_tested": False}


def offline_test():
    checks = []
    def check(name, condition):
        checks.append({"name": name, "status": "pass" if condition else "fail"})
    packet = extended(0x20)
    check("mic request golden", packet.encode().hex() == "010500bd2000e20002")
    check("codec roundtrip", decode(packet.encode()) == packet)
    image = image_packet(PixelFrame.solid((255, 0, 0)))
    check("image codec", decode(image.encode()) == image)
    check("animation encoder", bool(animation_packets([PixelFrame.solid((0, 0, 0)),
                                                       PixelFrame.solid((255, 0, 0))])))
    check("countdown builder", build_feature("countdown", 1, 5, 30)[0].payload == bytes([3, 1, 5, 30]))
    return checks


def hardware_test(client, feature="all", interactive=False):
    results = []
    def run(name, callback):
        try:
            data = callback()
            if isinstance(data, bytes):
                data = data.hex(" ")
            results.append({"name": name, "status": "pass", "data": data})
            return data
        except (OSError, ValueError) as exc:
            results.append({"name": name, "status": "fail", "error": str(exc)})
            return None

    def ask(question):
        print(question + " [y/N] ", file=sys.stderr, end="", flush=True)
        return sys.stdin.readline().strip().lower() == "y"

    display = run("display status / liveness", client.get_display_status)
    if display is None:
        return results
    if feature in ("all", "audio"):
        run("volume query", client.get_volume)
        run("playback query", lambda: client.request(Frame(0x0B)))
    if feature in ("all", "mic"):
        run("wireless microphone query", client.get_mic_status)
        run("karaoke query", lambda: client.get_karaoke().__dict__)
    if feature in ("all", "tools"):
        run("alarm query", client.get_alarm)
        run("sleep mode query", client.get_sleep_mode)
        run("power-off query", client.get_auto_power_off)
    if feature in ("all", "display"):
        if interactive and ask("Temporarily change brightness, then restore it?"):
            original = display["brightness"]
            try:
                def brightness():
                    value = 25 if original != 25 else 50
                    client.set_brightness(value)
                    actual = client.get_display_status()["brightness"]
                    if actual != value:
                        raise ValueError(f"brightness readback {actual}, expected {value}")
                    return actual
                run("brightness roundtrip", brightness)
            finally:
                def restore():
                    client.set_brightness(original)
                    actual = client.get_display_status()["brightness"]
                    if actual != original:
                        raise ValueError("brightness restore readback mismatch")
                    return actual
                run("restore brightness", restore)
        else:
            results.append({"name": "brightness mutation", "status": "skipped"})
        if interactive and display["mode"] == 0 and ask("Show a red image and animation, then return to clock?"):
            try:
                def visual():
                    client.show_image(PixelFrame.solid((255, 0, 0)))
                    if not ask("Is the display solid red?"):
                        raise ValueError("visual verification failed")
                    client.show_animation([PixelFrame.solid((255, 0, 0), 500),
                                           PixelFrame.solid((0, 0, 255), 500)])
                    if not ask("Is red/blue animation looping?"):
                        raise ValueError("visual verification failed")
                    return "user confirmed"
                run("visual display/animation", visual)
            finally:
                run("restore clock", client.show_clock)
        else:
            results.append({"name": "visual display/animation", "status": "skipped",
                            "reason": "interactive confirmation and prior clock mode required"})
    results.append({"name": "recording and streaming", "status": "skipped", "reason": "never automated"})
    return results
