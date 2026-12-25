"""Write path shared by runs, enrichment and imports. Safe to repeat.

  * a posting is identified by its verbatim URL;
  * known fields are never overwritten with blanks;
  * every description goes through vendor/posting_guard before it is stored, so hidden text and
    invisible-character payloads never reach the database, the dashboard or the AI judge.
"""
import re

from . import db, employer, workplace
from .lexicon import places, skills
from .text import company_key, detect_language, role_key
from .vendor import posting_guard

MIN_DESCRIPTION = 80


def same_company(a_key, b_key):
    """Exact, or containment when the SHORTER key is long enough to be unambiguous: board slugs
    carry extra words ("decathlontechnologyen"), but "ant" must not match "santander"."""
    if not a_key or not b_key:
        return False
    return a_key == b_key or (min(len(a_key), len(b_key)) >= 7 and (a_key in b_key or b_key in a_key))


def applicants_n(text):
    t = (text or "").replace(",", "")
    m = re.search(r"first (\d+)", t) or re.search(r"(\d+)", t)
    return int(m.group(1)) if m else None


def market_of(location):
    """Country code of a location, 'REMOTE' when it only says remote or a region, or ''."""
    return places.country_of(location) or (
        "REMOTE" if re.search(r"remote|anywhere|worldwide|emea|europe", location or "", re.I) else "")


# ---------------------------------------------------------------- companies
def upsert_company(con, name, seen=None, **fields):
    name = (name or "").strip() or "Unknown"
    key = company_key(name) or re.sub(r"\s+", " ", name.lower())
    seen = seen or db.today()
    row = con.execute("SELECT * FROM companies WHERE key = ?", (key,)).fetchone()
    if row is None:
        cid = con.execute("INSERT INTO companies(key, name, first_seen, last_seen) VALUES (?,?,?,?)",
                          (key, name, seen, seen)).lastrowid
        row = con.execute("SELECT * FROM companies WHERE id = ?", (cid,)).fetchone()
    sets = {}
    # A display name with capitals or spaces beats a board slug ("airapps" -> "Air Apps").
    if name != row["name"] and (row["name"].islower() or " " not in row["name"]) and \
            not name.islower() and len(name) >= len(row["name"]):
        sets["name"] = name
    for k, v in fields.items():
        if v not in (None, "") and not row[k]:
            sets[k] = v
    if seen > (row["last_seen"] or ""):
        sets["last_seen"] = seen
    if seen < (row["first_seen"] or "9999"):
        sets["first_seen"] = seen
    if sets:
        _update(con, "companies", row["id"], sets)
    return row["id"]


def _update(con, table, rid, sets):
    con.execute(f"UPDATE {table} SET {', '.join(f'{k} = ?' for k in sets)} WHERE id = ?", (*sets.values(), rid))


# ---------------------------------------------------------------- postings
def upsert_posting(con, job, origin="run", seen=None, **fields):
    """Insert or merge a posting from a sources.Job. Returns (posting_id, created)."""
    if not re.match(r"https?://", job.url or ""):
        return None, False
    seen = seen or db.today()
    cid = upsert_company(con, job.company, seen=job.date or seen, linkedin_url=job.company_url,
                         industry=job.industry)
    f = {"role_key": "|".join(role_key(job.company, job.title)), "location": job.location,
         "country": market_of(job.location), "posted_date": job.date, "portal": job.source,
         "applicants": job.applicants, "applicants_n": applicants_n(job.applicants), **fields}
    f = {k: v for k, v in f.items() if v not in (None, "")}
    row = con.execute("SELECT * FROM postings WHERE url = ?", (job.url,)).fetchone()
    if row is None:
        f = {"url": job.url, "title": job.title or "(untitled)", "company_id": cid, "origin": origin,
             "first_seen": seen, "last_seen": seen, "updated_at": db.now(), **f}
        cur = con.execute(f"INSERT INTO postings({', '.join(f)}) VALUES ({', '.join('?' * len(f))})", list(f.values()))
        return cur.lastrowid, True
    _update(con, "postings", row["id"], {**f, "last_seen": max(seen, row["last_seen"] or ""), "updated_at": db.now()})
    return row["id"], False


