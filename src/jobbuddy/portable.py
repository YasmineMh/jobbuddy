"""Move Job Buddy between machines without putting personal data in git.

    jobbuddy export ~/jobbuddy-backup.zip     on the old machine
    jobbuddy import ~/jobbuddy-backup.zip     on the new one

The zip holds a consistent snapshot of the database (safe to take while the dashboard runs): your
profile, settings, postings and application history. Keep it private. Import keeps the database it
replaces next to it, with a timestamp.
"""
import datetime
import json
import os
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from . import db, paths

NAME = "jobbuddy.db"


def _backup(src, dst):
    a, b = sqlite3.connect(src), sqlite3.connect(dst)
    try:
        with b:
            a.backup(b)
    finally:
        a.close()
        b.close()


def export(path):
    path, source = Path(path).expanduser().resolve(), paths.db_path()
    if not source.exists():
        print(f"no database at {source}")
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp) / NAME
        _backup(source, snap)
        con = sqlite3.connect(snap)
        counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("postings", "companies", "applications")}
        version = con.execute("PRAGMA user_version").fetchone()[0]
        con.close()
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(snap, NAME)
            z.writestr("manifest.json", json.dumps({"created": db.now(), "schema": version, "counts": counts}, indent=2))
    os.chmod(path, 0o600)
    print(f"exported to {path}: {counts['postings']:,} postings, {counts['applications']:,} applications")
    print("It holds your profile and application history: keep it private.")
    return 0


def restore(path):
    path, target = Path(path).expanduser().resolve(), paths.db_path()
    if not zipfile.is_zipfile(path):
        print(f"{path} is not a Job Buddy export")
        return 1
    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as tmp:
        if NAME not in z.namelist():
            print("not a Job Buddy export (no database inside)")
            return 1
        z.extract(NAME, tmp)
        incoming = Path(tmp) / NAME
        try:
            con = sqlite3.connect(incoming)
            ok = con.execute("PRAGMA integrity_check").fetchone()[0]
            version = con.execute("PRAGMA user_version").fetchone()[0]
            con.close()
        except sqlite3.DatabaseError as e:
            ok, version = str(e), 0
        if ok != "ok" or version > len(db.SCHEMA):
            print(f"cannot use that database ({ok if ok != 'ok' else 'made by a newer version'}); nothing changed")
            return 1
        paths.ensure()
        if target.exists():
            keep = target.with_name(f"jobbuddy.before-import-{datetime.datetime.now():%Y%m%d-%H%M%S}.db")
            _backup(target, keep)
            print(f"your current database is kept as {keep}")
        for suffix in ("-wal", "-shm"):
            Path(str(target) + suffix).unlink(missing_ok=True)
        shutil.copyfile(incoming, target)
    con = db.connect()
    print(f"imported {con.execute('SELECT COUNT(*) FROM postings').fetchone()[0]:,} postings")
    con.close()
    return 0
