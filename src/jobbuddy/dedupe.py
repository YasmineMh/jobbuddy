"""The same vacancy advertised by several companies (an end client plus IT-services firms and
recruiters re-posting it, or several agencies racing each other for one client).

Two postings from DIFFERENT companies are the same job when their descriptions share most of
their text. Measured as the overlap coefficient of 6-word shingles, |A∩B| / min(|A|,|B|):
agencies trim the client's ad or wrap it in their own boilerplate, so plain Jaccard would miss
them. Titles must also be close, so two ads that merely share a long company blurb (one
agency, two different roles) don't merge.

In each group one posting is the one to show (dup_primary = 1): the direct employer's own ad if
it is in the group, otherwise the one posted first. The others are re-posts (dup_primary = 0),
hidden by default and listed in the primary's detail view.

Postings without a stored description can't be compared and are left alone.
"""
import collections
import re
import zlib

from . import db
from .text import company_key

SHINGLE = 6
OVERLAP = 0.55          # share of the shorter ad found in the longer one
TITLE_SIM = 0.5         # Jaccard of title words
MIN_SHINGLES = 25       # shorter ads than this are too thin to compare
COMMON_DF = 40          # a shingle in more ads than this is boilerplate ("equal opportunity employer…")
WINDOW_DAYS = 120
_WORD = re.compile(r"[a-zà-ÿ0-9+#]+")
_TITLE_NOISE = {"m", "f", "d", "w", "x", "h", "all", "genders", "senior", "sr", "remote", "hybrid", "the", "a",
                "and", "of", "for", "in", "en", "de", "et", "with"}


def shingles(text):
    words = _WORD.findall((text or "").lower())
    return {zlib.crc32(" ".join(words[i:i + SHINGLE]).encode()) for i in range(max(0, len(words) - SHINGLE + 1))}


def title_words(t):
    return {w for w in _WORD.findall((t or "").lower()) if w not in _TITLE_NOISE}


def title_sim(a, b):
    a, b = title_words(a), title_words(b)
    return len(a & b) / len(a | b) if a and b else 0.0


def same_employer(a, b):
    """'qdrant.tech' / 'Qdrant', 'Leyton CognitX' / 'Leyton': one employer under two names."""
    a, b = company_key(a), company_key(b)
    ta, tb = a.split()[:1], b.split()[:1]
    return bool(a and b and (a in b or b in a or (ta and ta == tb)))


def run(con, log=print):
    rows = con.execute(
        "SELECT p.id, p.company_id, c.name AS company, p.title, p.employer_type, COALESCE(p.posted_date, p.first_seen) AS d, "
        "d.text FROM postings p JOIN descriptions d ON d.posting_id = p.id JOIN companies c ON c.id = p.company_id "
        "WHERE p.verdict IN ('match', 'flagged') AND COALESCE(p.posted_date, p.first_seen) >= date('now', ?)",
        (f"-{WINDOW_DAYS} day",)).fetchall()
    sh = {r["id"]: shingles(r["text"]) for r in rows}
    info = {r["id"]: r for r in rows}
    df = collections.Counter(x for s in sh.values() for x in s)
    for pid in sh:
        sh[pid] = {x for x in sh[pid] if df[x] <= COMMON_DF}
    index = collections.defaultdict(list)
    for pid, s in sh.items():
        if len(s) >= MIN_SHINGLES:
            for x in s:
                index[x].append(pid)
    # candidate pairs: share at least a handful of rare shingles
    shared = collections.Counter()
    for ids in index.values():
        if 1 < len(ids) <= COMMON_DF:
            for i, a in enumerate(ids):
                for b in ids[i + 1:]:
                    if info[a]["company_id"] != info[b]["company_id"]:
                        shared[(a, b) if a < b else (b, a)] += 1
    parent = {}

    def find(x):
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    pairs, linked = 0, set()
    for (a, b), n in shared.items():
        small = min(len(sh[a]), len(sh[b]))
        ts = title_sim(info[a]["title"], info[b]["title"])
        if n < 10 or n / small < OVERLAP or ts < TITLE_SIM:
            continue
        # One employer under two names shares its blurb across different roles: only an
        # (almost) identical title is the same vacancy there.
        if same_employer(info[a]["company"], info[b]["company"]) and ts < 0.85:
            continue
        pairs += 1
        linked |= {a, b}
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    groups = collections.defaultdict(list)
    for pid in linked:
        groups[find(pid)].append(pid)
    rank = {"direct": 0, "unknown": 1, None: 1, "consultancy": 2, "recruiter": 3}
    with db.tx(con):
        con.execute("UPDATE postings SET dup_group = NULL, dup_primary = NULL WHERE dup_group IS NOT NULL")
        n_groups = 0
        for members in groups.values():
            if len(members) < 2 or len({info[m]["company_id"] for m in members}) < 2:
                continue
            n_groups += 1
            best = min(members, key=lambda m: (rank.get(info[m]["employer_type"], 1), info[m]["d"] or "9", m))
            gid = min(members)
            for m in members:
                con.execute("UPDATE postings SET dup_group = ?, dup_primary = ? WHERE id = ?",
                            (gid, int(m == best), m))
    log(f"dedupe: {len(rows)} ads compared | {pairs} matching pair(s) | {n_groups} group(s) of the same job")
    return n_groups


def group(con, gid):
    if not gid:
        return []
    return [dict(r) for r in con.execute(
        "SELECT p.id, p.title, p.url, p.location, p.posted_date, p.first_seen, p.employer_type, p.dup_primary, "
        "c.name AS company FROM postings p JOIN companies c ON c.id = p.company_id WHERE p.dup_group = ? "
        "ORDER BY p.dup_primary DESC, COALESCE(p.posted_date, p.first_seen)", (gid,))]
