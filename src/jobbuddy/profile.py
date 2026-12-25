"""The person Job Buddy searches for. Every personal fact the rules use is a field here.

A profile is plain JSON, kept in the local database (Setup page) or a file you point at with
`jobbuddy profile load`. It is never part of the code or the repository.

Values are validated against the lexicons, so a typo ("python3", "UK " or "defense") is an
error at save time rather than a rule that silently never fires.
"""
import json
from dataclasses import asdict, dataclass, field, fields

from .lexicon import focus as focus_lx
from .lexicon import languages as lang_lx
from .lexicon import places, roles, skills, stacks, values


class ProfileError(ValueError):
    """A profile field is invalid. `field` names it (dotted path)."""

    def __init__(self, field_name, message):
        super().__init__(f"{field_name}: {message}")
        self.field = field_name


@dataclass
class Languages:
    read: list = field(default_factory=lambda: ["en"])      # can read an advert written in it
    work: list = field(default_factory=lambda: ["en"])      # can work in it (required languages)


@dataclass
class Markets:
    # Countries you would work in on site, in order of preference. Your home country is implied.
    relocate: list = field(default_factory=list)
    # Ranking weight per country (0-50). Countries not listed get 0; remote roles get `remote`.
    weights: dict = field(default_factory=dict)
    remote: int = 20
    # Will you take a remote role whose permitted region is not stated? Shown as "scope unclear".
    remote_unclear: bool = True


@dataclass
class Roles:
    focus: list = field(default_factory=lambda: ["backend"])
    # The advert must show content from this focus area unless its title already says so.
    require_focus_content: str = ""
    exclude_junior: bool = True
    exclude_management: bool = True
    exclude_title_words: list = field(default_factory=list)
    phd: bool = False                     # True: you hold a PhD, so "PhD required" is fine


@dataclass
class Stack:
    primary: list = field(default_factory=lambda: ["python"])
    avoid: list = field(default_factory=list)


