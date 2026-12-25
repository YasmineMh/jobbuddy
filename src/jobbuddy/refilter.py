"""Apply the current profile to postings already stored.

Runs after the profile changes. Postings with a stored advert are judged in full; the others on
their title only. Your own marks (saved, applied, notes) and AI verdicts are never touched.
"""
import datetime

from . import db, dedupe, settings, store
from .gates import TITLE_BUCKETS, Gatekeeper, Posting
from .score import Scorer


def run(con, log=print):
    profile = settings.profile(con)
    gate, scorer = Gatekeeper(profile), Scorer(profile)
    rows = con.execute("SELECT p.id, p.url, p.title, p.first_seen, p.location, p.portal, p.verdict, p.filter_bucket, p.applicants, "
                       "c.name AS company, c.industry FROM postings p JOIN companies c ON c.id = p.company_id").fetchall()
    recent = (datetime.date.today() - datetime.timedelta(days=14)).isoformat()
    changed = {}
    with db.tx(con):
        for i, r in enumerate(rows):
            d = con.execute("SELECT text FROM descriptions WHERE posting_id = ?", (r["id"],)).fetchone()
            if d:
                post = Posting(r["url"], r["title"], r["company"], r["location"] or "", d["text"], r["industry"] or "",
                               r["portal"] or "")
                f = store.decision_fields(gate.evaluate(post), scorer, post.title, post.description, r["applicants"])
            elif not gate.title_ok(r["title"]):
                hit = gate.evaluate(Posting(r["url"], r["title"])).reason
                f = {"verdict": "filtered", "filter_bucket": hit.bucket, "filter_reason": hit.reason, "evidence": None}
            elif r["verdict"] == "filtered" and r["filter_bucket"] in TITLE_BUCKETS and (r["first_seen"] or "") >= recent:
                # Its title passes now, but the advert was never fetched: read it on the next run.
                # (Older ones stay as they are; they are most likely gone.)
                f = {"verdict": "unknown", "filter_bucket": None, "filter_reason": None, "evidence": None}
            else:
                continue
            if f["verdict"] != r["verdict"]:
                key = (r["verdict"], f["verdict"])
                changed[key] = changed.get(key, 0) + 1
            store.save_decision(con, r["id"], f)
            if (i + 1) % 5000 == 0:
                log(f"  {i + 1:,} of {len(rows):,}")
    with db.tx(con):
        store.label_companies(con)
    log(f"refilter: {len(rows):,} postings checked | " +
        (", ".join(f"{a} → {b}: {n}" for (a, b), n in sorted(changed.items())) or "nothing changed"))
    dedupe.run(con, log)
    return changed
