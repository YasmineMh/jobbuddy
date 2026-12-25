"""Sites with a cross-company search or feed: Workable, freehire, and remote-first boards."""
import urllib.parse

from .base import Job, Source, day, dicts, searches, text


class Workable(Source):
    id, label = "workable", "Workable"
    help = "Workable's search across all the companies that use it. Leave a location empty for anywhere."
    fields = [{"key": "queries", "label": "Searches by location", "type": "rows",
               "columns": [("name", "Name"), ("query", "Search text"), ("location", "Location")]},
              {"key": "remote", "label": "Remote-only searches", "type": "rows",
               "columns": [("name", "Name"), ("query", "Search text")]}]
    PAGES = 6

    def defaults(self, profile):
        rows = searches(profile)
        remote = list(dict.fromkeys(q for _, q, _ in rows))
        return {"enabled": True, "queries": [{"name": n, "query": q, "location": w} for n, q, w in rows],
                "remote": [{"name": f"r{i + 1}", "query": q} for i, q in enumerate(remote)]}

    def fetch(self, cfg, f):
        n = 0
        todo = [({"query": r["query"], **({"location": r["location"]} if r["location"] else {})}, self.PAGES)
                for r in cfg["queries"]] + [({"query": r["query"], "remote": "true"}, 4) for r in cfg["remote"]]
        for params, pages in todo:
            token = ""
            for _ in range(pages):
                q = urllib.parse.urlencode({"limit": 20, **params, **({"pageToken": token} if token else {})})
                data = f.http.json(f"https://jobs.workable.com/api/v1/jobs?{q}")
                if not isinstance(data, dict) or not data.get("jobs"):
                    break
                for j in dicts(data["jobs"]):
                    date = day(j.get("created"))
                    if j.get("url") and f.recent(date):
                        loc = j.get("location")
                        where = ", ".join(filter(None, (text(loc.get(k)) for k in ("city", "subregion", "countryName")))) \
                            if isinstance(loc, dict) else text(loc)
                        if text(j.get("workplace")).lower() == "remote" and "remote" not in where.lower():
                            where = f"Remote — {where}" if where else "Remote"
                        n += 1
                        yield Job(url=j["url"], title=text(j.get("title")),
                                  company=text((j.get("company") or {}).get("title")), location=where, date=date,
                                  source=self.id, description=" ".join(text(j.get(k)) for k in (
                                      "description", "requirementsSection", "benefitsSection")))
                token = text(data.get("nextPageToken"))
                if not token:
                    break
        f.log(f"  workable: {n} recent postings from {len(todo)} searches")


class Freehire(Source):
    id, label = "freehire", "freehire"
    help = "freehire.me, a job aggregator. Leave a column empty to not filter on it."
    fields = [{"key": "queries", "label": "Searches", "type": "rows",
               "columns": [("name", "Name"), ("query", "Search text"), ("region", "Region (eu)"),
                           ("category", "Category (ml_ai)"), ("country", "Countries (FR,DE)")]}]

    def defaults(self, profile):
        countries = ",".join(dict.fromkeys(c for c in [profile.home_country, *profile.markets.relocate] if c))
        queries = list(dict.fromkeys(q for _, q, _ in searches(profile)))
        return {"enabled": True, "queries": [{"name": f"q{i + 1}", "query": q, "region": "", "category": "",
                                              "country": countries} for i, q in enumerate(queries)]}

    def fetch(self, cfg, f):
        n = 0
        for r in cfg["queries"]:
            p = [("limit", 25), ("offset", 0), ("semantic_ratio", 0), ("include_description", "true"),
                 ("description_format", "text"), ("posted_within_days", f.days)]
            if r["query"]:
                p.append(("q", r["query"]))
            for key, param in (("region", "regions"), ("category", "category"), ("country", "countries")):
                p += [(param, v.strip().lower() if param != "category" else v.strip())
                      for v in r[key].split(",") if v.strip()]
            data = f.http.json("https://freehire.me/api/v1/agent/jobs/search?" + urllib.parse.urlencode(p))
            rows = data if isinstance(data, list) else next(
                (data[k] for k in ("data", "jobs", "results", "items") if isinstance((data or {}).get(k), list)), [])
            for j in dicts(rows):
                url = text(j.get("url")) or text(j.get("apply_url"))     # "url" is empty on many rows
                if url:
                    n += 1
                    yield Job(url=url, title=text(j.get("title")), company=text(j.get("company")),
                              location=text(j.get("location")), date=day(j.get("posted_at")), source=self.id,
                              description=text(j.get("description")))
        f.log(f"  freehire: {n} postings from {len(cfg['queries'])} searches")


class RemoteBoards(Source):
    id, label = "remote_boards", "Remote job boards"
    help = "Remote-first boards with a public JSON feed (RemoteOK, Jobicy, Himalayas)."
    fields = [{"key": "feeds", "label": "Feeds", "type": "rows", "columns": [("name", "Name"), ("url", "Feed address")]}]

    def defaults(self, profile):
        return {"enabled": True, "feeds": [
            {"name": "remoteok", "url": "https://remoteok.com/api"},
            {"name": "jobicy", "url": "https://jobicy.com/api/v2/remote-jobs?count=50&industry=engineering"},
            {"name": "himalayas", "url": "https://himalayas.app/jobs/api?limit=50"}]}

    def fetch(self, cfg, f):
        n = 0
        for feed in cfg["feeds"]:
            data = f.http.json(feed["url"])
            rows = data if isinstance(data, list) else next(
                (data[k] for k in ("jobs", "data", "results") if isinstance((data or {}).get(k), list)), [])
            for j in dicts(rows):
                first = lambda *ks: next((j[k] for k in ks if j.get(k)), "")  # noqa: B023,E731
                url, title = text(first("url", "applicationLink", "jobUrl", "apply_url")), text(
                    first("position", "jobTitle", "title"))
                company = first("company", "companyName")
                date = day(first("date", "pubDate", "publishedAt", "createdAt"))
                if not url.startswith("https://") or not title or not f.recent(date):
                    continue
                loc = first("candidate_required_location", "jobGeo", "locationRestrictions", "location")
                loc = ", ".join(map(text, loc)) if isinstance(loc, list) else text(loc)
                n += 1
                yield Job(url=url, title=title, company=text(company.get("name") if isinstance(company, dict) else company),
                          location=f"Remote — {loc}"[:200] if loc else "Remote", date=date, source=self.id,
                          description=" ".join(text(j.get(k)) for k in ("description", "jobDescription"))
                          .strip() or text(first("jobExcerpt", "excerpt")))
        f.log(f"  remote boards: {n} recent postings from {len(cfg['feeds'])} feeds")
