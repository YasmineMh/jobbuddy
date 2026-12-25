"""How adverts describe where and how the work happens, and whether a visa is on offer.

"remote" alone usually means "remote within country X", so these patterns separate a remote
WORK ARRANGEMENT from the bare word, and an explicit office obligation vetoes any remote claim.
"""
import re

# A remote work arrangement (not the mere word). Read with a location that is itself remote/empty.
REMOTE_ARRANGEMENT = re.compile(
    r"fully remote|100 ?% ?remote|remote[- ]first|work from anywhere|from anywhere in the world|"
    r"remote\s*[(,:–—-]|\bremote\s*$|remote (?:position|role|job|opportunity|contract)|"
    r"this (?:role|position|job) is (?:fully )?remote|fully distributed|"
    r"remote (?:within |in |across )?(?:europe|emea|the eu|worldwide|globally)|"
    r"télétravail (?:total|complet)|100 ?% ?télétravail", re.I)
# An explicit declaration, required when the location names a concrete place: a perks-list
# "work from anywhere" on a Warsaw office role is not a remote job.
STRICT_REMOTE = re.compile(
    r"fully remote|100 ?% ?remote|remote[- ]first|fully distributed|"
    r"this (?:role|position|job) is (?:fully )?remote|remote (?:position|role|job)\b|"
    r"work arrangement\s*:?\s*remote|télétravail (?:total|complet)", re.I)
OFFICE_BOUND = re.compile(
    r"work arrangement\s*:?\s*(?:hybrid|on-?site)|hybrid work(?:ing)? (?:model|arrangement|policy|setup)|"
    r"visit the local office|\d+\s*days?\s*(?:per week |a week |/week )?(?:in|at|from) the office|"
    r"in[- ]office \d+|on-?site presence (?:is )?(?:required|expected)|"
    r"based (?:in|at) (?:our|the) office|"
    r"anywhere in (?:eastern|western|central|southern|northern) europe", re.I)
GLOBAL_REMOTE = re.compile(
    r"work from anywhere|from anywhere in the world|anywhere in the world|"
    r"remote[\s,\-]*(?:worldwide|globally|global)|globally (?:remote|distributed)|"
    r"fully (?:remote|distributed) (?:company|team|organi[sz]ation)|"
    r"hire (?:globally|anywhere|from anywhere)|employer of record|\beor\b|"
    r"any time ?zone|all time ?zones|timezone[\s-]*agnostic|location[\s-]*independent|"
    r"no location requirement|candidates? from any country", re.I)
# "remote (within|in|from) X", "must live in X", "X-based only", "work from anywhere in the EU".
FENCE = re.compile(
    r"remote(?:ly)? (?:within|in|from|across|anywhere in) (?:the )?([A-Za-zÀ-ÿ ,/&]{2,60}?)(?:[.;)\n]| only|$)|"
    r"must (?:be |reside |live |currently )?(?:be )?(?:based|located|residing|resident|living)? ?in "
    r"(?:the )?([A-Za-zÀ-ÿ ]{2,40}?)(?:[.,;)\n]| to | and |$)|"
    r"([A-Za-z]{2,30})[\s-]based (?:candidates )?only|"
    r"(?:work|working|live|based) from anywhere in (?:the )?([A-Za-zÀ-ÿ ]{2,30}?)(?:[.,;)\n]|$)|"
    r"authori[sz]ed to work in the (us|uk|eu)\b|"
    r"remote\b[^.\n]{0,30}\banywhere in (?:the )?([A-Za-zÀ-ÿ ]{2,30}?)(?:[.,;)\n]|$)", re.I)
LOCATION_REMOTE = re.compile(r"\bremote\b|anywhere|worldwide|t[ée]l[ée]travail", re.I)
LOCATION_REMOTE_LIKE = re.compile(r"remote|anywhere|worldwide|global|emea|europe[- ]wide", re.I)
HYBRID = re.compile(r"\bhybrid\b|\bhybride\b|h[ií]brido|t[ée]l[ée]travail partiel|"
                    r"\d\s*(?:days?|jours?)\s*(?:per week |a week |/week |par semaine )?"
                    r"(?:in|at|from|au|sur) (?:the |le )?(?:office|bureau|site)|"
                    r"(?:office|on-?site) \d\s*days?|flex(?:ible)? (?:office|work(?:ing)? model)", re.I)
ONSITE = re.compile(r"\bon-?site\b|\bsur site\b|\bpresencial\b|office[- ]based|in[- ]office|"
                    r"in (?:our|the) office (?:in|at)|100 ?% (?:on-?site|office|pr[ée]sentiel)|pr[ée]sentiel", re.I)

