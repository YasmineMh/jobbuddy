"""What a job title and its advert say about the role: discipline, seniority, management.

Patterns are multilingual on purpose (English, French, German, Spanish, Italian, Dutch,
Portuguese), because a title like "Ingénieur IA F/H" says as much as "AI Engineer".
Each one carries the reason it exists where that reason was a real miss.
"""
import re

# A posting must positively look like an engineering role. Negative filters alone are not
# enough: Ashby/Greenhouse feeds carry a company's whole vacancy list, so account executives,
# administrators and "product specialists" walk straight through them.
# "Member of Technical Staff" is a senior IC title at AI labs, and French ads often read
# "ÉTUDES ET DÉVELOPPEMENT PYTHON" with no role noun at all.
ENGINEERING = re.compile(
    r"\b(engineers?|engineering|developers?|d[ée]veloppeu(?:r|se)s?|ing[ée]nieure?s?|entwickler|entwicklung|"
    r"programmer|programmeur|scientist|architect|swe\b|sde\b|member of technical staff|"
    r"d[ée]veloppement|\bdev\b|ingenier[oa]s?|desarrollador(?:[ae]s?)?|programador(?:[ae]s?)?|sviluppator[ei]|"
    r"ingegnere|ontwikkelaar|engenheir[oa]|desenvolvedor[ae]?)\b|\w*entwickler\w*|\w*ingenieur\w*", re.I)

NON_ENGINEERING = re.compile(
    r"\b(account executive|sales|business development|customer success|systems administrator|"
    r"administrator|gtm\b|go-to-market|marketing|recruiter|talent|people ops|finance|legal counsel|"
    r"product specialist|support specialist|community|content|partnerships|operations manager|"
    r"quality (?:engineer|assurance|analyst)|\bqa\b|test (?:engineer|analyst)|sdet|automation tester|"
    r"(?:software |system )?verification engineer)\b", re.I)

# A role noun, without the extra nouns ENGINEERING accepts ("scientist", "architect").
ROLE_NOUN = re.compile(
    r"\b(engineers?|engineering|developers?|d[ée]veloppeu(?:r|se)s?|ing[ée]nieure?s?|entwickler|programmer|"
    r"programmeur|swe|sde|member of technical staff|d[ée]veloppement|dev\b|ingenier[oa]s?|"
    r"desarrollador(?:[ae]s?)?|sviluppator[ei]|ingegnere|ontwikkelaar|engenheir[oa]|desenvolvedor[ae]?)\b|"
    r"\w*entwickler\w*", re.I)

# "Associate <role>" and "Mid <role>" are a step below senior. Anchored to a role noun so
# "Associate Director" and the many companies with "Associates" in their name are untouched.
JUNIOR = re.compile(
    r"\b(junior|\bjr\b|intern|internship|graduate|university grad|\bgrad\b|new grad|"
    r"associate\s+(?:\w+\s+){0,2}?(?:engineer|developer|scientist|programmer)|"
    r"\bmedior\b|\bmiddle\s+(?:\w+\s+){0,2}?(?:engineer|developer)\b|"
    r"(?:engineer|developer|scientist)\b[^.\n]{0,16}?[-–,]\s*intermediate\b|"
    r"\bintermediate\s+(?:\w+\s+){0,2}?(?:engineer|developer)\b|"
    r"(?:engineer|developer)\b[^.\n]{0,20}?[-–,]\s*associate\b|"
    r"\bmid\s+(?:\w+\s+){0,2}?(?:engineer|developer)\b|"
    r"apprenti\w*|stage|stagiaire|working student|werkstudent|trainee|alternance|praktik|"
    r"entry[- ]level|co-?op)\b", re.I)

