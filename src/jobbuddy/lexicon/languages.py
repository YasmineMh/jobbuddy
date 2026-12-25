"""Spoken languages, and how an advert says one is required.

The rule built from this asks: does the advert require a language the profile does not work
in? Two traps it is built around, both of which shipped bad shortlists:
  * "English and Spanish" puts the proficiency word before *English*, so a naive
    "fluent -> Spanish" pattern misses it;
  * "German is a plus" must NOT count as a requirement.
"""
import re

# code -> the names an advert uses for it (English, the language itself, French, Spanish).
NAMES = {
    "en": r"english|anglais|ingl[ée]s|englisch",
    "fr": r"french|fran[çc]ais|franc[ée]s|franz[öo]sisch",
    "de": r"german|deutsch|allemand|alem[áa]n",
    "es": r"spanish|espa[ñn]ol|castellano|espagnol",
    "ca": r"catalan|catal[àa]n?",
    "it": r"italian|italiano|italien",
    "nl": r"dutch|nederlands|n[ée]erlandais",
    "pt": r"portuguese|portugu[êe]s|portugais",
    "tr": r"turkish|turkce|t[uü]rk[cç]e",
    "pl": r"polish|polski",
    "cs": r"czech",
    "hu": r"hungarian",
    "ro": r"romanian",
    "el": r"greek",
    "sv": r"swedish|svenska",
    "da": r"danish|dansk",
    "no": r"norwegian",
    "fi": r"finnish|suomi",
    "ar": r"arabic|arabe|[áa]rabe",
    "ja": r"japanese",
    "zh": r"chinese|mandarin",
}
LABEL = {"en": "English", "fr": "French", "de": "German", "es": "Spanish", "ca": "Catalan",
         "it": "Italian", "nl": "Dutch", "pt": "Portuguese", "tr": "Turkish", "pl": "Polish",
         "cs": "Czech", "hu": "Hungarian", "ro": "Romanian", "el": "Greek", "sv": "Swedish",
         "da": "Danish", "no": "Norwegian", "fi": "Finnish", "ar": "Arabic", "ja": "Japanese",
         "zh": "Chinese"}
# detect_language() results that are scripts rather than languages.
SCRIPTS = {"cyrillic": "a Cyrillic-script language", "greek": "Greek", "arabic": "Arabic",
           "hebrew": "Hebrew", "cjk": "Chinese/Japanese"}
# Script -> language codes written in it, to decide whether a reader can read that script.
SCRIPT_LANGS = {"greek": {"el"}, "arabic": {"ar"}, "cjk": {"zh", "ja"}, "cyrillic": set(), "hebrew": set()}

_LEVEL = (r"fluen\w*|nativ\w*|proficien\w*|professional working|business[\s\-]level|advanced|c1|c2|b2|"
          r"verhandlungssicher|fließend|excellent|good|strong")
_NEED = (r"required|mandatory|erforderlich|voraussetzung|imprescindible|obligatorio|obligatoire|"
         r"fluen\w*|nativ\w*|c1|c2|b2|is a must|must have")
_JOIN = r"(?:and|&|\+|und|et|y|e)"
# Extra fixed phrases meaning "this language is required", per language.
_PHRASES = {"de": r"deutschkenntnisse", "es": r"nivel alto de espa[ñn]ol"}

OPTIONAL = re.compile(r"\b(is|are)\s+(?:a\s+)?(?:\w+\s+){0,2}(plus|bonus|advantage|asset)\b|"
                      r"nice[- ]to[- ]have|advantageous|an advantage|preferred|desirable|"
                      r"would be great|ideally|optional|beneficial|not required|not mandatory", re.I)


def required_pattern(work):
    """A regex matching an advert that requires a language outside `work` (codes), or None."""
    other = [NAMES[c] for c in NAMES if c not in work]
    if not other:
        return None
    mine = [NAMES[c] for c in work if c in NAMES] or [NAMES["en"]]
    o, m = "|".join(other), "|".join(mine)
    parts = [
        rf"(?:{_LEVEL})[^.\n]{{0,60}}\b(?:{o})\b",
        rf"\b(?:{o})\b[^.\n]{{0,40}}(?:{_NEED})",
        rf"\b(?:{m})\s*{_JOIN}\s*(?:{o})\b",
        rf"\b(?:{o})\s*{_JOIN}\s*(?:{m})\b",
    ]
    parts += [p for c, p in _PHRASES.items() if c not in work]
    return re.compile("|".join(parts), re.I)


def either_pattern(work):
    """"English or German": a choice that includes a language the profile works in."""
    other = [NAMES[c] for c in NAMES if c not in work]
    mine = [NAMES[c] for c in work if c in NAMES]
    if not other or not mine:
        return None
    o, m = "|".join(other), "|".join(mine)
    return re.compile(rf"\b(?:{m})\s*(?:or|/|ou)\s*(?:{o})\b|\b(?:{o})\s*(?:or|/|ou)\s*(?:{m})\b", re.I)


def name_in(text, codes):
    """The first language among `codes` named in text, as a label."""
    for c in codes:
        if re.search(rf"\b(?:{NAMES[c]})\b", text or "", re.I):
            return LABEL[c]
    return ""
