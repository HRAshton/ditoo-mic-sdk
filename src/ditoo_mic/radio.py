"""Optional host-side Internet radio; never implies FM tuner support."""
import shutil
import subprocess
from urllib.parse import urlsplit


def validate_url(url):
    if not isinstance(url, str) or len(url) > 4096 or any(ord(c) < 32 for c in url):
        raise ValueError("invalid stream URL")
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("use an HTTP(S) stream URL without embedded credentials")
    return url


class Radio:
    def __init__(self):
        self.process = None

    def status(self):
        return {"status": "playing" if self.process is not None and self.process.poll() is None else "stopped",
                "routing": "host default audio output", "fm": False}

    def play(self, url):
        url = validate_url(url)
        executable = shutil.which("mpv")
        if not executable:
            raise OSError("install mpv and add it to PATH")
        self.stop()
        self.process = subprocess.Popen([executable, "--no-config", "--no-video", "--no-terminal",
                                         "--ytdl=no", "--", url], stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"status": "started", "routing": "host default audio output", "fm": False}

    def stop(self):
        if self.process is not None:
            process, self.process = self.process, None
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        return self.status()
