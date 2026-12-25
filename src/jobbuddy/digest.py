"""Per-run digest (markdown): what changed since the last run, in the order you would read it.

URLs are written from the database verbatim - never retyped.
Only link-verified postings appear in the "new matches" table; unverified ones are counted
and left to the dashboard, where they carry an 'unverified' badge. Companies you applied to
before are kept in the table with the outcome of your last application there. Values-tagged
('flagged') postings are counted, not listed.
"""
from . import analytics, employer, history, paths, settings, workplace
from .lexicon import places, values


def path_for(run_id):
    return paths.digests_dir() / f"run-{int(run_id):04d}.md"


def _cell(s, n=60):
    return " ".join(str(s or "—").split()).replace("|", "／")[:n]


def build(con, run_id):
    profile = settings.profile(con)
    home = places.name_of(profile.home_country) if profile.home_country else "home"
    access_label = workplace.labels(profile)
    run = dict(con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())
    day = run["started_at"][:10]
    rows = [dict(r) for r in con.execute(
        "SELECT p.*, c.name AS company, c.applied_before, c.history, c.history_on, c.followed FROM postings p "
        "JOIN companies c ON c.id = p.company_id WHERE p.verdict IN ('match', 'flagged') AND p.origin = 'run' "
        "AND c.hidden = 0 "
        "AND p.id IN (SELECT posting_id FROM observations GROUP BY posting_id HAVING MIN(run_id) = ?) "
        "ORDER BY c.followed DESC, p.score DESC", (run_id,))]
    blocked = [p for p in rows if p["verdict"] == "match" and p["access"] == "blocked"]
    reposts = [p for p in rows if p["verdict"] == "match" and p["dup_primary"] == 0]
    new = [p for p in rows if p["verdict"] == "match" and p not in blocked and p not in reposts]
    flagged = [p for p in rows if p["verdict"] == "flagged"]
    verified = [p for p in new if p["link_status"] == "OK"]
    unverified = [p for p in new if p["link_status"] != "OK"]
    applied = [p for p in new if p["applied_before"]]
    out = [f"# Job Buddy — {day} (run {run_id})", ""]
    out.append(f"**{len(new)} new matching roles** · {len(verified)} link-verified · "
               f"{len(unverified)} awaiting verification · {len(applied)} at companies you applied to before "
               f"(marked in the table).")
    if flagged:
        tags = {}
        for p in flagged:
            for t in (p["flags"] or "").split(","):
                if t:
                    tags[t] = tags.get(t, 0) + 1
        out.append(f"{len(flagged)} more passed every gate but carry a values tag and are hidden: " +
                   ", ".join(f"{(values.CATEGORIES[t].label if t in values.CATEGORIES else t).lower()} {n}" for t, n in sorted(tags.items())) +
                   " (shown in the dashboard when you un-hide the tag).")
    if blocked or reposts:
        out.append(f"Also hidden, as in the dashboard: {len(blocked)} that need a move and say no sponsorship, "
                   f"{len(reposts)} re-posts of a job already listed by another company.")
    out.append("")
    if verified:
        out += ["## New matches (verified links)", "",
                f"| Score | Role | Company | Employer | From {home} | Location | Applicants | Skills you have | Your history |",
                "|---|---|---|---|---|---|---|---|---|"]
        for p in verified[:30]:
            star = "★ " if p["followed"] else ""
            sm = f"{round(p['skill_match'] * 100)}%" if p["skill_match"] is not None else "—"
            hist = (f"{history.LABEL.get(p['history'], p['history']).lower()} {p['history_on'] or ''}".strip()
                    if p["history"] else "—")
            emp = employer.LABEL.get(p["employer_type"] or "unknown", "—")
            acc = access_label.get(p["access"], "—")
            out.append(f"| {round(p['score'] or 0)} | [{_cell(p['title'])}]({p['url']}) | {star}{_cell(p['company'], 28)} "
                       f"| {emp} | {acc} | {_cell(p['location'], 28)} | {_cell(p['applicants'], 32)} | {sm} "
                       f"| {_cell(hist, 34)} |")
        out.append("")
    followed_new = [p for p in new if p["followed"]]
    if followed_new:
        out += ["## Companies you follow posted", ""]
        for p in followed_new:
            out.append(f"- **{p['company']}** — [{_cell(p['title'], 80)}]({p['url']})")
        out.append("")
    top = [c for c in analytics.companies(con, profile, days=180) if not c["followed"]][:8]
    if top:
        out += ["## Companies worth following", ""]
        for c in top:
            link = f" · [LinkedIn]({c['linkedin_url']})" if c.get("linkedin_url") else ""
            careers = f" · [careers]({c['careers_url']})" if c.get("careers_url") else ""
            applied_note = (f" · you applied: {history.LABEL.get(c['history'], '').lower()} {c['history_on'] or ''}".rstrip()
                            if c["applied_before"] else "")
            out.append(f"- **{c['name']}** ({c['follow_score']}) — {'; '.join(c['why'][:4])}{link}{careers}{applied_note}")
        out.append("")
    gaps = analytics.learning_priorities(con, profile, 6)
    if gaps:
        out += ["## Skills to keep learning", ""]
        for g in gaps:
            trend = ""
            if g["trend"] is not None and abs(g["trend"]) >= 0.03:
                trend = f" ({'↑' if g['trend'] > 0 else '↓'} {abs(g['trend']):.0%} vs earlier)"
            out.append(f"- **{g['label']}** — in {g['share']:.0%} of matching roles, "
                       f"required in {g['required_share']:.0%} of those{trend}")
        out.append("")
    out.append("_Dashboard: `jobbuddy serve`_")
    text = "\n".join(out) + "\n"
    paths.ensure()
    path_for(run_id).write_text(text, encoding="utf-8")
    return text


def latest():
    files = sorted(paths.digests_dir().glob("run-*.md"))
    return files[-1].read_text(encoding="utf-8") if files else None


def get(run_id):
    p = path_for(run_id)
    return p.read_text(encoding="utf-8") if p.exists() else None
