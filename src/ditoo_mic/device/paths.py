import os
from pathlib import Path

def home():
    return Path(os.environ.get("DITOO_HOME", str(Path.home() / ".ditoo")))


def private_home():
    path = home()
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    return path
