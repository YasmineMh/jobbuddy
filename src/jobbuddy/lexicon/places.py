"""Countries, their main cities, and the regions they belong to.

A free-text location ("Paris, Île-de-France, France", "Remote - Canada, UK, USA") is matched
against this table. Add a country or a city here and every rule that reasons about places
(geography, remote scope, market weights) picks it up.

Regions: 'europe' is geographic Europe including the UK, Switzerland and the Nordics; 'eu' is
EU membership; 'eea' adds Norway, Iceland and Liechtenstein.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Country:
    code: str
    name: str
    regions: frozenset
    pattern: str            # names and cities, as a regex alternation (matched case-insensitively)


_E, _EU, _EEA = "europe", "eu", "eea"


def _c(code, name, regions, pattern):
    return Country(code, name, frozenset(regions), pattern)


COUNTRIES = (
    _c("FR", "France", {_E, _EU, _EEA},
       r"france|paris|lyon|toulouse|lille|nantes|bordeaux|rennes|grenoble|strasbourg|\bnice\b|marseille|"
       r"montpellier|sophia antipolis|sophia|valbonne|\baix\b|aix-en-provence|courbevoie|puteaux|"
       r"issy|boulogne|levallois|nanterre|saclay|île-de-france|ile-de-france"),
    _c("DE", "Germany", {_E, _EU, _EEA},
       r"germany|deutschland|berlin|munich|münchen|hamburg|frankfurt|cologne|köln|stuttgart|düsseldorf|"
       r"leipzig|nuremberg|nürnberg|karlsruhe|darmstadt|dresden|erlangen|heidelberg|freiburg|bavaria|hesse"),
    _c("CH", "Switzerland", {_E},
       r"switzerland|swiss|schweiz|suisse|zurich|zürich|lausanne|geneva|genève|\bzug\b|basel|\bbern\b"),
    _c("ES", "Spain", {_E, _EU, _EEA},
       r"spain|españa|espana|barcelona|madrid|valencia|m[aá]laga|sevilla|seville|bilbao|zaragoza|"
       r"catalonia|catalu[ñn]ya|san sebasti[aá]n|donostia|basque|pa[ií]s vasco|euskadi|vitoria|pamplona|"
       r"navarr[ae]|alicante|granada|murcia|palma|mallorca|las palmas|tenerife|canary|santander|oviedo|"
       r"asturias|gij[oó]n|a coru[ñn]a|vigo|galicia|valladolid|salamanca|andaluc[ií]a"),
    _c("PT", "Portugal", {_E, _EU, _EEA}, r"portugal|lisbon|lisboa|porto|braga|coimbra"),
    _c("NL", "Netherlands", {_E, _EU, _EEA},
       r"netherlands|holland|amsterdam|utrecht|rotterdam|eindhoven|the hague|den haag|delft|leiden"),
    _c("BE", "Belgium", {_E, _EU, _EEA}, r"belgium|brussels|bruxelles|antwerp|ghent|gent|leuven|mechelen|li[eè]ge"),
    _c("LU", "Luxembourg", {_E, _EU, _EEA}, r"luxembourg"),
    _c("IE", "Ireland", {_E, _EU, _EEA}, r"ireland|dublin|cork|galway|limerick"),
    _c("MT", "Malta", {_E, _EU, _EEA},
       r"malta|valletta|sliema|birkirkara|st\.? julian|gzira|msida|mosta|qormi|ta.? xbiex"),
    _c("UK", "United Kingdom", {_E},
       r"united kingdom|\buk\b|great britain|england|scotland|wales|london|manchester|edinburgh|bristol|"
       r"cambridge|oxford|leeds|glasgow|birmingham"),
    _c("IT", "Italy", {_E, _EU, _EEA}, r"italy|italia|milan|milano|rome|roma|turin|torino|bologna|naples|napoli"),
    _c("AT", "Austria", {_E, _EU, _EEA}, r"austria|österreich|vienna|wien|graz|salzburg|linz"),
    _c("GR", "Greece", {_E, _EU, _EEA}, r"greece|athens|thessaloniki|attiki"),
    _c("DK", "Denmark", {_E, _EU, _EEA}, r"denmark|copenhagen|aarhus|odense"),
    _c("SE", "Sweden", {_E, _EU, _EEA}, r"sweden|stockholm|gothenburg|göteborg|malmö|lund"),
    _c("NO", "Norway", {_E, _EEA}, r"norway|oslo|bergen|trondheim"),
    _c("FI", "Finland", {_E, _EU, _EEA}, r"finland|helsinki|espoo|tampere"),
    _c("IS", "Iceland", {_E, _EEA}, r"iceland|reykjav"),
    _c("PL", "Poland", {_E, _EU, _EEA}, r"poland|warsaw|warszawa|krak[oó]w|wroc[lł]aw|gda[nń]sk|pozna[nń]|lublin"),
    _c("CZ", "Czechia", {_E, _EU, _EEA}, r"czech|czechia|prague|praha|brno"),
    _c("HU", "Hungary", {_E, _EU, _EEA}, r"hungary|budapest"),
    _c("RO", "Romania", {_E, _EU, _EEA}, r"romania|bucharest|cluj|ia[sș]i"),
    _c("BG", "Bulgaria", {_E, _EU, _EEA}, r"bulgaria|sofia|plovdiv"),
    _c("EE", "Estonia", {_E, _EU, _EEA}, r"estonia|tallinn|tartu"),
    _c("LV", "Latvia", {_E, _EU, _EEA}, r"latvia|riga"),
    _c("LT", "Lithuania", {_E, _EU, _EEA}, r"lithuania|vilnius|kaunas"),
    _c("HR", "Croatia", {_E, _EU, _EEA}, r"croatia|zagreb|split"),
    _c("SI", "Slovenia", {_E, _EU, _EEA}, r"slovenia|ljubljana"),
    _c("SK", "Slovakia", {_E, _EU, _EEA}, r"slovakia|bratislava"),
    _c("CY", "Cyprus", {_E, _EU, _EEA}, r"cyprus|limassol|nicosia"),
    _c("RS", "Serbia", {_E}, r"serbia|belgrade|novi sad"),
    _c("UA", "Ukraine", {_E}, r"ukraine|kyiv|kiev|lviv|kharkiv"),
    _c("TR", "Turkey", set(), r"turkey|türkiye|istanbul|ankara|izmir"),
    _c("AM", "Armenia", set(), r"armenia|yerevan"),
    _c("IL", "Israel", set(), r"israel|tel[\s-]aviv|herzliya|haifa|jerusalem"),
    _c("US", "United States", set(),
       r"united states|(?-i:\bUS\b|\bU\.S)|\busa\b|\bu\.s\.a?\b|new york|san francisco|boston|seattle|austin|chicago|"
       r"los angeles|denver|atlanta|miami|washington,? d\.?c|bay area|palo alto|mountain view"),
    _c("CA", "Canada", set(), r"canada|toronto|montreal|montréal|vancouver|ottawa|calgary|waterloo"),
    _c("MX", "Mexico", set(), r"mexico|méxico|guadalajara|monterrey"),
    _c("BR", "Brazil", set(), r"brazil|brasil|são paulo|sao paulo|rio de janeiro"),
    _c("CO", "Colombia", set(), r"colombia|bogot[aá]|medell[ií]n"),
    _c("AR", "Argentina", set(), r"argentina|buenos aires"),
    _c("IN", "India", set(), r"india|bengaluru|bangalore|mumbai|delhi|hyderabad|pune|chennai|gurgaon|noida"),
    _c("PK", "Pakistan", set(), r"pakistan|karachi|lahore|islamabad"),
    _c("SG", "Singapore", set(), r"singapore"),
    _c("HK", "Hong Kong", set(), r"hong kong"),
    _c("JP", "Japan", set(), r"japan|tokyo|osaka"),
    _c("KR", "South Korea", set(), r"korea|seoul"),
    _c("CN", "China", set(), r"china|beijing|shanghai|shenzhen"),
    _c("AU", "Australia", set(), r"australia|sydney|melbourne|brisbane"),
    _c("AE", "United Arab Emirates", set(), r"united arab emirates|\buae\b|dubai|abu dhabi"),
    _c("SA", "Saudi Arabia", set(), r"saudi|riyadh|jeddah"),
    _c("QA", "Qatar", set(), r"qatar|doha"),
    _c("EG", "Egypt", set(), r"egypt|cairo"),
    _c("MA", "Morocco", set(), r"morocco|maroc|casablanca|rabat"),
    _c("TN", "Tunisia", set(), r"tunisia|tunisie|tunis\b|sfax|sousse"),
    _c("NG", "Nigeria", set(), r"nigeria|lagos|abuja"),
    _c("KE", "Kenya", set(), r"kenya|nairobi"),
    _c("ZA", "South Africa", set(), r"south africa|cape town|johannesburg"),
)
BY_CODE = {c.code: c for c in COUNTRIES}
_RX = [(c, re.compile(rf"(?:{c.pattern})", re.I)) for c in COUNTRIES]
_ALL = re.compile(r"\b(?:" + "|".join(f"(?:{c.pattern})" for c in COUNTRIES) + r")\b", re.I)

# Region words as they appear in ads, mapped to the region code they mean.
# Bare "EU" counts only in capitals: "Eu, Normandy, France" is a French town.
REGION_WORDS = (
    ("worldwide", re.compile(r"\b(global|globally|worldwide|anywhere|any country|any time ?zone)\b", re.I)),
    (_EU, re.compile(r"(?i:\beuropean union\b)|\bEU\b")),
    (_EEA, re.compile(r"\bEEA\b")),
    (_E, re.compile(r"\b(europe|european|emea|cet|cest|european time ?zones?)\b", re.I)),
    # Regions that contain none of the countries above marked 'europe': naming one fences a
    # remote role away from Europe. ("americas", "latam", "apac" are not in any Country.regions.)
    ("americas", re.compile(r"\b(americas|north america|latam|latin america|south america|us time ?zones?|"
                            r"est|pst|cst)\b", re.I)),
    ("apac", re.compile(r"\b(apac|asia|asia[- ]pacific|oceania)\b", re.I)),
    ("africa", re.compile(r"\b(africa|sub-saharan)\b", re.I)),
)


def countries_in(text) -> list:
    """Every country named in the text, in the order they first appear."""
    found = []
    for m in _ALL.finditer(text or ""):
        for c, rx in _RX:
            if rx.fullmatch(m.group(0)) and c.code not in found:
                found.append(c.code)
                break
    return found


def country_of(text) -> str:
    """The first country named in a location string, or ''."""
    got = countries_in(text)
    return got[0] if got else ""


def regions_in(text) -> list:
    return [code for code, rx in REGION_WORDS if rx.search(text or "")]


def in_region(country: str, region: str) -> bool:
    if region == "worldwide":
        return True
    c = BY_CODE.get(country)
    return bool(c and region in c.regions)


def name_of(code: str) -> str:
    c = BY_CODE.get(code)
    return c.name if c else {"REMOTE": "Remote", "": "Unknown"}.get(code, code)


def strip_places(text: str) -> str:
    return _ALL.sub(" ", text or "")
