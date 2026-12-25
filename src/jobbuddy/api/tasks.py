"""Long jobs started from the UI (run, enrich, recheck, judge, refilter) run as a separate
`python -m jobbuddy ...` process, one at a time, with their output in logs/ui-<kind>.log.

A subprocess rather than a thread: a run can take an hour, must survive a page reload, and
uses the same code path as the terminal command, so the UI can never behave differently."""
import os
import subprocess
import sys
import threading
from pathlib import Path

from .. import paths

_lock = threading.Lock()
_job = {"proc": None, "kind": None, "log": None}

DEFAULT_LIMIT = {"enrich": 80, "recheck": 60, "judge": 20}
MAX_LIMIT = {"enrich": 500, "recheck": 300, "judge": 200}


class Busy(Exception):
    pass


def command(kind, days=None, limit=None):
    if kind == "run":
        return ["run"] + (["--days", str(days)] if days else [])
    if kind == "refilter":
        return ["refilter"]
    n = min(limit or DEFAULT_LIMIT[kind], MAX_LIMIT[kind])
    return [kind, "--limit", str(n)]


def start(kind, days=None, limit=None):
    args = command(kind, days, limit)
    with _lock:
        if _job["proc"] and _job["proc"].poll() is None:
            raise Busy(f"a {_job['kind']} job is already running")
        paths.ensure()
        log = paths.logs_dir() / f"ui-{kind}.log"
        src = str(Path(__file__).resolve().parents[2])        # works from a checkout, installed or not
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [src, os.environ.get("PYTHONPATH")])),
                   PYTHONUNBUFFERED="1")
        with open(log, "w", encoding="utf-8") as fh:
            proc = subprocess.Popen([sys.executable, "-m", "jobbuddy", *args], cwd=paths.home(),
                                    stdout=fh, stderr=subprocess.STDOUT, env=env)
        _job.update(proc=proc, kind=kind, log=log)


def status():
    p = _job["proc"]
    if not p:
        return None
    tail = ""
    try:
        with open(_job["log"], encoding="utf-8", errors="replace") as f:
            tail = "".join(f.readlines()[-25:])
    except OSError:
        pass
    return {"kind": _job["kind"], "running": p.poll() is None, "exit": p.poll(), "tail": tail}
