"""Private application data, outside the source tree on Linux and Windows."""
import os
from pathlib import Path
import sys


def data_dir():
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA", "")
        base = Path(local) if local and Path(local).is_absolute() else Path.home() / "AppData" / "Local"
    else:
        xdg = os.environ.get("XDG_DATA_HOME", "")
        base = Path(xdg) if xdg and Path(xdg).is_absolute() else Path.home() / ".local" / "share"
    return base / "interview-lab"


def private_sessions_dir():
    app = data_dir()
    app.mkdir(parents=True, exist_ok=True, mode=0o700)
    directory = app / "sessions"
    directory.mkdir(exist_ok=True, mode=0o700)
    return directory