# Work-study programmes advertise as "NLP Engineer" and read like a senior vacancy until the body
# mentions tuition and a Master's. Anchored on decisive student phrasing, not the bare words
# "stage"/"alternance", which appear innocently in ordinary French ads.
STUDY_PROGRAMME = re.compile(
    r"work[\s-]?(?:&|and)?[\s-]?study|work-study|apprenticeship|dual study|duales studium|"
    r"combined with a master|tuition (?:covered|fees|waiver)|scholarship|"
    r"dans le cadre de (?:votre|ce|cette) (?:stage|alternance|apprentissage)|"
    r"[ée]tudiant\(?e?\)? en (?:derni[èe]re ann[ée]e|master|\d)|vous [êe]tes [ée]tudiant|"
    r"contrat d[e'] ?(?:alternance|apprentissage|professionnalisation)|\ben alternance\b", re.I)

MANAGEMENT = re.compile(
    r"\b(engineering manager|head of|vp |vice president|director|chief |cto\b|team lead|teamlead|"
    r"people manager|senior manager|solutions? architect|product manager|sales engineer|scrum|"
    r"practice leader|tech lead|recruiter|seo)\b", re.I)

SENIOR = re.compile(r"\b(senior|staff|principal|sr\.?|confirmé|experienced|expert)\b", re.I)

# Title words a profile may choose to exclude, by name. Keys are what the profile lists.
TITLE_WORDS = {
    "founding": r"founding|founder",
    "principal": r"principal",
    "lead": r"lead|leader",
    "manager": r"manager|managing|head of|director|vp\b|chief",
    "architect": r"architect",
    "consultant": r"consultant|consultante",
    "specialist": r"specialist",
    "scientist": r"scientist",
    "staff": r"staff",
}

PHD_TITLE = re.compile(r"\bph\.?\s?d\b", re.I)
PHD_OPTIONAL = re.compile(r"ph\.?\s?d[^.\n]{0,40}(?:is a plus|a plus|preferred|nice to have|optional|"
                          r"or equivalent|not required|welcome)", re.I)
PHD_REQUIRED = re.compile(r"\bphd (?:required|is required)|requires a phd|ph\.?d\.? required|\(phd\)", re.I)

# International organisations (OECD, NEA, EU institutions, ESA, NATO) recruit only nationals of
# member states: no employer can waive it. Proximity, not word order, for the French form
# ("ressortissantes d'un de ses pays Membres").
CITIZENSHIP_GATE = re.compile(
    r"nationals? of (?:the )?(?:\w+ ){0,3}member (?:countries|states)|"
    r"(?:nea|oecd|eu|european union|nato|esa) member (?:countries|states)[^.\n]{0,60}(?:only|eligible|apply)|"
    r"(?:applications?|candidates?|open|restricted|limited)[^.\n]{0,60}nationals? of[^.\n]{0,60}member|"
    r"must (?:be|hold)[^.\n]{0,40}(?:citizen(?:ship)? of|national of)[^.\n]{0,60}(?:member|eu|european union)|"
    r"only (?:eu|european union|uk|us) (?:citizens|nationals)|"
    r"ressortissant\w*[^.\n]{0,45}pays\s+[Mm]embres?|nationaux[^.\n]{0,30}pays\s+membres|"
    r"citoyens?[^.\n]{0,30}[ÉEe]tats\s+membres|nacionales[^.\n]{0,30}pa[íi]ses\s+miembros", re.I)

CLEARANCE = re.compile(r"security clearance|habilitation (?:secret|confidentiel|défense|defense)|"
                       r"\bhabilitable\b|\bsc clearance\b|\bdv clearance\b|nato secret", re.I)

# Missions are not a reject, but they give no work permit and no relocation: tagged.
FREELANCE = re.compile(
    r"\bfreelance\b|\bfreelancing\b|\bind[ée]pendant\b|\bportage salarial\b|\bauto-?entrepreneur\b|"
    r"\bTJM\b|\bprestataire\b|\bcontractor\b|\bb2b (?:contract|model|collaboration|basis)\b|\bc2c\b", re.I)
