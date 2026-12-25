"""One-off import from `jobradar`, the tool Job Buddy replaces. Reads the old database, never writes it.

Copies companies, postings, adverts, skills, runs, sightings, applications and your own marks, then
re-labels everything with the current profile. Run it on an empty Job Buddy database.
"""
import sqlite3
from pathlib import Path

from . import db, refilter, store
from .text import role_key

TABLES = ("companies", "postings", "descriptions", "posting_skills", "runs", "observations", "applications")
BUCKET = {
    "not engineering": "not_engineering", "title not target": "title_not_target",
    "lead/manager/founding title": "title_rejected", "posting language": "unreadable", "geography": "geography",
    "junior / study programme": "junior", "stack mismatch": "stack", "job requires another language": "language",
    "not enough AI": "insufficient_focus", "PhD required": "phd", "no sponsorship / local only": "sponsorship",
    "values (defence/gambling/alcohol)": "values", "Middle-East conflict flag": "values",
    "not judged (applied-company skip, pre-radar)": "not_judged",
}
SHAPE = {"application/backend": "application", "platform/MLOps": "platform"}


def run(con, old_path, log=print):
    old_path = Path(old_path).expanduser().resolve()
    if old_path.is_dir():
        old_path = old_path / "data" / "jobradar.db"
    if not old_path.exists():
        raise SystemExit(f"no jobradar database at {old_path}")
    if con.execute("SELECT COUNT(*) FROM postings").fetchone()[0]:
        raise SystemExit("Job Buddy already has postings; the import is only for an empty database.")
    old = sqlite3.connect(f"{old_path.as_uri()}?mode=ro", uri=True)
    old.row_factory = sqlite3.Row
    with db.tx(con):
        for t in TABLES:
            have = {r[1] for r in old.execute(f"PRAGMA table_info({t})")}
            cols = [r[1] for r in con.execute(f"PRAGMA table_info({t})") if r[1] in have]
            rows = old.execute(f"SELECT {', '.join(cols)} FROM {t}").fetchall()
            con.executemany(f"INSERT INTO {t}({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", map(tuple, rows))
            log(f"  {t}: {len(rows):,}")
        con.execute("UPDATE postings SET access = 'home' WHERE access = 'spain'")
        for a, b in BUCKET.items():
            con.execute("UPDATE postings SET filter_bucket = ? WHERE filter_bucket = ?", (b, a))
        for a, b in SHAPE.items():
            con.execute("UPDATE postings SET shape = ? WHERE shape = ?", (b, a))
        con.execute("UPDATE runs SET status = 'interrupted' WHERE status = 'running'")
        for r in con.execute("SELECT p.id, p.title, p.location, p.country, c.name FROM postings p "
                             "JOIN companies c ON c.id = p.company_id").fetchall():
            con.execute("UPDATE postings SET role_key = ?, country = ? WHERE id = ?",
                        ("|".join(role_key(r["name"], r["title"])), store.market_of(r["location"]) or r["country"], r["id"]))
        con.execute("INSERT INTO posting_fts(rowid, title, company, body) SELECT p.id, p.title, c.name, d.text "
                    "FROM postings p JOIN companies c ON c.id = p.company_id JOIN descriptions d ON d.posting_id = p.id")
    old.close()
    from . import settings
    if settings.configured(con):
        store.apply_profile(con, settings.profile(con))
        refilter.run(con, log)
    else:
        log("set up your profile, then run `jobbuddy refilter` to re-judge these postings against it")
