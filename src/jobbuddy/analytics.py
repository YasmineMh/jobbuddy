"""Read-side queries used by the dashboard, the digest and `jobbuddy stats`.

Plain functions of the database (and, where taste matters, the profile), so every view shows the
same numbers.
"""
import collections
import datetime

from . import dedupe, history as hist, workplace
from .gates import BUCKET_LABEL
from .lexicon import places, skills, values
from .store import same_company

OPEN = "p.closed_at IS NULL AND COALESCE(p.link_status, '') NOT IN ('CLOSED', 'MISMATCH')"


def _rows(con, sql, args=()):
    return [dict(r) for r in con.execute(sql, args).fetchall()]


def since(days):
    return (datetime.date.today() - datetime.timedelta(days=days)).isoformat()


def month_start():
    return datetime.date.today().replace(day=1).isoformat()


def market_bonus(profile, codes):
    """Up to 10 points for a company hiring in a country the profile weighs highly."""
    w = {**profile.markets.weights, "REMOTE": profile.markets.remote}
    return max([w.get(c, 0) / 5 for c in codes] or [0])


def country_name(code):
    return "Remote" if code == "REMOTE" else places.name_of(code) if code else "Unknown"


# ---------------------------------------------------------------- overview
def overview(con, profile):
    one = lambda sql, a=(): con.execute(sql, a).fetchone()[0]  # noqa: E731
    last_run = con.execute("SELECT * FROM runs WHERE kind = 'run' ORDER BY id DESC LIMIT 1").fetchone()
    matches = one("SELECT COUNT(*) FROM postings WHERE verdict = 'match'")
    with_desc = one("SELECT COUNT(*) FROM postings p JOIN descriptions d ON d.posting_id = p.id WHERE p.verdict = 'match'")
    return {
        "postings": one("SELECT COUNT(*) FROM postings"),
        "matches": matches,
        "matches_7d": one("SELECT COUNT(*) FROM postings WHERE verdict = 'match' AND first_seen >= ?", (since(7),)),
        "matches_month": one("SELECT COUNT(*) FROM postings WHERE verdict = 'match' AND "
                             "COALESCE(posted_date, first_seen) >= ?", (month_start(),)),
        "open_matches": one(f"SELECT COUNT(*) FROM postings p WHERE p.verdict = 'match' AND {OPEN} "
                            "AND p.first_seen >= ?", (since(45),)),
        "companies": one("SELECT COUNT(*) FROM companies"),
        "hiring_companies": one("SELECT COUNT(DISTINCT company_id) FROM postings WHERE verdict = 'match' "
                                "AND first_seen >= ?", (since(90),)),
        "followed": one("SELECT COUNT(*) FROM companies WHERE followed = 1"),
        "saved": one("SELECT COUNT(*) FROM postings WHERE user_state = 'saved'"),
        "description_coverage": round(with_desc / matches, 3) if matches else 0,
        "applications": one("SELECT COUNT(*) FROM applications"),
        "flagged_open": one(f"SELECT COUNT(*) FROM postings p WHERE p.verdict = 'flagged' AND {OPEN} "
                            "AND p.first_seen >= ?", (since(45),)),
        "rejected_companies": one("SELECT COUNT(*) FROM companies WHERE history = 'rejected'"),
        "last_run": dict(last_run) if last_run else None,
        "first_data": one("SELECT MIN(first_seen) FROM postings"),
        "current_employer": profile.current_employer,
    }


def weekly(con, weeks=26):
    rows = _rows(con, "SELECT first_seen, verdict FROM postings WHERE first_seen >= ?", (since(weeks * 7),))
    agg = collections.OrderedDict()
    start = datetime.date.today() - datetime.timedelta(days=weeks * 7)
    start -= datetime.timedelta(days=start.weekday())
    d = start
    while d <= datetime.date.today():
        agg[d.isoformat()] = {"week": d.isoformat(), "triaged": 0, "matches": 0}
        d += datetime.timedelta(days=7)
    for r in rows:
        day = datetime.date.fromisoformat(r["first_seen"][:10])
        wk = (day - datetime.timedelta(days=day.weekday())).isoformat()
        if wk in agg:
            agg[wk]["triaged"] += 1
            agg[wk]["matches"] += r["verdict"] == "match"
    return list(agg.values())


