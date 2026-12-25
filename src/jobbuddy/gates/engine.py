"""Build the rules for a profile once, then judge postings with them."""
import re

from ..lexicon import focus as focus_lx
from ..lexicon import languages as lang_lx
from ..lexicon import roles as roles_lx
from ..lexicon import stacks as stacks_lx
from ..lexicon import values as values_lx
from .base import Context, Decision, Posting
from .rules import ORDER


def _rx(p):
    return re.compile(p, re.I) if p else None


def compile_profile(profile):
    """Every pattern the rules need, derived from the profile. Built once per Gatekeeper."""
    c = focus_lx.compile_focus(profile.roles.focus)
    words = [roles_lx.TITLE_WORDS[w] for w in profile.roles.exclude_title_words]
    c["title_words_excluded"] = re.compile(r"\b(?:" + "|".join(words) + r")\b", re.I) if words else None
    c["avoid"] = []
    for sid in profile.stack.avoid:
        s = stacks_lx.STACKS[sid]
        c["avoid"].append((s, _rx(s.strict), _rx(s.soft), _rx(s.body), _rx(s.title), _rx(s.role)))
    prim = [stacks_lx.STACKS[s] for s in profile.stack.primary]
    c["primary_body"] = _rx("|".join(f"(?:{s.body})" for s in prim if s.body))
    c["primary_title"] = _rx("|".join(f"(?:{s.title})" for s in prim if s.title))
    work = set(profile.languages.work)
    c["lang_required"] = lang_lx.required_pattern(work)
    c["lang_either"] = lang_lx.either_pattern(work)
    c["values"] = values_lx.compiled(profile.values_flags)
    return c


class Gatekeeper:
    def __init__(self, profile):
        self.profile = profile
        self.compiled = compile_profile(profile)
        self.rules = [r for r in (cls(profile, self.compiled) for cls in ORDER) if r.enabled()]

    def title_ok(self, title) -> bool:
        """Would this title survive the title rules? Used to avoid fetching adverts for nothing."""
        ctx = Context(Posting("", title), self.profile, self.compiled)
        return not any(r.title_only and r.check(ctx) for r in self.rules)

    def evaluate(self, posting: Posting) -> Decision:
        ctx = Context(posting, self.profile, self.compiled)
        drop, flags = None, []
        for rule in self.rules:
            if rule.kind == "flag":
                got = rule.check(ctx)
                flags.extend(got if isinstance(got, list) else [got] if got else [])
            elif drop is None:
                drop = rule.check(ctx)
        if drop:
            verdict, hits = "filtered", [drop, *flags]
        else:
            verdict, hits = ("flagged" if flags else "match"), flags
        feats = ctx.features if posting.description else {}
        return Decision(verdict, hits, feats, ctx.reading)

    def explain(self, posting: Posting) -> list:
        """Every rule's outcome, for the 'why was this filtered?' view and for debugging rules."""
        ctx = Context(posting, self.profile, self.compiled)
        out = []
        for rule in self.rules:
            got = rule.check(ctx)
            got = got if isinstance(got, list) else [got] if got else []
            out.append((rule.id, rule.kind, got))
        return out
