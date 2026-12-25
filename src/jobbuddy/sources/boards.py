"""Company careers boards with a public API: Ashby, Greenhouse, Lever, SmartRecruiters.

Each is polled per company, by the name in the board's address. The full advert comes with the
listing (SmartRecruiters needs one more request per job, so its titles are filtered first).
"""
import concurrent.futures
import html
import re
import urllib.parse

from .base import Job, Source, day, dicts, text


class Board(Source):
    example = ""
    starter = ()
    root = None            # regex: a job URL -> the company's board address

    def __init__(self):
        self.help = (f"Company boards checked on every run, one per line: the name in the address ({self.example}). "
                     "Boards of companies you follow are added automatically.")
        self.fields = [{"key": "orgs", "label": "Company boards", "type": "lines"}]

    def defaults(self, profile):
        return {"enabled": True, "orgs": list(self.starter)}

    def jobs(self, http, org, f=None):
        """Every open posting on one company's board, or None when there is no such board."""
        raise NotImplementedError

    def fetch(self, cfg, f):
        orgs = list(dict.fromkeys([*cfg["orgs"], *f.followed.get(self.id, [])]))
        n = live = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for jobs in pool.map(lambda o: self._safe(f, o), orgs):
                live += bool(jobs)
                for j in jobs or []:
                    if f.recent(j.date):
                        n += 1
                        yield j
        f.log(f"  {self.id}: {n} recent postings from {live} of {len(orgs)} boards")

    def _safe(self, f, org):
        try:
            return self.jobs(f.http, org, f)
        except (AttributeError, TypeError, KeyError, ValueError) as e:      # a board with an unexpected shape
            f.log(f"  {self.id} {org}: unreadable answer ({type(e).__name__})")
            return None


def _q(s):
    return urllib.parse.quote(s, safe="")


class Ashby(Board):
    id, label, example = "ashby", "Ashby boards", "jobs.ashbyhq.com/<name>"
    starter = ("mistral.ai", "n8n", "supabase", "elevenlabs", "synthesia", "lovable", "qdrant.tech", "dust")
    root = re.compile(r"(https://jobs\.ashbyhq\.com/[^/?#]+)")

    def jobs(self, http, org, f=None):
        data = http.json(f"https://api.ashbyhq.com/posting-api/job-board/{_q(org)}", retries=1)
        if not isinstance(data, dict):
            return None
        out = []
        for j in dicts(data.get("jobs")):
            if j.get("isListed", True) and j.get("jobUrl"):
                more = [text(x.get("location") if isinstance(x, dict) else x) for x in j.get("secondaryLocations") or []]
                where = ", ".join(filter(None, [text(j.get("location")), *more]))
                if j.get("isRemote") and "remote" not in where.lower():
                    where = f"{where} (Remote)".strip()
                out.append(Job(url=j["jobUrl"], title=text(j.get("title")), company=text(data.get("name")) or org,
                               location=where, date=day(j.get("publishedAt")), source=self.id,
                               description=text(j.get("descriptionPlain")) or text(j.get("descriptionHtml"))))
        return out


class Greenhouse(Board):
    id, label, example = "greenhouse", "Greenhouse boards", "boards.greenhouse.io/<name>"
    starter = ("gitlab", "n26", "hellofresh", "adyen", "monzo", "celonis", "sumup", "togetherai")
    root = re.compile(r"(https://(?:job-boards|boards)(?:\.eu)?\.greenhouse\.io/[^/?#]+)")

    def jobs(self, http, org, f=None):
        data = http.json(f"https://boards-api.greenhouse.io/v1/boards/{_q(org)}/jobs?content=true", retries=1)
        if not isinstance(data, dict):
            return None
        return [Job(url=j["absolute_url"], title=text(j.get("title")), company=text(j.get("company_name")) or org,
                    location=text((j.get("location") or {}).get("name")), date=day(j.get("updated_at")),
                    source=self.id, description=html.unescape(text(j.get("content"))))
                for j in dicts(data.get("jobs")) if j.get("absolute_url")]


class Lever(Board):
    id, label, example = "lever", "Lever boards", "jobs.lever.co/<name>"
    starter = ("malt", "pigment", "blablacar", "contentsquare")
    root = re.compile(r"(https://jobs\.(?:eu\.)?lever\.co/[^/?#]+)")

    def jobs(self, http, org, f=None):
        data = http.json(f"https://api.lever.co/v0/postings/{_q(org)}?mode=json", retries=1)
        if not isinstance(data, list):
            return None
        out = []
        for j in dicts(data):
            url = j.get("hostedUrl") or j.get("applyUrl")
            if url:
                body = [text(j.get("descriptionPlain")) or text(j.get("description"))]
                body += [f"{text(x.get('text'))}\n{text(x.get('content'))}" for x in dicts(j.get("lists"))]
                body.append(text(j.get("additionalPlain")))
                out.append(Job(url=url, title=text(j.get("text")), company=org,
                               location=text((j.get("categories") or {}).get("location")),
                               date=day(j.get("createdAt")), source=self.id, description="\n\n".join(filter(None, body))))
        return out


class SmartRecruiters(Board):
    id, label, example = "smartrecruiters", "SmartRecruiters boards", "jobs.smartrecruiters.com/<name>"
    starter = ("Talan", "Devoteam")
    MAX_DETAILS = 25
    API = "https://api.smartrecruiters.com/v1/companies/"

    def jobs(self, http, org, f=None):
        data = http.json(f"{self.API}{_q(org)}/postings?limit=100", retries=1)
        if not isinstance(data, dict):
            return None
        rows = [p for p in dicts(data.get("content"))
                if f is None or (f.title_ok(text(p.get("name"))) and f.recent(day(p.get("releasedDate"))))]
        out = []
        for p in rows[:self.MAX_DETAILS]:
            j = http.json(f"{self.API}{_q(org)}/postings/{_q(text(p.get('id')))}", retries=1)
            url = isinstance(j, dict) and (j.get("postingUrl") or j.get("applyUrl"))
            if not url:
                continue
            sec = (j.get("jobAd") or {}).get("sections") or {}
            loc = j.get("location") or {}
            out.append(Job(
                url=url, title=text(j.get("name")), company=text((j.get("company") or {}).get("name")) or org,
                location=loc.get("fullLocation") or " ".join(text(loc.get(k)) for k in ("city", "country")).strip(),
                date=day(j.get("releasedDate")), source=self.id, industry=text((j.get("industry") or {}).get("label")),
                description="\n\n".join(text((sec.get(k) or {}).get("text")) for k in (
                    "companyDescription", "jobDescription", "qualifications", "additionalInformation"))))
        return out