def countries(con, days=90):
    rows = _rows(con, "SELECT COALESCE(NULLIF(country, ''), '') AS code, COUNT(*) AS n FROM postings "
                      "WHERE verdict = 'match' AND first_seen >= ? GROUP BY 1 ORDER BY n DESC", (since(days),))
    for r in rows:
        r["name"] = country_name(r["code"])
    return rows


def funnel(con, days=90):
    total = con.execute("SELECT COUNT(*) FROM postings WHERE first_seen >= ?", (since(days),)).fetchone()[0]
    rows = _rows(con, "SELECT COALESCE(filter_bucket, 'unspecified') AS bucket, COUNT(*) AS n FROM postings "
                      "WHERE verdict = 'filtered' AND first_seen >= ? GROUP BY 1 ORDER BY n DESC", (since(days),))
    for r in rows:
        r["label"] = BUCKET_LABEL.get(r["bucket"], r["bucket"].replace("_", " ").capitalize())
    matches = con.execute("SELECT COUNT(*) FROM postings WHERE verdict = 'match' AND first_seen >= ?",
                          (since(days),)).fetchone()[0]
    return {"total": total, "matches": matches, "reasons": rows}


# ---------------------------------------------------------------- skills
def skill_stats(con, profile, days=180, recent_days=60):
    """Demand for each skill among matching postings that have a description."""
    rows = _rows(con, "SELECT ps.skill, ps.required, p.first_seen, p.id FROM posting_skills ps "
                      "JOIN postings p ON p.id = ps.posting_id WHERE p.verdict = 'match' AND p.first_seen >= ?",
                 (since(days),))
    base = _rows(con, "SELECT p.first_seen FROM postings p JOIN descriptions d ON d.posting_id = p.id "
                      "WHERE p.verdict = 'match' AND p.first_seen >= ?", (since(days),))
    cut = since(recent_days)
    n_all = len(base)
    n_recent = sum(1 for b in base if b["first_seen"] >= cut)
    n_prior = n_all - n_recent
    agg = {}
    for r in rows:
        a = agg.setdefault(r["skill"], {"n": 0, "required": 0, "recent": 0, "prior": 0})
        a["n"] += 1
        a["required"] += r["required"]
        if r["first_seen"] >= cut:
            a["recent"] += 1
        else:
            a["prior"] += 1
    out = []
    for sid, a in agg.items():
        share = a["n"] / n_all if n_all else 0
        rs = a["recent"] / n_recent if n_recent else None
        ps = a["prior"] / n_prior if n_prior else None
        out.append({
            "skill": sid, "label": skills.LABEL.get(sid, sid), "category": skills.CATEGORY.get(sid, ""),
            "have": sid in profile.skills, "postings": a["n"], "share": round(share, 3),
            "required_share": round(a["required"] / a["n"], 3) if a["n"] else 0,
            "recent_share": round(rs, 3) if rs is not None else None,
            "prior_share": round(ps, 3) if ps is not None else None,
            "trend": round(rs - ps, 3) if rs is not None and ps is not None else None,
        })
    out.sort(key=lambda x: -x["postings"])
    return {"sample": n_all, "recent_sample": n_recent, "prior_sample": n_prior, "skills": out}


def learning_priorities(con, profile, top=12):
    """Gaps ranked by how often matching roles REQUIRE them, nudged by momentum."""
    st = skill_stats(con, profile)
    gaps = [s for s in st["skills"] if not s["have"] and s["category"] not in skills.SOFT_CATEGORIES
            and s["postings"] >= 3]
    for g in gaps:
        g["priority"] = round(g["share"] * (0.5 + g["required_share"]) * 100 + max(g["trend"] or 0, 0) * 50, 1)
    gaps.sort(key=lambda g: -g["priority"])
    return gaps[:top]


