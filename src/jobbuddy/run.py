"""A run: fetch, read, judge, store.

  1. every enabled source is searched (sources/);
  2. postings already in the database are only marked as seen again; the same vacancy under another
     URL or city is skipped;
  3. LinkedIn results come without their advert, so each one whose TITLE passes your rules is opened
     once. That single page gives the advert, the live location, the applicant count and whether it
     is closed. If LinkedIn doesn't answer, the posting waits as 'unknown' and the next run retries it;
  4. the rules decide (gates/), matches elsewhere get their link checked, everything is stored;
  5. careers pages are looked up, re-posts grouped, and the AI judge reads new matches if it is on.
"""
import concurrent.futures
import datetime
import json
import time

from . import db, dedupe, digest, enrich, history, judge, paths, settings, sources, store
from .gates import Gatekeeper, Posting
from .http import Client
from .score import Scorer
from .sources import linkedin
from .text import role_key

RETRY_DAYS = 14


class Log:
    """Prints and appends to the run's log file."""

    def __init__(self, path):
        self.path = path

    def __call__(self, *parts):
        line = " ".join(str(p) for p in parts)
        print(line, flush=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now():%H:%M:%S}] {line}\n")


def default_days(con):
    """Days since the last successful run (1-30), so irregular runs leave no gap."""
    last = con.execute("SELECT MAX(started_at) FROM runs WHERE kind = 'run' AND status = 'ok'").fetchone()[0]
    if not last:
        return 7
    return max(1, min(30, (datetime.datetime.now() - datetime.datetime.fromisoformat(last)).days + 1))


def followed_boards(con):
    """Boards of companies you follow, or that matched in the last six months."""
    out = {}
    for ats, slug in con.execute(
            "SELECT ats, ats_slug FROM companies WHERE ats_slug IS NOT NULL AND hidden = 0 AND (followed = 1 OR id IN "
            "(SELECT company_id FROM postings WHERE verdict = 'match' AND first_seen >= date('now', '-180 day')))"):
        out.setdefault(ats, []).append(slug)
    return out


def run(con, days=None, pages=None, board_days=45, enrich_limit=40, use_judge=True, http=None, log=None):
    if not settings.configured(con):
        raise SystemExit("Set up your profile first: `jobbuddy serve`, then the Setup page.")
    paths.ensure()
    log_path = paths.logs_dir() / f"run-{datetime.datetime.now():%Y%m%d-%H%M%S}.log"
    log = log or Log(log_path)
    # Runs go one at a time (cfr. api/tasks.py), so one still 'running' here was interrupted.
    con.execute("UPDATE runs SET status = 'interrupted' WHERE status = 'running'")
    days = days or default_days(con)
    run_id = con.execute("INSERT INTO runs(kind, args, started_at, status, log_path) VALUES ('run', ?, ?, 'running', ?)",
                         (json.dumps({"days": days, "pages": pages, "board_days": board_days}), db.now(),
                          str(log_path))).lastrowid
    con.commit()
    t0, status, out = time.time(), "failed", {}
    try:
        out = _run(con, run_id, days, pages, board_days, enrich_limit, use_judge, http or Client(), log)
        status = "ok"
    except BaseException as e:             # including Ctrl-C: keep the run row honest
        out = {"error": repr(e)}
        raise
    finally:
        con.rollback()
        con.execute("UPDATE runs SET finished_at = ?, status = ?, pooled = ?, new = ?, matches = ?, filtered = ?, "
                    "summary = ? WHERE id = ?", (db.now(), status, out.get("pooled"), out.get("new"), out.get("match"),
                                                 out.get("filtered"), json.dumps(out), run_id))
        con.commit()
        log(f"run {run_id} {status} in {int(time.time() - t0)}s")
    digest.build(con, run_id)
    log(f"digest: {digest.path_for(run_id)}")
    return run_id


def _run(con, run_id, days, pages, board_days, enrich_limit, use_judge, http, log):
    profile, cfg = settings.profile(con), settings.get(con, "sources")
    gate, scorer = Gatekeeper(profile), Scorer(profile)
    warn = history.refresh(con, profile)
    if warn:
        log(warn)
    log(f"run {run_id}: last {days} day(s)")
    jobs, errors = sources.fetch_all(cfg, sources.Fetch(
        http, days=days, board_days=board_days, pages=pages or 0, title_ok=gate.title_ok,
        followed=followed_boards(con), log=log))
    blocked = [s.lower() for s in profile.blocked_sites]
    jobs = [j for j in jobs if not any(b in j.url.lower() for b in blocked)]

    fresh, again = _split_known(con, jobs, run_id)
    waiting = _waiting(con)
    log(f"{len(jobs)} postings found | {again} seen before | {len(fresh)} new"
        + (f" | {len(waiting)} unread from earlier runs" if waiting else ""))
    if not jobs and errors:
        raise RuntimeError("no source answered: " + "; ".join(f"{k} {v}" for k, v in errors.items()))

    stats = {"match": 0, "flagged": 0, "filtered": 0, "unknown": 0}
    todo = fresh + waiting
    to_read = sum(1 for j in todo if not j.description and gate.title_ok(j.title))
    if to_read:
        log(f"reading {to_read} adverts on LinkedIn (about {max(1, round(to_read * 1.5 / 60))} min)")
    checks = []
    for i, j in enumerate(todo):
        verdict, pid = _judge_job(con, j, run_id, gate, scorer, http)
        stats[verdict] += 1
        if verdict in ("match", "flagged") and not linkedin.job_id(j.url):
            checks.append((pid, j.url))
        if (i + 1) % 25 == 0:
            con.commit()
        if (i + 1) % 500 == 0:
            log(f"  {i + 1} of {len(todo)} judged, {stats['match']} matches so far")
    con.commit()
    _check_links(con, checks, run_id, http)
    log(f"judged: {stats}")

    if enrich_limit:
        enrich.careers(con, enrich_limit, http, profile, log)
    history.mark_companies(con)
    store.label_companies(con)
    con.commit()
    dedupe.run(con, log)
    ai = settings.get(con, "ai")
    if use_judge and ai["provider"] != "off" and ai["auto_per_run"]:
        judge.run(con, log=log)
    return {"pooled": len(jobs), "seen_again": again, "new": len(fresh), "days": days, "source_errors": errors, **stats}


