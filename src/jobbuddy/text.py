"""Small text helpers shared by gates, classification and storage."""
import re
import unicodedata

_WS = re.compile(r"\s+")
_LEGAL = re.compile(r"\b(sa|sas|sasu|gmbh|ag|ltd|limited|bv|sl|slu|inc|llc|srl|spa|nv|plc|group|a\s?m\s?b\s?a)\b")


def nfc(s) -> str:
    """Normalise to NFC: a decomposed 'é' makes \\bdéveloppeur\\b fail silently."""
    return unicodedata.normalize("NFC", s or "")


def squash(s) -> str:
    return _WS.sub(" ", s or "").strip()


def snippet(text: str, m, pad: int = 80) -> str:
    """The match with some context either side, on one line."""
    return squash(text[max(0, m.start() - pad):m.end() + pad])


def company_key(name) -> str:
    """Collapse a company name to alphanumerics, so an ATS slug ('togetherai') matches the
    name a person typed ('Together AI') and legal suffixes don't split one employer in two."""
    c = (name or "").strip().lower()
    c = re.sub(r"[.,]", " ", c)
    c = _LEGAL.sub("", c)
    return re.sub(r"[^a-z0-9]", "", c)


def role_key(company, title) -> tuple:
    """Identity of a vacancy across URLs, country subdomains and city suffixes.

    Strips parentheticals, gender markers, work-mode words and known city names only. It does
    NOT cut at '-' or '/': that would collapse "AI/ML Engineer" to "ai", and merge one company's
    distinct "Senior AI Engineer - Patient Team" and "- Search" vacancies."""
    from .lexicon import places
    t = re.sub(r"\(.*?\)", " ", nfc(title).lower())
    t = re.sub(r"\b(f|m|x|d|h|w)\b|\b(fmd|mfd|hf|fh|mwd|wmd|fhx|mfx)\b", " ", t)
    t = re.sub(r"\b(remote|hybrid|onsite|on-site)\b", " ", t)
    t = places.strip_places(t)
    return company_key(company), re.sub(r"[^a-z0-9]", "", t)[:40]


_LANG_WORDS = {
    "de": r"und|der|die|das|mit|für|wir|sind|werden|erfahrung|kenntnisse|aufgaben",
    "es": r"que|para|con|los|las|una|del|por|experiencia|conocimientos|requisitos",
    "en": r"the|and|you|with|for|our|we|your|are|will|experience|team|role",
    "fr": r"et|le|la|les|des|pour|vous|nous|votre|dans|avec|expérience|équipe",
    "it": r"che|per|con|del|della|una|sono|esperienza|competenze",
    "nl": r"een|het|van|met|voor|jij|onze|ervaring|werken",
    "pt": r"não|você|são|uma|experiência|conhecimentos|trabalho|empresa|vaga",
}
_LANG_RX = {k: re.compile(rf"\b(?:{v})\b") for k, v in _LANG_WORDS.items()}
_SCRIPTS = {"cyrillic": ("Ѐ", "ӿ"), "greek": ("Ͱ", "Ͽ"),
            "arabic": ("؀", "ۿ"), "hebrew": ("֐", "׿"),
            "cjk": ("一", "鿿")}


def detect_language(text) -> str:
    """Best-effort language of a posting: an ISO code, a script name, or '?' when unsure.

    '?' is returned for short or mixed text: callers must treat it as readable, because the
    alternative is dropping postings on a guess."""
    t = (text or "")[:4000].lower()
    if len(t) < 120:
        return "?"
    letters = [c for c in t if c.isalpha()]
    if letters:
        for name, (lo, hi) in _SCRIPTS.items():
            if sum(1 for c in letters if lo <= c <= hi) / len(letters) > 0.2:
                return name
    counts = {k: len(rx.findall(t)) for k, rx in _LANG_RX.items()}
    best = max(counts, key=counts.get)
    # Portuguese and Spanish share most function words; only call it Portuguese on its own words.
    return best if counts[best] >= 5 else "?"