def skill_months(con, skill_ids):
    """Monthly share of matching postings (with descriptions) that mention each skill."""
    base = _rows(con, "SELECT substr(p.first_seen, 1, 7) AS m, COUNT(*) AS n FROM postings p JOIN descriptions d "
                      "ON d.posting_id = p.id WHERE p.verdict = 'match' GROUP BY 1 ORDER BY 1")
    out = {"months": [b["m"] for b in base], "base": [b["n"] for b in base], "series": {}}
    for sid in skill_ids:
        counts = dict(con.execute("SELECT substr(p.first_seen, 1, 7), COUNT(*) FROM posting_skills ps JOIN postings p "
                                  "ON p.id = ps.posting_id WHERE p.verdict = 'match' AND ps.skill = ? GROUP BY 1",
                                  (sid,)).fetchall())
        out["series"][sid] = [round(counts.get(b["m"], 0) / b["n"], 3) if b["n"] else 0 for b in base]
    return out


# ---------------------------------------------------------------- companies
def companies(con, profile, days=180, q="", only_followed=False, include_applied=True, limit=300, history=""):
    """history: '' all, 'never' never applied, or one outcome (offer/interviewed/rejected/applied)."""
    sql = (
        "SELECT c.*, COUNT(p.id) AS n, "
        "SUM(p.first_seen >= ?) AS recent, "
        "COUNT(DISTINCT substr(p.first_seen, 1, 7)) AS months, "
        "MAX(p.score) AS best, AVG(p.skill_match) AS skill_fit, "
        "MAX(CASE WHEN upper(p.sponsorship) = 'OFFERED' THEN 1 ELSE 0 END) AS sponsor, "
        "MAX(COALESCE(p.posted_date, p.first_seen)) AS last_posted, "
        "GROUP_CONCAT(DISTINCT p.country) AS countries, "
        "SUM(CASE WHEN p.closed_at IS NULL AND COALESCE(p.link_status,'') NOT IN ('CLOSED','MISMATCH') "
        "    AND p.first_seen >= ? THEN 1 ELSE 0 END) AS open_now "
        "FROM companies c JOIN postings p ON p.company_id = c.id AND p.verdict = 'match' AND p.first_seen >= ? "
        "WHERE c.hidden = 0 "
    )
    args = [since(45), since(45), since(days)]
    if q:
        sql += "AND c.name LIKE ? "
        args.append(f"%{q}%")
    if only_followed:
        sql += "AND c.followed = 1 "
    if not include_applied or history == "never":
        sql += "AND c.applied_before = 0 "
    elif history in HISTORY_TAGS:
        sql += "AND c.history = ? "
        args.append(history)
    sql += "GROUP BY c.id"
    rows = _rows(con, sql, args)
    for r in rows:
        r["follow_score"], r["why"] = follow_score(r, profile)
    rows.sort(key=lambda r: (-r["followed"], -r["follow_score"]))
    return rows[:limit]


def follow_score(r, profile):
    why = []
    s = min(r["n"], 8) * 6
    why.append(f"{r['n']} matching role{'s' if r['n'] != 1 else ''}")
    if r["recent"]:
        s += min(r["recent"], 4) * 5
        why.append(f"{r['recent']} in the last 45 days")
    if r["months"] > 1:
        s += (r["months"] - 1) * 6
        why.append(f"hiring across {r['months']} months")
    s += (r["best"] or 0) * 0.2
    if r["sponsor"]:
        s += 12
        why.append("mentions visa sponsorship")
    if r["skill_fit"] is not None:
        s += r["skill_fit"] * 20
        why.append(f"{round(r['skill_fit'] * 100)}% skill overlap")
    codes = [c for c in (r.get("countries") or "").split(",") if c]
    s += market_bonus(profile, codes)
    et = r.get("employer_type") or "direct"
    if et == "recruiter":
        s -= 40
        why.append("recruiter")
    elif et == "consultancy":
        s -= 15
        why.append("consultancy")
    return round(s, 1), why


