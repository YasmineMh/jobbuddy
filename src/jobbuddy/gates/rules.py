"""The rules, in the order they run. Each reads only the posting, the profile and the patterns
compiled from it; each can be tested on its own (tests/test_gates.py).

Order matters only for which reason is shown: the first drop that fires is the verdict's reason.
Cheap title checks come first so most postings are settled before the advert is read.
"""
import re

from .. import workplace
from ..lexicon import focus as focus_lx
from ..lexicon import languages as lang_lx
from ..lexicon import places
from ..lexicon import roles as roles_lx
from ..text import detect_language, snippet
from .base import Rule


def _is_ai_title(title):
    return bool(roles_lx.ROLE_NOUN.search(title) and focus_lx.AI_TOKEN.search(title))


def core_title(ctx):
    """The title alone says the role is on-focus: no further content evidence needed."""
    c, t = ctx.c, ctx.title
    if c["ai_token_core"] and _is_ai_title(t):
        return True
    return bool(c["core_titles"] and c["core_titles"].search(t))


# ---------------------------------------------------------------- title
class Engineering(Rule):
    id, bucket = "engineering", "not_engineering"
    title_only = True

    def check(self, ctx):
        if not roles_lx.ENGINEERING.search(ctx.title):
            return self.hit("the title is not an engineering role")
        if roles_lx.NON_ENGINEERING.search(ctx.title):
            return self.hit("sales, admin, QA or go-to-market role")


class Junior(Rule):
    id, bucket = "junior", "junior"
    title_only = True

    def enabled(self):
        return self.profile.roles.exclude_junior

    def check(self, ctx):
        if roles_lx.JUNIOR.search(ctx.title):
            return self.hit("junior, graduate or internship role")
        for text in (ctx.title, ctx.desc):
            m = roles_lx.STUDY_PROGRAMME.search(text)
            if m:
                return self.hit("work-study or apprenticeship programme, not a regular vacancy",
                                snippet(text, m, 70))


class TitleWords(Rule):
    id, bucket = "title_words", "title_rejected"
    title_only = True

    def enabled(self):
        return bool(self.c["title_words_excluded"])

    def check(self, ctx):
        m = self.c["title_words_excluded"].search(ctx.title)
        if m:
            return self.hit(f"title contains “{m.group(0)}”, which your profile excludes")


class OnFocus(Rule):
    id, bucket = "on_focus", "title_not_target"
    title_only = True

    def check(self, ctx):
        c, t = self.c, ctx.title
        if c["titles"] and c["titles"].search(t):
            return None
        if roles_lx.ROLE_NOUN.search(t) and c["title_words"] and c["title_words"].search(t):
            return None
        return self.hit("the title is outside your focus areas")


class Management(Rule):
    id, bucket = "management", "management"
    title_only = True

    def enabled(self):
        return self.profile.roles.exclude_management

    def check(self, ctx):
        if roles_lx.MANAGEMENT.search(ctx.title):
            return self.hit("management or architect title")


class StackTitle(Rule):
    id, bucket = "stack_title", "stack"
    title_only = True

    def enabled(self):
        return bool(self.c["avoid"])

    def check(self, ctx):
        for s, strict, _soft, _body, _title, _role in self.c["avoid"]:
            m = strict and strict.search(ctx.title)
            if m:
                return self.hit(f"{s.label} role (“{m.group(0)}” in the title), which your profile avoids")


class StackRole(Rule):
    """The advert describes a role in an avoided stack (full-stack, hardware) though the title doesn't."""
    id, bucket = "stack_role", "stack"

    def enabled(self):
        return any(a[5] for a in self.c["avoid"])

    def check(self, ctx):
        t = ctx.title
        for s, _strict, _soft, _body, _title, role in self.c["avoid"]:
            if not role or _is_ai_title(t):
                continue
            if s.role_exempt == "@core" and (self.c["core_titles"] and self.c["core_titles"].search(t)):
                continue
            if s.role_exempt and s.role_exempt != "@core" and re.search(s.role_exempt, t, re.I):
                continue
            hits = role.findall(ctx.desc)
            if len(hits) >= s.role_min:
                m = role.search(ctx.desc)
                return self.hit(f"{s.label} role, as described in the advert", snippet(ctx.desc, m, 70))


class StackDominance(Rule):
    """An avoided stack outnumbers your primary stack in the advert."""
    id, bucket = "stack_dominance", "stack"

    def enabled(self):
        return bool(self.c["primary_body"]) and any(a[3] for a in self.c["avoid"])

    def check(self, ctx):
        t, d = ctx.title, ctx.desc
        if self.c["primary_title"] and self.c["primary_title"].search(t):
            return None
        mine = len(self.c["primary_body"].findall(d))
        for s, _strict, _soft, body, title, _role in self.c["avoid"]:
            if not body:
                continue
            theirs = len(body.findall(d))
            if theirs > mine and ((title and title.search(t)) or theirs >= 3):
                return self.hit(f"{s.label} is the main stack ({theirs} mentions against {mine} for yours)")


class StackSoft(Rule):
    """Title names an avoided stack in passing: kept only if the advert is strongly on-focus."""
    id, bucket = "stack_soft", "stack"

    def enabled(self):
        return any(a[2] for a in self.c["avoid"])

    def check(self, ctx):
        if ctx.features["focus_density"] >= 4:
            return None
        for s, _strict, soft, *_ in self.c["avoid"]:
            m = soft and soft.search(ctx.title)
            if m:
                return self.hit(f"{s.label} in the title (“{m.group(0)}”) without strong on-focus content")