@dataclass
class Profile:
    version: int = 1
    display_name: str = ""
    home_country: str = ""
    citizenships: list = field(default_factory=list)
    current_employer: str = ""
    hidden_employers: list = field(default_factory=list)
    languages: Languages = field(default_factory=Languages)
    markets: Markets = field(default_factory=Markets)
    roles: Roles = field(default_factory=Roles)
    stack: Stack = field(default_factory=Stack)
    values_flags: list = field(default_factory=list)
    skills: list = field(default_factory=list)        # skill ids you have (lexicon/skills.py)
    interests: list = field(default_factory=list)     # words that make a posting rank higher
    disinterests: list = field(default_factory=list)  # words that make it rank lower
    blocked_sites: list = field(default_factory=list) # job sites whose links you don't want
    about: str = ""                       # your background in your own words; read by the AI judge only
    reapply_after_days: int = 182
    history_file: str = ""                # spreadsheet of past applications, read in place

    # ---- derived
    @property
    def employers_to_hide(self):
        names = [self.current_employer, *self.hidden_employers]
        return [n for n in names if n]

    def to_dict(self):
        return asdict(self)

    def to_json(self):
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ProfileError("profile", "must be an object")
        p = _build(cls, data, "")
        p.validate()
        return p

    @classmethod
    def from_json(cls, text):
        try:
            return cls.from_dict(json.loads(text))
        except json.JSONDecodeError as e:
            raise ProfileError("profile", f"not valid JSON ({e.msg}, line {e.lineno})") from None

    # ---- validation
    def validate(self):
        country = lambda v: isinstance(v, str) and v in places.BY_CODE  # noqa: E731
        if self.home_country and not country(self.home_country):
            raise ProfileError("home_country", f"unknown country code {self.home_country!r}")
        _each("citizenships", self.citizenships, country, "country code")
        _each("markets.relocate", self.markets.relocate, country, "country code")
        for k, v in self.markets.weights.items():
            if not (country(k) or k == "REMOTE"):
                raise ProfileError("markets.weights", f"unknown country code {k!r}")
            if not isinstance(v, int) or not 0 <= v <= 50:
                raise ProfileError("markets.weights", f"{k}: weight must be a whole number 0-50")
        if not isinstance(self.markets.remote, int) or not 0 <= self.markets.remote <= 50:
            raise ProfileError("markets.remote", "must be a whole number 0-50")
        known_lang = lambda v: v in lang_lx.NAMES  # noqa: E731
        _each("languages.read", self.languages.read, known_lang, "language code")
        _each("languages.work", self.languages.work, known_lang, "language code")
        if not self.languages.read:
            raise ProfileError("languages.read", "name at least one language you read")
        _each("roles.focus", self.roles.focus, lambda v: v in focus_lx.FOCUS, "focus area")
        if not self.roles.focus:
            raise ProfileError("roles.focus", "choose at least one focus area")
        rfc = self.roles.require_focus_content
        if rfc and rfc not in self.roles.focus:
            raise ProfileError("roles.require_focus_content", "must be one of your focus areas, or empty")
        _each("roles.exclude_title_words", self.roles.exclude_title_words,
              lambda v: v in roles.TITLE_WORDS, "title word")
        _each("stack.primary", self.stack.primary, lambda v: v in stacks.STACKS, "stack")
        _each("stack.avoid", self.stack.avoid, lambda v: v in stacks.STACKS, "stack")
        both = set(self.stack.primary) & set(self.stack.avoid)
        if both:
            raise ProfileError("stack.avoid", f"{sorted(both)} is also a primary stack")
        _each("values_flags", self.values_flags, lambda v: v in values.CATEGORIES, "values category")
        _each("skills", self.skills, lambda v: v in skills.LABEL, "skill")
        for name in ("interests", "disinterests", "blocked_sites"):
            _each(name, getattr(self, name), lambda v: isinstance(v, str) and 2 <= len(v.strip()) <= 80,
                  "entry (2-80 characters each)")
        if len(self.about) > 40000:
            raise ProfileError("about", "too long (40,000 characters at most)")
        for name in ("display_name", "current_employer", "history_file"):
            if len(getattr(self, name)) > 300:
                raise ProfileError(name, "too long")
        _each("hidden_employers", self.hidden_employers, lambda v: isinstance(v, str) and 0 < len(v) <= 200,
              "company name")
        if not isinstance(self.reapply_after_days, int) or not 0 <= self.reapply_after_days <= 3650:
            raise ProfileError("reapply_after_days", "must be 0-3650")
        return self


def _each(name, items, ok, what):
    if not isinstance(items, list):
        raise ProfileError(name, "must be a list")
    for v in items:
        if not ok(v):
            raise ProfileError(name, f"unknown {what} {v!r}")
    if len(set(map(str, items))) != len(items):
        raise ProfileError(name, "has duplicates")


def _build(cls, data, prefix):
    known = {f.name: f for f in fields(cls)}
    unknown = set(data) - set(known)
    if unknown:
        raise ProfileError(prefix + sorted(unknown)[0], "unknown field")
    kwargs = {}
    for name, value in data.items():
        f = known[name]
        sub = _NESTED.get(f.name) if cls is Profile else None
        if sub:
            if not isinstance(value, dict):
                raise ProfileError(prefix + name, "must be an object")
            kwargs[name] = _build(sub, value, f"{prefix}{name}.")
        else:
            default = f.default_factory() if callable(f.default_factory) else f.default  # type: ignore[misc]
            if not _same_kind(default, value):
                raise ProfileError(prefix + name, f"expected {type(default).__name__}")
            kwargs[name] = value
    return cls(**kwargs)


def _same_kind(default, value):
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, int):
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, type(default))


_NESTED = {"languages": Languages, "markets": Markets, "roles": Roles, "stack": Stack}

# Shipped as the starting point on the Setup page. Deliberately not anyone in particular.
EXAMPLE = Profile(
    home_country="NL",
    languages=Languages(read=["en"], work=["en"]),
    markets=Markets(relocate=["NL", "DE"], weights={"NL": 40, "DE": 30}, remote=25),
    roles=Roles(focus=["backend"], exclude_title_words=["founding", "manager"]),
    stack=Stack(primary=["python"], avoid=["php", "dotnet"]),
    values_flags=["defence", "gambling"],
)