def targets(con, profile, days=365, limit=60):
    """Companies worth applying to over the coming months, best first.

    Different from the follow score: this answers "where should I aim", so intermediaries are left
    out (an IT-services firm or recruiter is a channel, not a destination), values-tagged employers
    are left out, and your own history matters: an interview there is a good sign, a recent
    rejection means wait (profile.reapply_after_days from the decision) before trying again."""
    home = places.name_of(profile.home_country) if profile.home_country else "home"
    rows = _rows(con, (
        "SELECT c.id, c.name, c.industry, c.linkedin_url, c.careers_url, c.ats, c.followed, c.history, c.history_on, "
        "c.employer_type AS company_type, COUNT(DISTINCT COALESCE(p.role_key, p.id)) AS roles, "
        "COUNT(DISTINCT substr(COALESCE(p.posted_date, p.first_seen), 1, 7)) AS months, "
        "MAX(p.score) AS best, AVG(p.skill_match) AS skill_fit, MIN(p.applicants_n) AS fewest, "
        "SUM(p.access IN ('home', 'remote_ok')) AS from_home, SUM(p.access = 'relocate_sponsor') AS sponsored, "
        "SUM(p.access = 'blocked') AS blocked, SUM(p.employer_type IN ('consultancy', 'recruiter')) AS via_agency, "
        "SUM(p.work_mode = 'remote') AS remote, "
        "MAX(COALESCE(p.posted_date, p.first_seen)) AS last_posted, GROUP_CONCAT(DISTINCT p.country) AS countries, "
        f"SUM(CASE WHEN {OPEN} AND p.first_seen >= ? THEN 1 ELSE 0 END) AS open_now "
        "FROM companies c JOIN postings p ON p.company_id = c.id AND p.verdict = 'match' "
        "AND COALESCE(p.dup_primary, 1) = 1 AND p.first_seen >= ? "
        "WHERE c.hidden = 0 "
        "AND NOT EXISTS (SELECT 1 FROM postings f WHERE f.company_id = c.id AND f.flags IS NOT NULL) "
        "GROUP BY c.id"), (since(45), since(days)))
    today = datetime.date.today()
    out = []
    for r in rows:
        kind = r["company_type"] or "unknown"
        if kind in ("consultancy", "recruiter") or (r["via_agency"] or 0) >= r["roles"]:
            continue
        why, s = [], 0.0
        s += min(r["roles"], 6) * 7
        why.append(f"{r['roles']} matching role{'s' if r['roles'] != 1 else ''} in {days // 30} months")
        if r["months"] > 1:
            s += min(r["months"] - 1, 6) * 6
            why.append(f"hires for your profile in {r['months']} different months")
        s += (r["best"] or 0) * 0.25
        if r["skill_fit"] is not None:
            s += r["skill_fit"] * 25
            why.append(f"{round(r['skill_fit'] * 100)}% skill overlap")
        if r["from_home"]:
            s += 14
            why.append(f"workable from {home}" + (" (remote)" if r["remote"] else ""))
        if r["sponsored"]:
            s += 10
            why.append("offers sponsorship / relocation")
        if r["blocked"] and not (r["from_home"] or r["sponsored"]):
            s -= 25
            why.append("its ads say no sponsorship")
        codes = [c for c in (r["countries"] or "").split(",") if c]
        s += market_bonus(profile, codes)
        if r["fewest"] is not None and r["fewest"] <= 25:
            s += 6
            why.append("low competition on at least one ad")
        if r["followed"]:
            s += 5
        cooldown = None
        if r["history"] == "interviewed":
            s += 12
            why.append("you reached interviews here before")
        elif r["history"] == "offer":
            s += 8
            why.append("they made you an offer before")
        elif r["history"] == "rejected" and r["history_on"]:
            try:
                until = datetime.date.fromisoformat(r["history_on"][:10]) + datetime.timedelta(days=profile.reapply_after_days)
            except ValueError:
                until = None
            if until and until > today:
                cooldown = until.isoformat()
                s -= 15
                why.append(f"rejected you {r['history_on'][:10]}: wait until {cooldown}")
            else:
                why.append(f"rejected you {r['history_on'][:7]}, long enough ago to try again")
        elif r["history"] == "applied":
            why.append("you applied before without an answer")
        r.update(score=round(s, 1), why=why, cooldown=cooldown,
                 action=("wait" if cooldown else "apply now" if r["open_now"] else "watch"))
        out.append(r)
    out.sort(key=lambda r: -r["score"])
    return out[:limit]