def decision_fields(d, scorer, title, desc, applicants=None):
    """A gates.Decision as posting columns. Blank means 'clear it' (see save_decision)."""
    drop = d.reason if d.verdict == "filtered" else None
    flag = d.hits[0] if d.verdict == "flagged" and d.hits else None
    why = drop or flag
    f, r = d.features, d.reading
    return {
        "verdict": d.verdict, "filter_bucket": drop.bucket if drop else None,
        "filter_reason": why.reason if why else None, "evidence": why.evidence[:600] if why else None,
        "flags": ",".join(d.flags) or None,
        "shape": f.get("shape"), "ai_tier": f.get("focus_tier"), "ai_density": f.get("focus_density"),
        "signal": f.get("signal"), "employer_type": f.get("employer"),
        "sponsorship": "OFFERED" if r.visa == "offered" else None,
        "work_mode": r.work_mode, "visa": r.visa,
        "remote_scope": (",".join(r.scope) or "unspecified") if r.remote else None,
        "access": workplace.access(r, scorer.profile), "access_note": r.note or None,
        "remote": int(r.remote),
        "score": scorer.score(title, desc, r, f, applicants_n(applicants)),
    }


def save_decision(con, pid, fields):
    _update(con, "postings", pid, {**fields, "updated_at": db.now()})


def clean(text):
    """Strip hidden and invisible content. Returns (clean_text, verdict_line)."""
    text = text or ""
    if not text.strip():
        return "", None
    mode = "html" if re.search(r"<(p|div|br|li|ul|span|h\d|strong)\b", text, re.I) else "text"
    out, findings = posting_guard.guard(text, mode)
    return re.sub(r"[ \t]+", " ", out).strip(), findings.get("verdict")


def store_description(con, pid, text, source, have, force=False):
    """Clean, store, extract skills, refresh the skill match. `have`: the profile's skill ids."""
    cleaned, verdict = clean(text)
    if len(cleaned) < MIN_DESCRIPTION:
        return False
    old = con.execute("SELECT length(text) AS n, source FROM descriptions WHERE posting_id = ?", (pid,)).fetchone()
    if old and not force:
        careers = source.startswith("careers")
        # The employer's own page is the source of truth; never replace it with a job-site copy.
        if (old["source"] or "").startswith("careers") and not careers:
            return False
        if old["n"] >= len(cleaned) and not careers:
            return False
    db.set_description(con, pid, cleaned, source, verdict)
    found = skills.extract(cleaned)
    con.execute("DELETE FROM posting_skills WHERE posting_id = ?", (pid,))
    con.executemany("INSERT INTO posting_skills(posting_id, skill, required) VALUES (?,?,?)",
                    [(pid, s, int(r)) for s, r in found.items()])
    lang = detect_language(cleaned)
    _update(con, "postings", pid, {"skill_match": skills.match_ratio(found, set(have)),
                                   "language": lang if lang != "?" else None})
    return True


def observe(con, pid, run_id, applicants=None, link_status=None):
    con.execute("INSERT OR REPLACE INTO observations(posting_id, run_id, seen_at, applicants_n, link_status) "
                "VALUES (?,?,?,?,?)", (pid, run_id, db.now(), applicants_n(applicants), link_status))


def label_companies(con):
    """A company is an intermediary if any of its matching ads says so: an agency's own ads rarely all do."""
    kinds = {}
    for cid, kind in con.execute("SELECT DISTINCT company_id, employer_type FROM postings "
                                 "WHERE verdict IN ('match', 'flagged') AND employer_type IS NOT NULL"):
        if employer.RANK.get(kind, 0) >= employer.RANK.get(kinds.get(cid, "unknown"), 0):
            kinds[cid] = kind
    con.executemany("UPDATE companies SET employer_type = ? WHERE id = ?", [(k, c) for c, k in kinds.items()])


# ---------------------------------------------------------------- profile changes
def apply_profile(con, profile):
    """What a saved profile changes at once: hidden employers and each posting's skill match.
    (Verdicts follow when `refilter` runs.)"""
    hide = {company_key(n) for n in profile.employers_to_hide}
    with db.tx(con):
        con.execute("UPDATE companies SET hidden = 0, note = NULL WHERE hidden = 1 AND note = 'hidden in your profile'")
        for cid, key in con.execute("SELECT id, key FROM companies WHERE hidden = 0").fetchall():
            if key in hide:
                con.execute("UPDATE companies SET hidden = 1, note = COALESCE(note, 'hidden in your profile') "
                            "WHERE id = ?", (cid,))
        have, req = set(profile.skills), {}
        for pid, skill, required in con.execute("SELECT posting_id, skill, required FROM posting_skills"):
            req.setdefault(pid, {})[skill] = bool(required)
        con.executemany("UPDATE postings SET skill_match = ? WHERE id = ?",
                        [(skills.match_ratio(found, have), pid) for pid, found in req.items()])
