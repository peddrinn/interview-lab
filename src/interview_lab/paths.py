"""Private application data follows XDG. Legacy repo sessions are not moved."""
import os
from pathlib import Path


def data_dir():
    xdg = os.environ.get("XDG_DATA_HOME", "")
    base = Path(xdg) if xdg and Path(xdg).is_absolute() else Path.home() / ".local" / "share"
    return base / "interview-lab"


def private_sessions_dir():
    app = data_dir()
    app.mkdir(parents=True, exist_ok=True, mode=0o700)
    directory = app / "sessions"
    directory.mkdir(exist_ok=True, mode=0o700)
    return directory
