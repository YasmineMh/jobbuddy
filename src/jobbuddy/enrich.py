"""Fill in what search results leave out, from the most authoritative source.

  adverts()   read stored LinkedIn matches that have no advert yet, and judge them on it
  careers()   find a company's own careers board and attach its copy of the posting (the source of
              truth). A board is accepted only when unambiguous: its name equals the company's,
              or it lists a role whose title matches one we saw
  recheck()   re-verify open matches and record closures
"""
import re

from . import db, settings, store
from .gates import Gatekeeper, Posting
from .http import Client
from .score import Scorer
from .sources import BOARDS, linkedin
from .text import company_key


def _read(con, row, http, gate, scorer):
    """Open one LinkedIn posting and bring its row up to date. Returns the link status."""
    live = linkedin.detail(http, row["url"])
    if live is None:
        con.execute("UPDATE postings SET checked_at = ? WHERE id = ?", (db.now(), row["id"]))
        return "UNREACHABLE"               # nearly always rate limiting: not evidence that it closed
    status = "MISMATCH" if not live.is_same_job(row["title"]) else "CLOSED" if live.closed else "OK"
    f = {"link_status": status, "checked_at": db.now()}
    if status == "CLOSED":
        f["closed_at"] = row["closed_at"] or db.today()
    if status != "MISMATCH":
        if live.applicants:
            f.update(applicants=live.applicants, applicants_n=store.applicants_n(live.applicants))
        if live.location:
            f.update(location=live.location, country=store.market_of(live.location) or row["country"])
        if live.criteria.get("employment type"):
            f["employment_type"] = live.criteria["employment type"]
        store.upsert_company(con, row["company"], linkedin_url=live.company_url, industry=live.criteria.get("industries"))
        if live.description and store.store_description(con, row["id"], live.description, "linkedin", gate.profile.skills):
            text = con.execute("SELECT text FROM descriptions WHERE posting_id = ?", (row["id"],)).fetchone()[0]
            post = Posting(row["url"], row["title"], row["company"], live.location or row["location"] or "", text,
                           live.criteria.get("industries", ""), "linkedin")
            f.update(store.decision_fields(gate.evaluate(post), scorer, post.title, text, live.applicants))
    store.save_decision(con, row["id"], f)
    return status


def _tools(con):
    profile = settings.profile(con)
    return Gatekeeper(profile), Scorer(profile)


def adverts(con, limit, http, log=print):
    gate, scorer = _tools(con)
    rows = con.execute(
        "SELECT p.*, c.name AS company FROM postings p JOIN companies c ON c.id = p.company_id "
        "LEFT JOIN descriptions d ON d.posting_id = p.id WHERE p.verdict IN ('match', 'unknown') AND d.posting_id IS NULL "
        "AND p.url LIKE '%linkedin.com/%' AND c.hidden = 0 AND COALESCE(p.link_status, '') NOT IN ('CLOSED', 'MISMATCH') "
        "AND p.first_seen >= date('now', '-60 day') ORDER BY p.first_seen DESC, p.score DESC LIMIT ?", (limit,)).fetchall()
    tally = {}
    for r in rows:
        st = _read(con, r, http, gate, scorer)
        tally[st] = tally.get(st, 0) + 1
        con.commit()
    log(f"adverts: {len(rows)} read -> {tally}")


# ---------------------------------------------------------------- careers boards
def slugs(name):
    """Board names a company might use, most likely first."""
    base = re.sub(r"\(.*?\)|\|.*$", "", name or "").strip().lower()
    base = re.sub(r"\b(sas|sa|gmbh|ag|ltd|limited|bv|inc|llc|srl|plc|group|technologies|technology|labs?|ai|io|hq)\b\.?$",
                  "", base).strip()
    words = re.findall(r"[a-z0-9]+", base)
    if not words:
        return []
    cands = ["".join(words), "-".join(words), words[0], "".join(words) + "ai", "-".join(words) + "-ai", ".".join(words)]
    return [c for c in dict.fromkeys(cands) if len(c) >= 3][:5]