def company_detail(con, profile, cid):
    c = con.execute("SELECT * FROM companies WHERE id = ?", (cid,)).fetchone()
    if not c:
        return None
    out = dict(c)
    out["postings"] = _rows(con, "SELECT id, title, location, country, posted_date, first_seen, verdict, score, "
                                 "url, careers_url, link_status, closed_at, filter_bucket, user_state FROM postings "
                                 "WHERE company_id = ? ORDER BY first_seen DESC LIMIT 200", (cid,))
    out["skills"] = _rows(con, "SELECT ps.skill, COUNT(*) AS n FROM posting_skills ps JOIN postings p ON "
                               "p.id = ps.posting_id WHERE p.company_id = ? AND p.verdict = 'match' "
                               "GROUP BY 1 ORDER BY n DESC LIMIT 15", (cid,))
    for s in out["skills"]:
        s["label"], s["have"] = skills.LABEL.get(s["skill"], s["skill"]), s["skill"] in profile.skills
    out["applications"] = _rows(con, "SELECT company, role, url, applied_on, outcome, decided_on, decision, notes "
                                     "FROM applications WHERE company_key = ? ORDER BY applied_on DESC", (c["key"],))
    if not out["applications"] and c["applied_before"]:   # matched by containment, not exact key
        keys = [k for (k,) in con.execute("SELECT DISTINCT company_key FROM applications")
                if k and same_company(k, c["key"])]
        if keys:
            out["applications"] = _rows(con, "SELECT company, role, url, applied_on, outcome, decided_on, decision, "
                                             f"notes FROM applications WHERE company_key IN ({','.join('?' * len(keys))}) "
                                             "ORDER BY applied_on DESC", keys)
    return out


# ---------------------------------------------------------------- jobs
# Sortable columns: "posted:desc", "company:asc", ... Empty values always sort last.
SORT_COLUMNS = {
    "score": "p.score", "posted": "COALESCE(p.posted_date, p.first_seen)", "title": "p.title COLLATE NOCASE",
    "company": "c.name COLLATE NOCASE", "location": "COALESCE(p.location, p.country) COLLATE NOCASE",
    "applicants": "p.applicants_n", "skill": "p.skill_match", "employer": "p.employer_type",
    "ai": "p.ai_score",
    "access": "CASE p.access WHEN 'home' THEN 0 WHEN 'remote_ok' THEN 1 WHEN 'remote_check' THEN 2 "
              "WHEN 'relocate_sponsor' THEN 3 WHEN 'relocate_unclear' THEN 4 WHEN 'blocked' THEN 5 END",
}
DEFAULT_DIR = {"score": "desc", "posted": "desc", "skill": "desc", "applicants": "asc", "title": "asc",
               "company": "asc", "location": "asc", "employer": "asc", "access": "asc", "ai": "desc"}


def order_by(sort):
    col, _, d = (sort or "score:desc").partition(":")
    col = col if col in SORT_COLUMNS else "score"
    d = d if d in ("asc", "desc") else DEFAULT_DIR[col]
    expr = SORT_COLUMNS[col]
    return f"{expr} IS NULL, {expr} {d.upper()}", f"{col}:{d}"


HISTORY_TAGS = ("offer", "interviewed", "rejected", "applied")
ACCESS_TAGS = workplace.ACCESS[:-1]      # "elsewhere" is always filtered out
OTHER_TAGS = ("reposts",)          # a vacancy re-posted by another firm (dedupe.py)
DEFAULT_HIDE = (*values.CATEGORIES, "blocked", "reposts")


