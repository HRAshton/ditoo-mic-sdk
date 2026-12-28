"""Build a local, platform-specific executable with optional extras installed."""
from pathlib import Path
import subprocess
import sys
import tempfile

def main():
    with tempfile.TemporaryDirectory() as directory:
        entry = Path(directory) / "ditoo_entry.py"
        entry.write_text("from ditoo_mic.cli import main\nraise SystemExit(main())\n", encoding="utf-8")
        subprocess.run([sys.executable, "-m", "PyInstaller", "--onefile", "--name", "ditoo",
                        "--copy-metadata", "ditoo-mic-sdk", "--collect-submodules", "serial", "--collect-submodules", "PIL",
                        str(entry)], check=True)

if __name__ == "__main__":
    main()