def title_similarity(a, b):
    def words(t):
        t = re.sub(r"\(.*?\)|\b(f|m|h|w|d|x)\b|[/|,–\-]", " ", (t or "").lower())
        return {w for w in re.findall(r"[^\W_]+[+#]*", t) if len(w) > 1}
    x, y = words(a), words(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def find_board(http, name, titles):
    """(board id, slug, jobs) or None."""
    key = company_key(name)
    for slug in slugs(name):
        for bid, board in BOARDS.items():
            jobs = board.jobs(http, slug)
            if not jobs:
                continue
            exact = company_key(slug) == key and len(key) >= 6
            if exact or any(title_similarity(t, j.title) >= 0.6 for t in titles for j in jobs):
                return bid, slug, jobs
    return None


def careers(con, limit, http, profile, log=print):
    comps = con.execute(
        "SELECT c.id, c.name, c.ats, c.ats_slug FROM companies c JOIN postings p ON p.company_id = c.id "
        "WHERE p.verdict = 'match' AND c.hidden = 0 AND COALESCE(p.employer_type, 'direct') != 'recruiter' "
        "AND p.careers_url IS NULL AND p.first_seen >= COALESCE(c.ats_checked_at, '0') "
        "AND NOT (COALESCE(c.ats, '') = 'none' AND c.ats_checked_at >= date('now', '-60 day')) "
        "GROUP BY c.id ORDER BY MAX(p.first_seen) DESC, COUNT(*) DESC LIMIT ?", (limit,)).fetchall()
    found = attached = 0
    for c in comps:
        posts = con.execute("SELECT id, title, url FROM postings WHERE company_id = ? AND verdict = 'match'",
                            (c["id"],)).fetchall()
        jobs, board = None, BOARDS.get(c["ats"])
        if board and c["ats_slug"]:
            jobs = board.jobs(http, c["ats_slug"])
        else:
            hit = find_board(http, c["name"], [p["title"] for p in posts])
            if hit:
                bid, slug, jobs = hit
                board, found = BOARDS[bid], found + 1
                root = next((m.group(1) for m in (board.root.match(j.url) for j in jobs) if m), None)
                con.execute("UPDATE companies SET ats = ?, ats_slug = ?, careers_url = COALESCE(careers_url, ?) WHERE id = ?",
                            (bid, slug, root, c["id"]))
            else:
                con.execute("UPDATE companies SET ats = 'none' WHERE id = ?", (c["id"],))
        con.execute("UPDATE companies SET ats_checked_at = ? WHERE id = ?", (db.today(), c["id"]))
        for p in posts if jobs else []:
            best = max(jobs, key=lambda j: title_similarity(p["title"], j.title))
            if title_similarity(p["title"], best.title) >= 0.6 and best.url.startswith("https://"):
                con.execute("UPDATE postings SET careers_url = ? WHERE id = ?", (best.url, p["id"]))
                attached += 1
                store.store_description(con, p["id"], best.description, f"careers:{board.id}", profile.skills)
        con.commit()
    log(f"careers pages: {len(comps)} companies looked up, {found} boards found, {attached} postings linked")


# ---------------------------------------------------------------- recheck
def recheck(con, limit, http=None, log=print):
    from .run import link_status, record_link
    http = http or Client()
    gate, scorer = _tools(con)
    rows = con.execute(
        "SELECT p.*, c.name AS company FROM postings p JOIN companies c ON c.id = p.company_id "
        "WHERE p.verdict = 'match' AND p.closed_at IS NULL AND p.user_state != 'dismissed' AND c.hidden = 0 "
        "AND p.first_seen >= date('now', '-75 day') AND (p.checked_at IS NULL OR p.checked_at < datetime('now', '-3 day')) "
        "ORDER BY (p.checked_at IS NOT NULL), COALESCE(p.posted_date, p.first_seen) DESC, p.score DESC LIMIT ?",
        (limit,)).fetchall()
    tally = {}
    for r in rows:
        if linkedin.job_id(r["url"]):
            st = _read(con, r, http, gate, scorer)
        else:
            st = link_status(http, r["url"])
            record_link(con, r["id"], st)
        tally[st] = tally.get(st, 0) + 1
        con.commit()
    log(f"recheck: {len(rows)} open matches -> {tally}")


def run(con, limit=60, http=None, log=print):
    http = http or Client()
    adverts(con, limit, http, log)
    careers(con, limit, http, settings.profile(con), log)