def parse_hide(raw):
    """'defence,rejected' -> {'defence', 'rejected'}; unknown words are ignored. None = defaults."""
    if raw is None:
        return set(DEFAULT_HIDE)
    known = set(values.CATEGORIES) | set(HISTORY_TAGS) | set(ACCESS_TAGS) | set(OTHER_TAGS)
    return {t for t in raw.split(",") if t in known}


def jobs(con, q="", verdict="match", country="", state="", since_days=None, hide=None,
         open_only=True, shape="", sort="score", page=1, per_page=50, applied=None,
         employer="", mode="", ai=""):
    """verdict 'match' also returns flagged postings whose tags are all un-hidden.
    `hide` holds values tags (defence, gambling, alcohol_tobacco, middle_east) and history
    outcomes (offer, interviewed, rejected, applied); a posting is hidden if ANY applies."""
    hide = parse_hide(hide) if not isinstance(hide, set) else hide
    where, args = ["c.hidden = 0"], []
    if verdict == "match":
        where.append("p.verdict IN ('match', 'flagged')")
    elif verdict:
        where.append("p.verdict = ?"); args.append(verdict)
    for t in sorted(hide & set(values.CATEGORIES)):
        where.append("instr(',' || COALESCE(p.flags, '') || ',', ?) = 0"); args.append(f",{t},")
    hist = sorted(hide & set(HISTORY_TAGS))
    if hist:
        where.append(f"COALESCE(c.history, '') NOT IN ({','.join('?' * len(hist))})"); args += hist
    acc = sorted(hide & set(ACCESS_TAGS))
    if acc:
        where.append(f"COALESCE(p.access, '') NOT IN ({','.join('?' * len(acc))})"); args += acc
    if "reposts" in hide:
        where.append("COALESCE(p.dup_primary, 1) = 1")
    if employer:
        where.append("COALESCE(p.employer_type, 'unknown') = ?"); args.append(employer)
    if mode:
        where.append("p.work_mode = ?"); args.append(mode)
    if ai == "unjudged":
        where.append("p.ai_verdict IS NULL")
    elif ai in ("apply", "maybe", "skip"):
        where.append("p.ai_verdict = ?"); args.append(ai)
    elif ai == "worth":
        where.append("p.ai_verdict IN ('apply', 'maybe')")
    if applied == "only":
        where.append("c.applied_before = 1")
    if country:
        where.append("p.country = ?"); args.append(country)
    if state == "inbox":
        where.append("p.user_state = ''")
    elif state:
        where.append("p.user_state = ?"); args.append(state)
    if since_days not in (None, ""):
        where.append("COALESCE(p.posted_date, p.first_seen) >= ?"); args.append(since(int(since_days)))
    if open_only:
        where.append(OPEN)
    if shape:
        where.append("COALESCE(p.shape, 'application') = ?"); args.append(shape)
    if q:
        ids = fts_ids(con, q)
        where.append(f"(p.title LIKE ? OR c.name LIKE ? OR p.id IN ({','.join('?' * len(ids)) or 'NULL'}))")
        args += [f"%{q}%", f"%{q}%", *ids]
    w = " AND ".join(where)
    order, sort_used = order_by(sort)
    total = con.execute(f"SELECT COUNT(*) FROM postings p JOIN companies c ON c.id = p.company_id WHERE {w}",
                        args).fetchone()[0]
    rows = _rows(con, f"SELECT p.id, p.title, p.url, p.careers_url, p.location, p.country, p.remote, p.posted_date, "
                      f"p.first_seen, p.verdict, p.filter_bucket, p.flags, p.score, p.skill_match, p.applicants, "
                      f"p.applicants_n, p.sponsorship, p.employer_type, p.shape, p.link_status, p.user_state, "
                      f"p.judgement_tier, p.ai_verdict, p.ai_score, p.ai_summary, p.work_mode, p.remote_scope, p.visa, p.access, p.dup_group, p.dup_primary, "
                      f"(SELECT COUNT(*) - 1 FROM postings x WHERE x.dup_group = p.dup_group) AS dup_count, "
                      f"c.id AS company_id, c.name AS company, c.industry, c.applied_before, c.history, "
                      f"c.history_on, c.followed, c.linkedin_url "
                      f"FROM postings p JOIN companies c ON c.id = p.company_id WHERE {w} "
                      f"ORDER BY {order}, p.id DESC LIMIT ? OFFSET ?",
                 (*args, per_page, (max(1, int(page)) - 1) * per_page))
    return {"total": total, "rows": rows, "hide": sorted(hide), "sort": sort_used}


