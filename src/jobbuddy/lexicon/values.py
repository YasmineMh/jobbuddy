"""Values categories a profile can exclude or flag: what an employer does, not the job itself.

Each category reads two things: the company NAME (a list of known employers) and what the
advert says the company does (a body pattern). Postings matching a category are never silently
dropped: they are stored as 'flagged' with the category as a tag and the sentence that matched,
so the person can review them. A match states only what the posting or the name list says.

Body patterns are deliberately narrow: "gaming" alone means video games and "betting on X" is a
common metaphor, so both need gambling context before they count.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    id: str
    label: str
    reason: str
    companies: str = ""
    body: str = ""
    body_matches_company: bool = False   # also read the body pattern against the company name


CATEGORIES = {
    "defence": Category(
        "defence", "Defence / military", "defence or military named in the posting or the employer list",
        # Includes dual-use groups whose defence work is one of several served industries.
        companies=r"helsing|anduril|elbit|thales|safran|rheinmetall|lockheed|raytheon|northrop|"
                  r"general dynamics|bae systems|mbda|hensoldt|destinus|harmattan|skydio|tytan|"
                  r"quantum systems|shield ai|adasi|airbus\s*defen|naval group|knds|saab|kongsberg|"
                  r"rocket science|orcrist|datacept|novaspace|kharon|milrem|tekever|"
                  r"reflex aerospace|centre lasers intenses|\bcelia\b|air liquide|"
                  r"\beviden\b|\batos\b|\bprophesee\b|\bexail\b|\bcs group\b|sopra steria|\baccenture defen|"
                  r"\bviridien\b|\bsercel\b|\bcgg\b|\bifs\b|\bqinetiq\b|leonardo s\.?p\.?a|dassault|\bmtu aero|"
                  r"babcock international|serco|\bcae inc|ultra electronics",
        # Accented French forms matter: "Commissariat au Numérique de Défense".
        body=r"\b(d[eé]fen[cs]e|military|militaires?|armed forces|army|arm[eé]es?|"
             r"naval|navy|air force|arm[eé]e de l'air|weapons?|armes?|munitions?|"
             r"missile|warfare|combat systems?|tactical|nato|otan|"
             r"armament|armement|aerospace (?:and|&) defen)\b",
        body_matches_company=True),
    "gambling": Category(
        "gambling", "Gambling / betting", "gambling or betting named in the posting or the employer list",
        companies=r"betsson|bet365|flutter|entain|evolution gaming|leovegas|playtech|sportradar|"
                  r"betclic|winamax|unibet|pokerstars|aristocrat|betway|bwin|tipico|novomatic|lottomatica|"
                  r"novibet|stoiximan|kaizen gaming|superbet|betano|\b888\b|casumo|better collective|"
                  r"catena media|gambling\.com|oddschecker|leadstar|raketech|"
                  r"pragmatic play|relax gaming|yggdrasil|greentube|gaming1|betsafe",
        body=r"\bi-?gaming\b|\bgambling\b|\bsportsbook\b|\bcasino\b|\blottery\b|\bpoker\b|"
             r"\bbookmaker\b|\bwagering\b|\bbetting (?:platform|industry|operator|company|products?|sites?)\b|"
             r"\b(?:sports|online|live) betting\b"),
    "alcohol_tobacco": Category(
        "alcohol_tobacco", "Alcohol / tobacco", "alcohol or tobacco named in the posting or the employer list",
        companies=r"heineken|ab ?inbev|diageo|pernod ricard|carlsberg|philip morris|british american tobacco|"
                  r"k[öo]rber|hauni|garbuio|borgwaldt|imperial brands|japan tobacco|altria|"
                  r"swedish match|turning point brands|\bjti\b|\bbat\b|\bpmi\b|\bitg brands\b",
        body=r"\btobacco\b|\bcigarettes?\b|\be-?cigarettes?\b|\bvaping\b|\bnicotine\b|"
             r"\balcoholic beverages?\b|\bbrewery\b|\bdistillery\b|\bwinery\b"),
    "middle_east": Category(
        "middle_east", "Middle-East flag",
        "Israeli headquarters, office or R&D indicated; shown with its evidence for your own judgement",
        companies=r"\b(riskified|monday\.?com|wix|fiverr|lemonade|payoneer|similarweb|jfrog|"
                  r"cyberark|check ?point|radware|nice ltd|verint|amdocs|cellebrite|mobileye|"
                  r"innoviz|hailo|run:?ai|aidoc|gong|walkme|taboola|outbrain|ironsource|"
                  r"playtika|appsflyer|snyk|aqua security|orca security|wiz|armis|claroty|"
                  r"sentinelone|pagaya|melio|tipalti|rapyd|forter|yotpo|earnix|navan|teads|"
                  r"kaltura|augury|vast data|weka|granulate|lightricks|"
                  r"papaya global|transmit security|at-bay|coralogix|logz\.io|via transportation|"
                  r"checkmarx|automat-?it|cyberint|cato networks|deep instinct|torq|plarium|moon ?active|\bteva\b|"
                  r"silverfort|guardio|bright data|next insurance|hibob|gett|moon active|"
                  r"soluto|kaspi|verbit|descope|island|axonius|\bwand ai\b)\b",
        body=r"\b(israel|israeli|tel[\s\-]aviv|herzliya|ra'?anana|petah tikva|"
             r"haifa|be'?er sheva|jerusalem|netanya|rehovot)\b"),
}


def compiled(ids):
    out = {}
    for i in ids:
        c = CATEGORIES.get(i)
        if c:
            out[i] = (c, re.compile(f"(?:{c.companies})", re.I) if c.companies else None,
                      re.compile(c.body, re.I) if c.body else None)
    return out