NO_SPONSOR = re.compile(
    r"no visa sponsorship|not (?:able|be able) to sponsor|cannot sponsor|"
    r"can(?:not|'t) (?:offer|provide|extend) (?:visa |work )?sponsorship|"
    r"do(?:es)? not (?:offer |provide |extend )?(?:visa |work )?sponsor|"
    r"(?:are |is |am )?un(?:able|available) to (?:offer |provide |extend )?(?:visa |work )?sponsor|"
    r"not (?:in a position|able) to (?:offer |provide )?(?:visa |work )?sponsor|"
    r"without (?:visa )?sponsorship|no sponsorship|sponsorship is not|we (?:do|does) not sponsor|"
    r"must (?:already )?(?:have|hold|possess)[^.\n]{0,70}(?:right to work|work (?:permit|authorization|authorisation|visa))|"
    r"(?:valid|existing|current)\s+(?:eu |spanish |uk |us )?(?:work (?:permit|authori[sz]ation|visa)|right to work)|"
    r"must be (?:currently )?(?:based|located|residing|resident|living) in|"
    r"doit (?:r[ée]sider|habiter|[êe]tre domicili[ée]e?)|r[ée]sider (?:[àa]|dans|en) |"
    r"r[ée]sidence (?:obligatoire|requise)|debe residir|residir en |"
    r"already (?:based|located|residing|living) in|candidates must (?:already )?be (?:based|located)|"
    r"local candidates only|legally (?:authori[sz]ed|entitled) to work|eligib(?:le|ility) to work in|"
    r"permiso de trabajo|arbeitserlaubnis|habilitation|authori[sz]ed to work in|authori[sz]ation to work in|"
    r"requirements added by the job poster", re.I)
YES_SPONSOR = re.compile(
    r"visa sponsorship|we sponsor|can sponsor|sponsorship (?:is )?available|will sponsor|"
    r"relocation (?:package|support|assistance|allowance|bonus)|help(?: you)? (?:with )?(?:the )?relocat|"
    r"blue card|international (?:candidates|applicants)[^.\n]{0,30}welcome|visa support|"
    r"employment visa|work from anywhere", re.I)
LOCAL_ONLY = re.compile(r"must (?:already )?(?:have|hold|possess)|valid|existing|current|based|located|resid|"
                        r"living|local candidates|legally|eligib|authori[sz]|permiso|arbeitserlaubnis|"
                        r"requirements added by the job poster", re.I)
_NEGATED_BEFORE = re.compile(r"\b(?:no|not|without|nor|unable to|cannot|can't|don't|doesn't)\b[^.\n]{0,25}$", re.I)


def sponsorship_signals(desc):
    """(no_match, yes_match). A "yes" phrase inside a "no" sentence does not count: "We do not
    offer visa sponsorship" contains "visa sponsorship" and must not read as sponsorship offered."""
    desc = desc or ""
    negated = [(m.start(), m.end()) for m in NO_SPONSOR.finditer(desc)]
    no = NO_SPONSOR.search(desc)
    yes = next((m for m in YES_SPONSOR.finditer(desc)
                if not any(a <= m.start() < b or a < m.end() <= b for a, b in negated)
                and not _NEGATED_BEFORE.search(desc[max(0, m.start() - 40):m.start()])), None)
    return no, yes


# ---- who posted it: the end employer, an IT-services firm, or a recruiter
RECRUITER_BODY = re.compile(
    r"\bour client\b|\bmy client\b|\bthe client is\b|on behalf of (?:our|a|one of)|"
    r"we are (?:recruiting|hiring) for|recruiting for (?:our|a) client|"
    r"(?:is|are) partnered (?:exclusively )?with|we're working with|we are working with a|"
    r"our customer is looking|client is looking for|"
    r"compan(?:y|ies):\s*confidential|client:\s*confidential|confidential (?:client|compan)", re.I)
RECRUITER_NAME = re.compile(
    r"recruit\w*|\btalent\b|staffing|resourcing|headhunt|\binterim\b|manpower|personalberatung|"
    r"lancesoft|randstad|hays|adecco|michael page|robert walters|expectra|experis", re.I)
# Only where the firm says its work happens AT clients: bare "our clients" is said by nearly
# every B2B product company.
CONSULTANCY_BODY = re.compile(
    r"\bESN\b|entreprise de services du num[ée]rique|soci[ée]t[ée] de (?:conseil|services)|"
    r"cabinet de conseil|chez nos clients|aupr[èe]s de nos clients|pour le compte de nos clients|"
    r"mission chez|en r[ée]gie\b|acteur (?:majeur|incontournable)[^.\n]{0,40}\bIT\b|"
    r"consulting (?:company|firm|group|services)|consultancy|IT outsourcing|outstaffing|"
    r"staff augmentation|software (?:factory|house)|nearshore|delivery cent(?:er|re)|"
    r"custom software (?:application )?development|distributed (?:professional )?teams|"
    r"client (?:projects|engagements|assignments)|body ?shop|"
    r"(?:onsite|on-site)[^.\n]{0,40}client|working directly with client|"
    r"client (?:site|stakeholders|business)\b|client-facing delivery|"
    r"we (?:help|support|accompany) (?:our )?clients (?:to |in |deliver|build|with)", re.I)
CONSULTANCY_NAME = re.compile(
    r"consult\w*|\bESN\b|software factory|software house|outsourc\w*|nearshore|"
    r"IT services|tech services|digital services|management services|"
    r"tech(?:nology)? solutions|business solutions|IT solutions", re.I)
PRODUCT_BODY = re.compile(
    r"join (?:the|our) [\w &/-]{2,40} team at |our (?:own )?(?:product|platform|app|codebase)\b|"
    r"our (?:users|customers) (?:use|rely|love)|we(?:'re| are) building (?:a|an|the|our)", re.I)
INDUSTRY_RECRUITER = re.compile(r"staffing|recruit\w*|employment agency|human resources services", re.I)
INDUSTRY_CONSULTANCY = re.compile(
    r"IT services and IT consulting|information technology (?:&|and) services|"
    r"business consulting and services|management consulting|outsourcing|"
    r"professional services|engineering services", re.I)
