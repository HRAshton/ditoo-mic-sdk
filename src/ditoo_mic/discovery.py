"""Read-only OS discovery. No pairing, connection or active scan."""
import re
import shutil
import subprocess
import sys

MAC = r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}"


def _run(executable, *args):
    path = shutil.which(executable)
    if not path:
        raise OSError(f"{executable} not installed or not on PATH")
    try:
        proc = subprocess.run([path, *args], capture_output=True, text=True,
                              timeout=12, check=False)
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(f"{executable} timed out") from exc
    if proc.returncode:
        raise OSError(f"{executable}: {proc.stderr.strip() or 'command failed'}")
    return proc.stdout


def paired_devices():
    """List Linux BlueZ paired devices. No filtering by marketing name."""
    if not sys.platform.startswith("linux"):
        raise OSError("paired device discovery needs Linux BlueZ; use ports on Windows")
    try:
        output = _run("bluetoothctl", "devices", "Paired")
    except OSError:
        output = _run("bluetoothctl", "paired-devices")
    return [{"address": match[1], "name": match[2]}
            for line in output.splitlines()
            if (match := re.fullmatch(r"Device (" + MAC + r") (.+)", line.strip()))]


def spp_channels(address: str):
    """Discover SPP RFCOMM channels using BlueZ's sdptool, not a guess."""
    if not re.fullmatch(MAC, address):
        raise ValueError("invalid Bluetooth MAC")
    if not sys.platform.startswith("linux"):
        raise OSError("SDP discovery needs Linux BlueZ sdptool")
    output = _run("sdptool", "browse", address)
    channels = set()
    for block in re.split(r"(?=Service Name:)", output):
        if re.search(r"Serial Port|\(0x1101\)", block, re.I):
            channels.update(int(c) for c in re.findall(r"Channel:\s*(\d+)", block)
                            if 1 <= int(c) <= 30)
    return sorted(channels)
