"""HTTP routes. Thin: every route calls into analytics / settings / judge, which hold the logic and
are shared with the command line."""
import csv
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from .. import __version__, ai, analytics, db, digest, gates, judge, settings, sources, workplace
from .. import history as applications
from ..lexicon import focus, languages, places, roles, skills, stacks, values
from ..profile import ProfileError
from . import schemas as S
from . import tasks
from .security import require_write

read = APIRouter(prefix="/api")
write = APIRouter(prefix="/api", dependencies=[Depends(require_write)])


def get_db():
    con = db.connect(threads=True)
    try:
        yield con
    finally:
        con.close()


def fresh_db(con=Depends(get_db)):
    """For pages that show your application history: re-read the spreadsheet if it changed."""
    applications.refresh(con, settings.profile(con))
    return con


def me(con=Depends(get_db)):
    return settings.profile(con)


def _cap(name):
    return name[:1].upper() + name[1:] if name and name.islower() else name


def _found(x):
    if not x:
        raise HTTPException(404, "not found")
    return x


# ---------------------------------------------------------------- jobs
class JobFilters:
    """The Jobs view's filters, shared by the JSON list and the CSV export."""

    def __init__(self, q: str = "", verdict: str = "match", country: str = "", state: str = "",
                 since: str = Query("", description="days back; empty = any time"),
                 hide: Optional[str] = Query(None, description="comma-separated tags; absent = defaults, empty = none"),
                 applied: Optional[str] = None, open: str = "1", shape: str = "", sort: str = "score",
                 employer: str = "", mode: str = "", ai: str = "", page: int = Query(1, ge=1)):
        if since and not since.isdigit():
            raise HTTPException(400, "since must be a number of days")
        self.page = page
        self.kw = dict(q=q, verdict=verdict, country=country, state=state, since_days=since or None, hide=hide,
                       applied=applied, open_only=open == "1", shape=shape, sort=sort, employer=employer,
                       mode=mode, ai=ai)


@read.get("/jobs", response_model=S.JobsPage)
def list_jobs(f: JobFilters = Depends(), con=Depends(fresh_db)):
    res = analytics.jobs(con, **f.kw, page=f.page, per_page=50)
    for r in res["rows"]:
        r["company"] = _cap(r["company"])
    res["tag_counts"] = analytics.tag_counts(con, f.kw["since_days"])
    return res


@read.get("/jobs/{pid}", response_model=S.JobDetail)
def get_job(pid: int, con=Depends(get_db), p=Depends(me)):
    d = _found(analytics.job_detail(con, p, pid))
    d["company"] = _cap(d["company"])
    return d


@write.post("/jobs/{pid}", response_model=S.Ok)
def update_job(pid: int, body: S.JobUpdate, con=Depends(get_db)):
    sets = body.model_dump(exclude_unset=True)
    if sets:
        cols = ", ".join(f"{k} = ?" for k in sets)
        con.execute(f"UPDATE postings SET {cols}, updated_at = ? WHERE id = ?", (*sets.values(), db.now(), pid))
        con.commit()
    return {"ok": True}


@write.post("/jobs/{pid}/judge", response_model=S.JudgeResult)
def judge_job(pid: int, con=Depends(get_db)):
    try:
        return {"ok": True, "answer": judge.judge_one(con, pid)}
    except judge.JudgeError as e:
        raise HTTPException(400, str(e))


EXPORT_COLS = ["score", "title", "company", "location", "country", "posted_date", "first_seen", "applicants",
               "skill_match", "sponsorship", "employer_type", "shape", "link_status", "user_state", "history",
               "history_on", "flags", "work_mode", "remote_scope", "visa", "access", "dup_count", "dup_primary",
               "industry", "ai_verdict", "ai_score", "ai_summary", "filter_bucket", "url", "careers_url", "linkedin_url"]


def _cell(v):
    # Neutralise spreadsheet formulas in third-party text (CSV injection).
    return "'" + v if isinstance(v, str) and v and v[0] in "=+-@" else v


@read.get("/export/jobs.csv", response_class=Response, responses={200: {"content": {"text/csv": {}}}})
def export_jobs(f: JobFilters = Depends(), con=Depends(get_db)):
    res = analytics.jobs(con, **f.kw, page=1, per_page=100000)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=EXPORT_COLS, extrasaction="ignore")
    w.writeheader()
    for r in res["rows"]:
        w.writerow({k: _cell(v) for k, v in r.items()})
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="jobbuddy-jobs.csv"'})


# ---------------------------------------------------------------- overview, companies, targets
@read.get("/overview", response_model=S.OverviewPage)
def overview(weeks: int = Query(20, ge=1, le=104), days: int = Query(90, ge=1, le=730), con=Depends(fresh_db),
             p=Depends(me)):
    return {"overview": analytics.overview(con, p), "weekly": analytics.weekly(con, weeks),
            "countries": analytics.countries(con, days), "funnel": analytics.funnel(con, days)}


@read.get("/companies", response_model=list[S.CompanyRow])
def list_companies(days: int = Query(180, ge=1, le=3650), q: str = "", followed: str = "", applied: str = "show",
                   history: str = "", con=Depends(fresh_db), p=Depends(me)):
    rows = analytics.companies(con, p, days=days, q=q, only_followed=followed == "1",
                               include_applied=applied != "hide", history=history)
    for r in rows:
        r["name"] = _cap(r["name"])
    return rows


