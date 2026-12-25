"""Where Job Buddy keeps its data. Nothing personal is ever written inside the package.

The data home is, in order: $JOBBUDDY_HOME, $XDG_DATA_HOME/jobbuddy, ~/.local/share/jobbuddy.
"""
import os
from pathlib import Path


def home() -> Path:
    env = os.environ.get("JOBBUDDY_HOME")
    if env:
        return Path(env).expanduser()
    xdg = os.environ.get("XDG_DATA_HOME")
    return (Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share") / "jobbuddy"


def db_path() -> Path:
    return home() / "jobbuddy.db"


def logs_dir() -> Path:
    return home() / "logs"


def digests_dir() -> Path:
    return home() / "digests"


def ensure() -> Path:
    h = home()
    for d in (h, logs_dir(), digests_dir()):
        d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(h, 0o700)          # the DB can hold an application history
    except OSError:
        pass
    return h
