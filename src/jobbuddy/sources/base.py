"""What every job site provides.

A Source declares its settings as a list of fields (the dashboard builds the form from them), gives
defaults for a profile, and yields Jobs. Adding a site is one module plus one line in
sources/__init__.py: settings, the API and the dashboard need no change.
"""
import datetime
import html
import re
from dataclasses import dataclass, field

SLUG = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
NAME = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


@dataclass
class Job:
    url: str                     # verbatim from the site, never built or edited
    title: str
    company: str
    location: str = ""
    date: str = ""               # ISO day it was posted, when the site says
    source: str = ""
    description: str = ""        # as the site sent it, HTML included (store.clean turns it into text)
    industry: str = ""
    applicants: str = ""
    company_url: str = ""        # LinkedIn company page, verbatim


@dataclass
class Fetch:
    """What a source needs for one run."""
    http: object
    days: int = 7                # search window for search-style sites
    board_days: int = 45         # age limit for company boards
    pages: int = 0               # 0 = the source's own setting
    title_ok: object = lambda title: True      # cheap pre-filter, for sites needing a request per job
    followed: dict = field(default_factory=dict)      # board id -> extra slugs from the database
    log: object = print

    def recent(self, day):
        """Keep postings inside the board window; an unknown date is kept."""
        return not day or day >= (datetime.date.today() - datetime.timedelta(days=self.board_days)).isoformat()


def plain(markup):
    """A small piece of HTML (a title, a name) as text. Never use it on an advert: descriptions stay raw
    HTML until store.clean, whose guard needs the markup to see what was hidden."""
    s = html.unescape(markup or "")
    s = re.sub(r"(?i)<br\s*/?>|</(?:p|li|ul|ol|div|h\d)>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    s = re.sub(r" ?\n ?", "\n", re.sub(r"[ \t\xa0]+", " ", s))
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def day(value):
    """First 10 characters of an ISO date, or a unix time in s/ms, as an ISO day."""
    if isinstance(value, (int, float)) and value > 0:
        return datetime.date.fromtimestamp(value / 1000 if value > 1e11 else value).isoformat()
    m = re.match(r"\d{4}-\d{2}-\d{2}", str(value or ""))
    return m.group(0) if m else ""


def dicts(x):
    return [i for i in x if isinstance(i, dict)] if isinstance(x, list) else []


def text(x):
    return x if isinstance(x, str) else "" if x is None else str(x)


class Source:
    id = ""
    label = ""
    help = ""
    fields = []          # [{"key", "label", "type": bool|int|lines|rows, "columns", "min", "max"}]

    def defaults(self, profile):
        raise NotImplementedError

    def fetch(self, cfg, f: Fetch):
        """Yield Jobs. A failed request is skipped (and logged), never raised."""
        raise NotImplementedError

    def schema(self):
        return {"id": self.id, "label": self.label, "help": self.help,
                "fields": [{**x, "columns": [list(c) for c in x.get("columns", [])]} for x in self.fields]}

    # ---- settings
    def validate(self, cfg):
        """A cleaned copy of cfg, or ValueError with a readable message."""
        if not isinstance(cfg, dict):
            raise ValueError(f"{self.label}: settings must be an object")
        out = {"enabled": bool(cfg.get("enabled", True))}
        for x in self.fields:
            key, kind, v = x["key"], x["type"], cfg.get(x["key"])
            if kind == "bool":
                out[key] = bool(v)
            elif kind == "int":
                try:
                    out[key] = max(x.get("min", 0), min(x.get("max", 1000), int(v)))
                except (TypeError, ValueError):
                    raise ValueError(f"{self.label}: {x['label']} must be a number") from None
            elif kind == "lines":
                items = list(dict.fromkeys(str(i).strip() for i in (v or []) if str(i).strip()))
                bad = [i for i in items if not SLUG.match(i)]
                if bad:
                    raise ValueError(f"{self.label}: not a valid board name: {', '.join(bad[:3])}")
                out[key] = items[:500]
            else:
                rows = [{k: str(r.get(k, "")).strip()[:200] for k, _ in x["columns"]} for r in dicts(v or [])]
                out[key] = self._check_rows([r for r in rows if any(r.values())][:200])
        return out

    def _check_rows(self, rows):
        names = set()
        for i, r in enumerate(rows):
            if "name" in r:
                r["name"] = r["name"] or f"q{i + 1}"
                if not NAME.match(r["name"]) or r["name"] in names:
                    raise ValueError(f"{self.label}: row names must be unique letters, digits or _ ({r['name']!r})")
                names.add(r["name"])
            if "query" in r and not r["query"] and "category" not in r:
                raise ValueError(f"{self.label}: every row needs a search text")
            if "url" in r and not re.match(r"^https://[^\s]+$", r["url"]):
                raise ValueError(f"{self.label}: addresses must start with https:// ({r['url'][:60]})")
        return rows


# ---------------------------------------------------------------- starting searches for a new profile
TERMS = {"ai_ml": ["AI Engineer", "Machine Learning Engineer", "LLM Engineer"],
         "backend": ["Backend Engineer", "Software Engineer"],
         "data": ["Data Engineer", "Analytics Engineer"]}


def searches(profile, per_focus=2):
    """[(name, query, country name)] for the profile's focus areas in its home and markets."""
    from ..lexicon import places
    out = []
    for code in dict.fromkeys([profile.home_country, *profile.markets.relocate]):
        if code:
            for fid in profile.roles.focus:
                for i, q in enumerate(TERMS.get(fid, [])[:per_focus]):
                    out.append((f"{code.lower()}_{fid}{i + 1}", q, places.name_of(code)))
    return out