def tag_counts(con, since_days=None):
    """How many matching postings each hide-able tag would remove (for the filter chips)."""
    w, a = f"c.hidden = 0 AND p.verdict IN ('match', 'flagged') AND {OPEN}", []
    if since_days not in (None, ""):
        w += " AND COALESCE(p.posted_date, p.first_seen) >= ?"; a.append(since(int(since_days)))
    out = {}
    for t in values.CATEGORIES:
        out[t] = con.execute(f"SELECT COUNT(*) FROM postings p JOIN companies c ON c.id = p.company_id WHERE {w} "
                             "AND instr(',' || COALESCE(p.flags, '') || ',', ?) > 0", (*a, f",{t},")).fetchone()[0]
    for t in HISTORY_TAGS:
        out[t] = con.execute(f"SELECT COUNT(*) FROM postings p JOIN companies c ON c.id = p.company_id WHERE {w} "
                             "AND c.history = ?", (*a, t)).fetchone()[0]
    for t, n in con.execute(f"SELECT p.access, COUNT(*) FROM postings p JOIN companies c ON c.id = p.company_id "
                            f"WHERE {w} AND p.access IS NOT NULL GROUP BY 1", a):
        out[t] = n
    out["reposts"] = con.execute(f"SELECT COUNT(*) FROM postings p JOIN companies c ON c.id = p.company_id WHERE {w} "
                                 "AND p.dup_primary = 0", a).fetchone()[0]
    return out


def fts_ids(con, q, limit=2000):
    terms = [t for t in q.replace('"', " ").split() if t]
    if not terms:
        return []
    expr = " ".join(f'"{t}"' for t in terms)
    try:
        return [r[0] for r in con.execute("SELECT rowid FROM posting_fts WHERE posting_fts MATCH ? LIMIT ?",
                                          (expr, limit))]
    except Exception:
        return []


def job_detail(con, profile, pid):
    r = con.execute("SELECT p.*, c.name AS company, c.linkedin_url, c.careers_url AS company_careers, "
                    "c.applied_before, c.history, c.history_on, c.followed, c.industry, c.ats FROM postings p JOIN companies c "
                    "ON c.id = p.company_id WHERE p.id = ?", (pid,)).fetchone()
    if not r:
        return None
    out = dict(r)
    d = con.execute("SELECT text, source, guard, fetched_at FROM descriptions WHERE posting_id = ?", (pid,)).fetchone()
    out["description"] = dict(d) if d else None
    out["skills"] = [{"skill": s, "label": skills.LABEL.get(s, s), "category": skills.CATEGORY.get(s, ""),
                      "required": bool(req), "have": s in profile.skills}
                     for s, req in con.execute("SELECT skill, required FROM posting_skills WHERE posting_id = ?",
                                               (pid,))]
    out["observations"] = _rows(con, "SELECT seen_at, applicants_n, link_status FROM observations WHERE posting_id = ? "
                                     "ORDER BY seen_at", (pid,))
    out["same_job"] = [m for m in dedupe.group(con, out.get("dup_group")) if m["id"] != pid]
    return out