# ---------------------------------------------------------------- values (flags, never drops)
class Values(Rule):
    id, bucket, kind = "values", "values", "flag"

    def enabled(self):
        return bool(self.c["values"])

    def check(self, ctx):
        out = []
        company, desc = ctx.posting.company, ctx.desc
        for cid, (cat, names, body) in self.c["values"].items():
            m = names.search(company) if names else None
            src = company
            if not m and body:
                m = body.search(desc)
                src = desc
                if not m and cat.body_matches_company:
                    m, src = body.search(company), company
            if m:
                out.append(self.hit(cat.reason, snippet(src, m, 80), tag=cid))
        return out


# ---------------------------------------------------------------- where
class Geography(Rule):
    id, bucket = "geography", "geography"

    def enabled(self):
        return bool(self.profile.home_country)

    def check(self, ctx):
        a = workplace.access(ctx.reading, self.profile)
        if a == "remote_check" and not self.profile.markets.remote_unclear:
            return self.hit("remote, but the advert never says from where")
        if a != "elsewhere":
            return None
        r = ctx.reading
        if r.remote and r.scope:
            where = ", ".join(places.name_of(s) if s in places.BY_CODE else s for s in r.scope)
            return self.hit(f"remote, limited to: {where}", r.note)
        if r.places:
            return self.hit(f"in {', '.join(places.name_of(p) for p in r.places)}, outside your markets")
        return self.hit("location unknown or outside your markets")


# ---------------------------------------------------------------- the advert itself
class HasDescription(Rule):
    id, bucket = "description", "no_description"

    def check(self, ctx):
        if not ctx.desc.strip():
            return self.hit("no description: the other rules could not run")


class RequiredLanguage(Rule):
    id, bucket = "language", "language"

    def enabled(self):
        return self.c["lang_required"] is not None

    def check(self, ctx):
        m = self.c["lang_required"].search(ctx.desc)
        if not m:
            return None
        around = snippet(ctx.desc, m, 80)
        if lang_lx.OPTIONAL.search(around) or (self.c["lang_either"] and self.c["lang_either"].search(around)):
            return None
        name = lang_lx.name_in(m.group(0), [c for c in lang_lx.NAMES if c not in self.profile.languages.work])
        return self.hit(f"requires {name or 'a language you do not work in'}", around)


class Readable(Rule):
    id, bucket = "readable", "unreadable"

    def check(self, ctx):
        lang = detect_language(ctx.desc)
        read = set(self.profile.languages.read)
        if lang == "?" or lang in read:
            return None
        if lang in lang_lx.SCRIPTS:
            if lang_lx.SCRIPT_LANGS.get(lang, set()) & read:
                return None
            return self.hit(f"written in {lang_lx.SCRIPTS[lang]}")
        return self.hit(f"written in {lang_lx.LABEL.get(lang, lang)}")


class PhD(Rule):
    id, bucket = "phd", "phd"

    def enabled(self):
        return not self.profile.roles.phd

    def check(self, ctx):
        t, d = ctx.title, ctx.desc
        if roles_lx.PHD_REQUIRED.search(d) or (roles_lx.PHD_TITLE.search(t)
                                                and not roles_lx.PHD_OPTIONAL.search(f"{t} {d}")):
            return self.hit("PhD required")


class Citizenship(Rule):
    """International organisations hiring only nationals of member states. Skipped for EU citizens,
    who are eligible for most of them."""
    id, bucket = "citizenship", "citizenship"

    def enabled(self):
        return not any(places.in_region(c, "eu") for c in self.profile.citizenships)

    def check(self, ctx):
        m = roles_lx.CITIZENSHIP_GATE.search(ctx.desc)
        if m:
            return self.hit("restricted to nationals of member states", snippet(ctx.desc, m, 80))


class FocusContent(Rule):
    """The advert must show the focus the profile requires, unless the title already does."""
    id, bucket = "focus_content", "insufficient_focus"

    def enabled(self):
        return bool(self.profile.roles.require_focus_content)

    def check(self, ctx):
        f, t, d = ctx.features, ctx.title, ctx.desc
        has_primary = bool(self.c["primary_body"] and self.c["primary_body"].search(d))
        avoided_in_title = any(soft and soft.search(t) for _s, _st, soft, *_ in self.c["avoid"])
        core = _is_ai_title(t) if self.c["ai_token_core"] else False
        core = core or bool(has_primary and self.c["core_titles"] and self.c["core_titles"].search(t)
                            and not avoided_in_title)
        if core:
            return None
        density, context = f["focus_density"], f["focus_context"]
        label = focus_lx.FOCUS[self.profile.roles.require_focus_content].label
        if density < 2 and context < 2:
            return self.hit(f"too little {label} content ({density} terms, {context} product signals)")
        if self.c["primary_body"] and not has_primary and density < 4 and context < 3:
            primary = ", ".join(self.profile.stack.primary)
            return self.hit(f"{primary} absent and {label} content thin")


ORDER = (Engineering, Junior, TitleWords, OnFocus, Management, StackTitle, StackRole, StackDominance,
         Values, Geography, HasDescription, RequiredLanguage, Readable, PhD, Citizenship,
         StackSoft, FocusContent)