def _split_known(con, jobs, run_id):
    known = {r[0]: r[1] for r in con.execute("SELECT url, id FROM postings")}
    roles = {r[0] for r in con.execute("SELECT role_key FROM postings WHERE role_key IS NOT NULL")}
    fresh, again, today = [], 0, db.today()
    for j in jobs:
        pid = known.get(j.url)
        if pid:
            con.execute("UPDATE postings SET last_seen = ? WHERE id = ?", (today, pid))
            store.observe(con, pid, run_id, j.applicants)
            again += 1
            continue
        key = "|".join(role_key(j.company, j.title))
        if key not in roles:
            roles.add(key)
            fresh.append(j)
    con.commit()
    return fresh, again


def _waiting(con):
    """Postings LinkedIn didn't let us read last time."""
    return [sources.Job(url=r["url"], title=r["title"], company=r["company"], location=r["location"] or "",
                        date=r["posted_date"] or "", source=r["portal"] or "")
            for r in con.execute(
                "SELECT p.*, c.name AS company FROM postings p JOIN companies c ON c.id = p.company_id "
                "WHERE p.verdict = 'unknown' AND p.url LIKE '%linkedin.com/%' AND c.hidden = 0 "
                "AND COALESCE(p.posted_date, p.first_seen) >= date('now', ?)", (f"-{RETRY_DAYS} day",))]


def _judge_job(con, j, run_id, gate, scorer, http):
    """Read (if needed), judge and store one posting. Returns (verdict, posting id)."""
    extra, desc_source = {}, "linkedin" if j.source == "linkedin" else (
        f"careers:{j.source}" if j.source in ("ashby", "greenhouse", "lever", "smartrecruiters") else j.source or "board")
    unread = False
    if not j.description and gate.title_ok(j.title):
        live = linkedin.detail(http, j.url) if linkedin.job_id(j.url) else None
        if live is None:
            unread = bool(linkedin.job_id(j.url))
        elif not live.is_same_job(j.title):
            extra = {"link_status": "MISMATCH"}
        else:
            j.description, j.applicants = live.description, live.applicants or j.applicants
            j.location, j.company_url = live.location or j.location, live.company_url or j.company_url
            j.industry = live.criteria.get("industries", "") or j.industry
            extra = {"link_status": "CLOSED" if live.closed else "OK",
                     "closed_at": db.today() if live.closed else None,
                     "employment_type": live.criteria.get("employment type")}
        extra["checked_at"] = db.now()
    text, _ = store.clean(j.description)
    pid, _ = store.upsert_posting(con, j, seen=db.today(), **extra)
    if pid is None:
        return "filtered", None
    if unread:
        store.save_decision(con, pid, {"verdict": "unknown"})
        store.observe(con, pid, run_id)
        return "unknown", pid
    d = gate.evaluate(Posting(j.url, j.title, j.company, j.location, text, j.industry, j.source))
    store.save_decision(con, pid, store.decision_fields(d, scorer, j.title, text, j.applicants))
    if d.verdict != "filtered":            # adverts of filtered postings aren't kept: the evidence line is
        store.store_description(con, pid, j.description, desc_source, gate.profile.skills)
    store.observe(con, pid, run_id, j.applicants, extra.get("link_status"))
    return d.verdict, pid


def link_status(http, url):
    code, _ = http.get(url, timeout=15, retries=1)
    return "OK" if 200 <= code < 400 else "CLOSED" if code in (404, 410) else "UNREACHABLE"


def _check_links(con, checks, run_id, http):
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for (pid, _), st in zip(checks, pool.map(lambda c: link_status(http, c[1]), checks)):
            record_link(con, pid, st)
            con.execute("UPDATE observations SET link_status = ? WHERE posting_id = ? AND run_id = ?", (st, pid, run_id))
    con.commit()


def record_link(con, pid, st):
    con.execute("UPDATE postings SET link_status = ?, checked_at = ?, closed_at = CASE WHEN ? = 'CLOSED' "
                "THEN COALESCE(closed_at, ?) ELSE closed_at END WHERE id = ?", (st, db.now(), st, db.today(), pid))
