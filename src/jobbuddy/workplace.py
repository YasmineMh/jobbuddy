"""Where and how a job is done, and whether the person can do it from where they live.

One reading of the advert, used by both the geography gate and the labels the dashboard
filters on, so the two can never disagree about what a posting says.

    work_mode   remote / hybrid / onsite / unknown
    places      countries named in the location (or the title, when the location names none)
    scope       for remote roles, where you may work from: 'worldwide', a region ('europe',
                'eu', 'eea'), country codes, or 'unspecified'
    visa        offered / none / local_only / clearance / unstated / unknown (no description)
    access      relative to the profile:
                    home              the job is in your home country, no move
                    remote_ok         remote, and open to where you live
                    remote_check      remote, but the advert never says from where
                    relocate_sponsor  a move, and the advert offers sponsorship / relocation
                    relocate_unclear  a move, sponsorship not mentioned either way
                    blocked           a move, and it says no sponsorship / must already be local
                    elsewhere         none of the above: outside your markets
"""
import re
from dataclasses import dataclass, field

from .lexicon import places
from .lexicon import roles as roles_lx
from .lexicon import workplace as wx
from .text import nfc, snippet

ACCESS = ("home", "remote_ok", "remote_check", "relocate_sponsor", "relocate_unclear", "blocked", "elsewhere")
HEAD = 4000      # how much of the advert the arrangement is read from


@dataclass
class Reading:
    work_mode: str = "unknown"
    places: list = field(default_factory=list)
    regions: list = field(default_factory=list)    # region words in the location ("EMEA")
    scope: list = field(default_factory=list)      # remote only
    visa: str = "unknown"
    note: str = ""

    @property
    def remote(self):
        return self.work_mode == "remote"


def _scope_of(words) -> list:
    words = words or ""
    regions = places.regions_in(words)
    if "worldwide" in regions:
        return ["worldwide"]
    return [*regions, *places.countries_in(words)]


_NOT_A_PLACE = re.compile(r"\b(hybrid|flexible|full[- ]time|part[- ]time|contract|office|first|only|friendly|"
                          r"possible|optional|ok|work|from|home|or|and|on-?site|any|location|position)\b", re.I)


def _placelike(words):
    """Is what's left of a remote location a place name we don't know, rather than filler?"""
    return bool(re.search(r"[A-Za-zÀ-ÿ]{3,}", _NOT_A_PLACE.sub(" ", words)))


def read(title, location, desc) -> Reading:
    title, loc, desc = nfc(title), nfc(location), nfc(desc)
    head = desc[:HEAD]
    r = Reading(places=places.countries_in(loc) or places.countries_in(title), regions=places.regions_in(loc))

    # ---- work mode. A concrete location needs an explicit declaration; a remote or empty one
    # accepts the looser arrangement wording. An office obligation vetoes any remote claim.
    loc_remote_like = (not loc.strip()) or bool(wx.LOCATION_REMOTE_LIKE.search(loc))
    haystack = f"{loc} {title}"
    pattern = wx.REMOTE_ARRANGEMENT if loc_remote_like else wx.STRICT_REMOTE
    declared = bool(pattern.search(haystack) or pattern.search(head))
    office = bool(wx.OFFICE_BOUND.search(desc))
    # A whole-company remote offer ("Fully remote team - choose where you live") often sits in
    # the perks at the end of a long advert: read all of it when the location doesn't contradict.
    global_offer = loc_remote_like and bool(wx.GLOBAL_REMOTE.search(desc))
    if (declared or global_offer) and not office:
        r.work_mode = "remote"
    elif wx.HYBRID.search(f"{loc} {head}") or office:
        r.work_mode = "hybrid"
    elif wx.ONSITE.search(f"{loc} {head}") or desc or (loc and not loc_remote_like):
        r.work_mode = "onsite"        # a concrete city and no remote wording: assume the office

    # ---- remote scope: the location field first, then the advert narrows or widens it.
    if r.remote:
        rest = wx.LOCATION_REMOTE.sub(" ", loc).strip(" ,-—–()/;:")
        if rest:
            r.scope = _scope_of(rest) or (["elsewhere"] if _placelike(rest) else [])  # "Remote — Thailand"
            r.note = f"location: {loc}"
        elif places.regions_in(loc):
            r.scope = _scope_of(loc)
        elif places.regions_in(title):
            r.scope = _scope_of(title)              # "Senior Software Engineer LATAM"
        m = wx.FENCE.search(head)
        if m:
            words = next((g for g in m.groups() if g), m.group(0))
            fenced = _scope_of(words)
            if fenced:
                r.scope, r.note = fenced, snippet(head, m, 70)
        if not r.scope and not m and (wx.GLOBAL_REMOTE.search(head) or global_offer):
            r.scope = ["worldwide"]

    # ---- visa
    if desc:
        no_sp, yes_sp = wx.sponsorship_signals(desc)
        clr = roles_lx.CLEARANCE.search(desc)
        if clr:
            r.visa, r.note = "clearance", r.note or snippet(desc, clr, 70)
        elif no_sp and not yes_sp:
            r.visa = "local_only" if wx.LOCAL_ONLY.search(no_sp.group(0)) else "none"
            r.note = r.note or snippet(desc, no_sp, 70)
        elif yes_sp and not yes_sp.group(0).lower().startswith("work from anywhere"):
            r.visa, r.note = "offered", r.note or snippet(desc, yes_sp, 70)
        else:
            r.visa = "unstated"
    r.note = r.note[:300]
    return r


def covers(scope, country) -> bool:
    """Does a remote scope include this country?"""
    return any(s == country or places.in_region(country, s) for s in scope)


def access(reading: Reading, profile) -> str:
    home = profile.home_country
    markets = {home, *profile.markets.relocate} - {""}
    if reading.remote:
        if not reading.scope:
            if not reading.places or set(reading.places) & markets:
                return "remote_check"
        elif home and covers(reading.scope, home):
            return "remote_ok"
    if home and home in reading.places:
        return "home"
    where = set(reading.places)
    if reading.remote:
        where |= {s for s in reading.scope if s in places.BY_CODE}    # "remote within Germany"
    if not where & markets:
        # "Europe" / "EMEA" as the whole location: somewhere in a region that includes home.
        if not where and home and reading.regions and covers(reading.regions, home):
            return "relocate_unclear"
        return "elsewhere"
    if reading.visa == "offered":
        return "relocate_sponsor"
    if reading.visa in ("none", "local_only", "clearance"):
        return "blocked"
    return "relocate_unclear"


def labels(profile) -> dict:
    """ACCESS ids as short labels, naming the home country."""
    home = places.name_of(profile.home_country) if profile.home_country else "your country"
    return {"home": f"In {home}", "remote_ok": f"Remote from {home}", "remote_check": "Remote · region unclear",
            "relocate_sponsor": "Move · sponsorship offered", "relocate_unclear": "Move · visa not mentioned",
            "blocked": "Move · no sponsorship", "elsewhere": "Outside your markets"}