@read.get("/companies/{cid}", response_model=S.CompanyDetail)
def get_company(cid: int, con=Depends(get_db), p=Depends(me)):
    d = _found(analytics.company_detail(con, p, cid))
    d["name"] = _cap(d["name"])
    return d


@write.post("/companies/{cid}", response_model=S.Ok)
def update_company(cid: int, body: S.CompanyUpdate, con=Depends(get_db)):
    sets = body.model_dump(exclude_unset=True)
    for k in ("followed", "hidden"):
        if k in sets:
            sets[k] = 1 if sets[k] else 0
    if sets:
        con.execute(f"UPDATE companies SET {', '.join(f'{k} = ?' for k in sets)} WHERE id = ?", (*sets.values(), cid))
        con.commit()
    return {"ok": True}


@read.get("/targets", response_model=list[S.Target])
def targets(days: int = Query(365, ge=30, le=3650), con=Depends(fresh_db), p=Depends(me)):
    rows = analytics.targets(con, p, days)
    for r in rows:
        r["name"] = _cap(r["name"])
    return rows


@read.get("/skills", response_model=S.SkillsPage)
def skills_page(days: int = Query(180, ge=1, le=3650), con=Depends(get_db), p=Depends(me)):
    st = analytics.skill_stats(con, p, days)
    top = [s["skill"] for s in st["skills"][:6]]
    return {"stats": st, "priorities": analytics.learning_priorities(con, p, 15),
            "months": analytics.skill_months(con, top),
            "categories": sorted({c for _, _, c, _ in skills.TAXONOMY})}


@read.get("/history", response_model=S.HistoryPage)
def history(con=Depends(fresh_db)):
    d = analytics.history(con)
    for r in d["rows"] + d["hiring_again"]:
        r["company"] = _cap(r["company"])
    return d


# ---------------------------------------------------------------- runs
@read.get("/runs", response_model=S.RunsPage)
def runs(con=Depends(get_db)):
    return {"runs": analytics.runs(con), "job": tasks.status()}


@read.get("/digest/{run_id}", response_model=S.Digest)
def get_digest(run_id: int):
    return {"markdown": digest.get(run_id)}


@write.post("/run", response_model=S.Started)
def start_job(body: S.StartJob, con=Depends(get_db)):
    if not settings.configured(con):
        raise HTTPException(400, "Set up your profile first.")
    try:
        tasks.start(body.kind, days=body.days, limit=body.limit)
    except tasks.Busy as e:
        raise HTTPException(409, str(e))
    return {"ok": True, "kind": body.kind}


# ---------------------------------------------------------------- settings
@read.get("/settings", response_model=S.SettingsPage)
def get_settings(con=Depends(get_db)):
    return {"values": {k: settings.get(con, k) for k in ("sources", "ai")}, "sources_schema": sources.schema(),
            "providers": [p.describe() for p in ai.REGISTRY.values()],
            "default_criteria": judge.DEFAULT_CRITERIA}


@write.post("/settings", response_model=S.SettingsSaved)
def save_settings(body: S.SettingsSave, con=Depends(get_db)):
    try:
        return {"ok": True, "value": settings.save(con, body.section, body.value)}
    except ValueError as e:
        raise HTTPException(400, str(e))


@write.post("/settings/reset", response_model=S.SettingsSaved)
def reset_settings(body: S.SettingsReset, con=Depends(get_db)):
    try:
        return {"ok": True, "value": settings.reset(con, body.section, body.item)}
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---------------------------------------------------------------- profile
def _options(table, label=lambda k, v: v.label):
    return [{"id": k, "label": label(k, v)} for k, v in table.items()]


def _countries():
    return [{"id": c.code, "label": c.name} for c in sorted(places.COUNTRIES, key=lambda c: c.name)]


@read.get("/meta", response_model=S.Meta)
def meta(con=Depends(get_db), p=Depends(me)):
    used = [c for c in dict.fromkeys([p.home_country, *p.markets.relocate]) if c]
    return {"version": __version__, "configured": settings.configured(con), "home_country": p.home_country,
            "home_name": places.name_of(p.home_country) if p.home_country else "home",
            "access_labels": workplace.labels(p), "bucket_labels": gates.BUCKET_LABEL,
            "values_tags": [{"id": v, "label": values.CATEGORIES[v].label} for v in p.values_flags],
            "countries": [{"id": c, "label": places.name_of(c)} for c in used] + [{"id": "REMOTE", "label": "Remote"}]}


@read.get("/profile", response_model=S.ProfilePage)
def get_profile(con=Depends(get_db), p=Depends(me)):
    return {"configured": settings.configured(con), "profile": p.to_dict(), "options": {
        "countries": _countries(),
        "languages": [{"id": k, "label": languages.LABEL.get(k, k)} for k in languages.NAMES],
        "focus": _options(focus.FOCUS), "stacks": _options(stacks.STACKS),
        "title_words": _options(roles.TITLE_WORDS, lambda k, v: k.capitalize()),
        "values": [{"id": k, "label": v.label} for k, v in values.CATEGORIES.items()],
        "skills": [{"id": sid, "label": label, "group": cat} for sid, label, cat, _ in skills.TAXONOMY]}}


@write.post("/profile", response_model=S.ProfileSaved)
def save_profile(body: S.ProfileModel, con=Depends(get_db)):
    try:
        p = settings.save_profile(con, body.model_dump())
    except ProfileError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "profile": p.to_dict(), "history_problem": applications.refresh(con, p),
            "stored_postings": con.execute("SELECT COUNT(*) FROM postings").fetchone()[0]}
