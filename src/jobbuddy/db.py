"""SQLite storage. Schema is versioned with PRAGMA user_version; migrations only ever add.

Design notes
  * postings.url is stored VERBATIM and is the identity of a posting. It is never rebuilt
    from title/company/id (LinkedIn resolves a job by its trailing number alone, so a retyped link can serve an unrelated one).
  * descriptions live in their own table (and an FTS5 index) so the postings table stays small
    enough to scan for analytics.
  * observations record every sighting of a posting in a run (applicant count, link status),
    which is what makes time-to-close and competition-over-time analysable later.
"""
import contextlib
import datetime
import sqlite3

from . import paths

SCHEMA = [
    # ---- v1
    """
    CREATE TABLE companies (
        id INTEGER PRIMARY KEY,
        key TEXT UNIQUE NOT NULL,            -- text.company_key(name)
        name TEXT NOT NULL,
        linkedin_url TEXT,                   -- verbatim from a LinkedIn result/page, never built
        careers_url TEXT,                    -- verbatim board URL returned by the job board
        ats TEXT, ats_slug TEXT, ats_checked_at TEXT,
        industry TEXT,
        employer_type TEXT,                  -- direct / consultancy / recruiter
        followed INTEGER NOT NULL DEFAULT 0,
        hidden INTEGER NOT NULL DEFAULT 0,
        applied_before INTEGER NOT NULL DEFAULT 0,
        history TEXT, history_on TEXT,       -- outcome and date of the latest application there
        note TEXT,
        first_seen TEXT, last_seen TEXT
    );
    CREATE TABLE postings (
        id INTEGER PRIMARY KEY,
        url TEXT UNIQUE NOT NULL,            -- verbatim; the identity of a posting
        role_key TEXT,
        company_id INTEGER REFERENCES companies(id),
        title TEXT NOT NULL,
        location TEXT, country TEXT, remote INTEGER DEFAULT 0,
        posted_date TEXT, first_seen TEXT, last_seen TEXT,
        portal TEXT, origin TEXT,
        verdict TEXT NOT NULL DEFAULT 'unknown',   -- match / flagged / filtered / unknown (advert not read yet)
        filter_bucket TEXT, filter_reason TEXT, evidence TEXT,
        flags TEXT,                          -- values tags, comma-separated
        shape TEXT, ai_tier TEXT, ai_density INTEGER, signal REAL, score REAL,
        employer_type TEXT, sponsorship TEXT,
        work_mode TEXT,                      -- remote / hybrid / onsite / unknown
        remote_scope TEXT,                   -- worldwide / europe / eu / FR,DE / elsewhere / unspecified
        visa TEXT,                           -- offered / none / local_only / clearance / unstated / unknown
        access TEXT, access_note TEXT,       -- workplace.ACCESS, and the sentence that decided it
        applicants TEXT, applicants_n INTEGER,
        language TEXT, employment_type TEXT,
        link_status TEXT, checked_at TEXT, closed_at TEXT,
        careers_url TEXT,
        skill_match REAL,
        dup_group INTEGER, dup_primary INTEGER,    -- same vacancy from several companies; 1 = the one shown
        judgement_tier TEXT, judgement TEXT,
        ai_verdict TEXT, ai_score INTEGER, ai_summary TEXT, ai_json TEXT, ai_model TEXT, judged_at TEXT,
        user_state TEXT NOT NULL DEFAULT '', -- saved / applied / dismissed / interviewing
        user_note TEXT,
        updated_at TEXT
    );
    CREATE INDEX postings_company ON postings(company_id);
    CREATE INDEX postings_verdict ON postings(verdict, posted_date);
    CREATE INDEX postings_first_seen ON postings(first_seen);
    CREATE INDEX postings_role ON postings(role_key);
    CREATE INDEX postings_access ON postings(access);
    CREATE INDEX postings_dup ON postings(dup_group) WHERE dup_group IS NOT NULL;
    CREATE TABLE descriptions (
        posting_id INTEGER PRIMARY KEY REFERENCES postings(id) ON DELETE CASCADE,
        text TEXT NOT NULL,
        source TEXT,                         -- linkedin / careers:<board> / board
        guard TEXT,                          -- posting_guard verdict line
        fetched_at TEXT
    );
    CREATE VIRTUAL TABLE posting_fts USING fts5(title, company, body, tokenize='unicode61 remove_diacritics 2');
    CREATE TABLE posting_skills (
        posting_id INTEGER REFERENCES postings(id) ON DELETE CASCADE,
        skill TEXT NOT NULL,
        required INTEGER NOT NULL DEFAULT 1,
        PRIMARY KEY (posting_id, skill)
    );
    CREATE INDEX posting_skills_skill ON posting_skills(skill);
    CREATE TABLE runs (
        id INTEGER PRIMARY KEY,
        kind TEXT, args TEXT,
        started_at TEXT, finished_at TEXT, status TEXT,
        pooled INTEGER, new INTEGER, matches INTEGER, filtered INTEGER,
        summary TEXT, log_path TEXT
    );
    CREATE TABLE observations (
        posting_id INTEGER REFERENCES postings(id) ON DELETE CASCADE,
        run_id INTEGER REFERENCES runs(id),
        seen_at TEXT, applicants_n INTEGER, link_status TEXT,
        PRIMARY KEY (posting_id, run_id)
    );
    CREATE TABLE applications (
        id INTEGER PRIMARY KEY,
        company TEXT, company_key TEXT, role TEXT, url TEXT, applied_on TEXT, notes TEXT,
        outcome TEXT,                        -- offer / interviewed / rejected / applied
        decided_on TEXT, decision TEXT, source TEXT
    );
    CREATE INDEX applications_company ON applications(company_key);
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT);   -- incl. the profile
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
    """,
]


def now():
    return datetime.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def today():
    return datetime.date.today().isoformat()


def connect(path=None, threads=False):
    """threads=True lets the web server open a connection in one worker thread and close it in
    another (FastAPI runs a request's dependency setup and teardown in its threadpool). A
    connection is still only ever used by one request at a time."""
    if path is None:
        paths.ensure()
        path = paths.db_path()
    con = sqlite3.connect(path, timeout=30, check_same_thread=not threads)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    migrate(con)
    return con


def migrate(con):
    version = con.execute("PRAGMA user_version").fetchone()[0]
    for i, script in enumerate(SCHEMA[version:], start=version + 1):
        con.executescript(script)
        con.execute(f"PRAGMA user_version = {i}")
    con.commit()


@contextlib.contextmanager
def tx(con):
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise


def set_description(con, posting_id, text, source, guard=None):
    """Store/replace a description and keep the FTS index in step."""
    con.execute("INSERT INTO descriptions(posting_id, text, source, guard, fetched_at) "
                "VALUES (?,?,?,?,?) ON CONFLICT(posting_id) DO UPDATE SET text=excluded.text, "
                "source=excluded.source, guard=excluded.guard, fetched_at=excluded.fetched_at",
                (posting_id, text, source, guard, now()))
    row = con.execute("SELECT p.title, c.name FROM postings p LEFT JOIN companies c "
                      "ON c.id = p.company_id WHERE p.id = ?", (posting_id,)).fetchone()
    con.execute("DELETE FROM posting_fts WHERE rowid = ?", (posting_id,))
    con.execute("INSERT INTO posting_fts(rowid, title, company, body) VALUES (?,?,?,?)",
                (posting_id, row["title"] if row else "", row["name"] if row else "", text))
