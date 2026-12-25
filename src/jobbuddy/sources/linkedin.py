"""LinkedIn's public job pages (the ones shown without signing in).

Search returns an HTML list of cards, 10 per page; a posting's own page carries the full advert, the
live location, the applicant count and whether it is closed. Both are parsed with small patterns.
Written for Job Buddy after reading ai-job-search's TypeScript client (see NOTICE).

LinkedIn rate-limits, and an empty answer is nearly always that rather than a removed job. Callers
must treat None from detail() as "not read yet", never as closed.
"""
import html
import re
import urllib.parse
from dataclasses import dataclass, field

from .base import Job, Source, day, plain, searches

SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
DETAIL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/"
COMPANY = re.compile(r"https://([a-z]{2,3}\.)?(www\.)?linkedin\.com/company/[^/]+/?$")


def job_id(url):
    """The posting id, only for a real linkedin.com address: an 8-digit number on another site's URL
    is that site's id, and would fetch an unrelated LinkedIn posting."""
    parts = urllib.parse.urlsplit(url or "")
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not (host == "linkedin.com" or host.endswith(".linkedin.com")):
        return ""
    m = re.search(r"(\d{8,})/?$", parts.path) or re.search(r"(\d{8,})", parts.path)
    return m.group(1) if m else ""


def _inner(rx, s):
    m = re.search(rx, s, re.S | re.I)
    return re.sub(r"\s+", " ", plain(m.group(1))).strip() if m else ""


def _href(rx, s):
    m = re.search(rx, s, re.S | re.I)
    return html.unescape(m.group(1)).split("?")[0] if m else ""


def parse_search(page):
    """Job cards from a search page. One malformed card never breaks the rest."""
    out = []
    for chunk in re.split(r'data-entity-urn="urn:li:jobPosting:', page or "")[1:]:
        url = _href(r'class="base-card__full-link[^"]*"[^>]*href="([^"]+)"', chunk)
        title = (_inner(r'class="base-search-card__title"[^>]*>(.*?)</h3>', chunk)
                 or _inner(r'class="sr-only"[^>]*>(.*?)</span>', chunk))
        if not url or not title or not job_id(url):
            continue
        sub = re.search(r'class="base-search-card__subtitle"[^>]*>(.*?)</h4>', chunk, re.S | re.I)
        sub = sub.group(1) if sub else ""
        link = _href(r'href="([^"]+)"', sub)
        out.append(Job(url=url, title=title, company=re.sub(r"\s+", " ", plain(sub)).strip(),
                       location=_inner(r'class="job-search-card__location"[^>]*>(.*?)</span>', chunk),
                       date=day(_href(r'class="job-search-card__listdate[^"]*"[^>]*datetime="([^"]+)"', chunk)),
                       source="linkedin", company_url=link if COMPANY.match(link) else ""))
    return out


@dataclass
class Detail:
    title: str
    company: str = ""
    company_url: str = ""
    location: str = ""
    description: str = ""
    closed: bool = False
    applicants: str = ""
    criteria: dict = field(default_factory=dict)     # "industries", "employment type", ...

    def is_same_job(self, title):
        """Catches a wrong id: the live title must resemble the one we stored."""
        a, b = (re.sub(r"[^a-z0-9]", "", t.lower())[:20] for t in (title, self.title))
        return not a or not b or a in b or b in a


def _div(page, cls):
    """Inner HTML of the first <div> with this class, allowing nested divs."""
    m = re.search(rf'<div[^>]*class="[^"]*{re.escape(cls)}[^"]*"[^>]*>', page, re.I)
    if not m:
        return ""
    depth = 1
    for t in re.finditer(r"<(/?)div\b", page[m.end():], re.I):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            return page[m.end():m.end() + t.start()]
    return ""


def parse_detail(page):
    """A Detail, or None when the page isn't a job page (usually rate limiting)."""
    page = page or ""
    title = _inner(r'class="[^"]*(?:top-card-layout__title|topcard__title)[^"]*"[^>]*>(.*?)</h[123]>', page)
    if not title:
        return None
    org = re.search(r'class="topcard__org-name-link[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page, re.S | re.I)
    link = html.unescape(org.group(1)).split("?")[0] if org else ""
    ap = re.search(r"Be among the first \d+ applicants|[\d,]+ applicants?", page)
    crit = {re.sub(r"\s+", " ", plain(k)).lower(): re.sub(r"\s+", " ", plain(v)) for k, v in re.findall(
        r'job-criteria-subheader[^>]*>(.*?)</h3>.*?job-criteria-text[^>]*>(.*?)</span>', page, re.S | re.I)}
    return Detail(
        title=title, company=re.sub(r"\s+", " ", plain(org.group(2))).strip() if org else "",
        company_url=link if COMPANY.match(link) else "",
        location=_inner(r'topcard__flavor--bullet"?[^>]*>(.*?)</span>', page),
        description=_div(page, "show-more-less-html__markup") or _div(page, "description__text"),
        closed=bool(re.search(r"No longer accepting applications|no longer available|This job is no longer", page, re.I)),
        applicants=ap.group(0) if ap else "", criteria=crit)


def detail(http, url):
    """Read one posting's page. None = couldn't be read now."""
    jid = job_id(url)
    if not jid:
        return None
    for _ in range(2):
        _, page = http.get(DETAIL + jid)
        d = parse_detail(page)
        if d:
            return d
        http.sleep(4)
    return None


class LinkedIn(Source):
    id, label = "linkedin", "LinkedIn"
    help = ("Public job search, one search per row, 10 results per page. The most productive source "
            "and the slowest: it is read politely, one page at a time.")
    fields = [{"key": "pages", "label": "Pages per search", "type": "int", "min": 1, "max": 20},
              {"key": "queries", "label": "Searches", "type": "rows",
               "columns": [("name", "Name"), ("query", "Search text"), ("location", "Location")]}]

    def defaults(self, profile):
        return {"enabled": True, "pages": 5,
                "queries": [{"name": n, "query": q, "location": w} for n, q, w in searches(profile)]}

    def fetch(self, cfg, f):
        pages = f.pages or cfg["pages"]
        for i, r in enumerate(cfg["queries"]):
            n = 0
            for page in range(pages):
                q = urllib.parse.urlencode({"keywords": r["query"], "location": r["location"],
                                            "f_TPR": f"r{f.days * 86400}", "start": page * 10})
                status, body = f.http.get(f"{SEARCH}?{q}")
                jobs = parse_search(body)
                if not jobs:
                    if status not in (200, 400, 404):
                        f.log(f"  linkedin {r['name']}: page {page + 1} not answered (HTTP {status or 'timeout'})")
                    break
                n += len(jobs)
                yield from jobs
            f.log(f"  linkedin {i + 1}/{len(cfg['queries'])} {r['name']}: {n} results")