def history(con):
    """Your application history with outcomes, plus the companies worth another look."""
    apps = _rows(con, "SELECT a.id, a.company, a.company_key, a.role, a.url, a.applied_on, a.outcome, a.decided_on, "
                      "a.decision FROM applications a ORDER BY COALESCE(a.applied_on, a.decided_on) DESC")
    by_key = {}
    for c in con.execute("SELECT id, key, name, hidden FROM companies WHERE applied_before = 1"):
        by_key.setdefault(c["key"], dict(c))
    open_now = {r[0]: r[1] for r in con.execute(
        f"SELECT p.company_id, COUNT(*) FROM postings p WHERE p.verdict = 'match' AND {OPEN} "
        "AND p.first_seen >= ? GROUP BY 1", (since(45),))}
    for a in apps:
        c = by_key.get(a["company_key"])
        a["company_id"] = c["id"] if c and not c["hidden"] else None
        a["open_now"] = open_now.get(a["company_id"], 0) if a["company_id"] else 0
        a["days_to_decision"] = None
        if a["applied_on"] and a["decided_on"]:
            d = (datetime.date.fromisoformat(a["decided_on"]) - datetime.date.fromisoformat(a["applied_on"])).days
            a["days_to_decision"] = d if 0 <= d <= 365 else None
    n = len(apps)
    counts = collections.Counter(a["outcome"] or "applied" for a in apps)
    waits = sorted(a["days_to_decision"] for a in apps if a["days_to_decision"] is not None)
    rej_waits = sorted(a["days_to_decision"] for a in apps
                       if a["days_to_decision"] is not None and a["outcome"] == "rejected")
    med = lambda xs: xs[len(xs) // 2] if xs else None  # noqa: E731
    months = collections.OrderedDict()
    for a in sorted(apps, key=lambda a: a["applied_on"] or ""):
        if not a["applied_on"]:
            continue
        m = months.setdefault(a["applied_on"][:7], {"month": a["applied_on"][:7], "n": 0,
                                                     **{o: 0 for o in hist.OUTCOMES}})
        m["n"] += 1
        m[a["outcome"] or "applied"] += 1
    # Re-apply candidates: a company that turned you down a while ago and has a match again.
    cutoff = since(180)
    seen, again = set(), []
    for a in apps:
        if a["company_id"] and a["open_now"] and a["company_id"] not in seen:
            seen.add(a["company_id"])
            last = a["decided_on"] or a["applied_on"] or ""
            again.append({"company_id": a["company_id"], "company": a["company"], "outcome": a["outcome"],
                          "last": last, "open_now": a["open_now"], "stale": bool(last and last < cutoff)})
    again.sort(key=lambda x: (not x["stale"], x["outcome"] != "interviewed", -x["open_now"]))
    return {
        "summary": {"applications": n, "companies": len({a["company_key"] for a in apps}),
                    "outcomes": {o: counts.get(o, 0) for o in hist.OUTCOMES},
                    "labels": hist.LABEL,
                    "answered": round((n - counts.get("applied", 0)) / n, 3) if n else 0,
                    "interview_rate": round((counts.get("interviewed", 0) + counts.get("offer", 0)) / n, 3) if n else 0,
                    "median_days_to_decision": med(waits), "median_days_to_rejection": med(rej_waits),
                    "first": min((a["applied_on"] for a in apps if a["applied_on"]), default=None),
                    "last": max((a["applied_on"] for a in apps if a["applied_on"]), default=None)},
        "months": list(months.values()),
        "hiring_again": again[:40],
        "rows": apps,
    }


def runs(con, limit=30):
    return _rows(con, "SELECT *, json_extract(summary, '$.flagged') AS flagged FROM runs ORDER BY id DESC LIMIT ?", (limit,))


# ---------------------------------------------------------------- terminal
def print_stats(con, profile):
    o = overview(con, profile)
    print(f"postings {o['postings']:,} | matches {o['matches']:,} | open (45d) {o['open_matches']} | "
          f"companies {o['companies']:,} | followed {o['followed']}")
    print(f"description coverage of matches: {o['description_coverage']:.0%}")
    print("\nTop companies to follow:")
    for c in companies(con, profile, include_applied=True)[:12]:
        print(f"  {c['follow_score']:6.1f}  {c['name'][:34]:34}  {'; '.join(c['why'][:3])}")
    print("\nLearning priorities (skills matching roles ask for that you don't list yet):")
    for g in learning_priorities(con, profile, 10):
        print(f"  {g['label'][:34]:34} in {g['share']:.0%} of roles, required in {g['required_share']:.0%}")
