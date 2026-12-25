"""The shapes every rule shares."""
from dataclasses import dataclass, field
from functools import cached_property

from .. import workplace
from ..text import nfc


@dataclass
class Posting:
    """What the rules read. Text is normalised to NFC on construction."""
    url: str
    title: str
    company: str = ""
    location: str = ""
    description: str = ""
    industry: str = ""
    source: str = ""

    def __post_init__(self):
        self.title = nfc(self.title).replace("_", " ")      # "AI Engineer_Paris": \b needs a boundary
        self.company = nfc(self.company)
        self.location = nfc(self.location)
        self.description = nfc(self.description)
        self.industry = nfc(self.industry)


@dataclass
class Hit:
    rule: str          # rule id
    bucket: str        # the group shown in the dashboard ("junior", "language", ...)
    reason: str        # one human sentence
    evidence: str = "" # the text that decided it, when it came from the advert
    tag: str = ""      # values category, for flags


class Context:
    """One posting being judged: the posting, the profile, and readings computed once."""

    def __init__(self, posting: Posting, profile, compiled):
        self.posting = posting
        self.profile = profile
        self.c = compiled                       # patterns built from the profile (engine.compile)

    @property
    def title(self):
        return self.posting.title

    @property
    def desc(self):
        return self.posting.description

    @cached_property
    def reading(self):
        p = self.posting
        return workplace.read(p.title, p.location, p.description)

    @cached_property
    def features(self):
        from .features import compute
        return compute(self)


class Rule:
    """A rule returns a Hit when the posting fails it, else None.

    kind 'drop': the first one that fires decides the verdict (filtered) and the rest are skipped.
    kind 'flag': always evaluated; any hit makes an otherwise-matching posting 'flagged'.
    """
    id = ""
    bucket = ""
    kind = "drop"
    title_only = False         # can drop on the title alone, before the advert is fetched

    def __init__(self, profile, compiled):
        self.profile = profile
        self.c = compiled

    def enabled(self) -> bool:
        return True

    def check(self, ctx: Context):           # pragma: no cover - interface
        raise NotImplementedError

    def hit(self, reason, evidence="", tag=""):
        return Hit(self.id, self.bucket, reason, evidence, tag)


@dataclass
class Decision:
    verdict: str                              # match / filtered / flagged
    hits: list = field(default_factory=list)  # the deciding drop first, then flags
    features: dict = field(default_factory=dict)
    reading: object = None

    @property
    def reason(self):
        return self.hits[0] if self.hits else None

    @property
    def flags(self):
        return sorted({h.tag for h in self.hits if h.tag})
