"""Measurements of a posting that rules and ranking share. Computed once per posting."""
import re

from .. import employer
from ..lexicon import focus as focus_lx
from ..lexicon import roles as roles_lx
from ..lexicon import workplace as wx

_SIG_CACHE = {}


def _signal_rx(pattern):
    rx = _SIG_CACHE.get(pattern)
    if rx is None:
        rx = _SIG_CACHE[pattern] = re.compile(pattern, re.I)
    return rx


def score_signals(text, table):
    total, found = 0, []
    for pattern, weight in table.items():
        if _signal_rx(pattern).search(text):
            total += weight
            found.append(re.sub(r"[\\^$.|?*+()\[\]{}]", "", pattern.split("|")[0]).strip("b"))
    return total, found


def _distinct(rx, text):
    return len({m.group(0).lower() for m in rx.finditer(text)}) if rx else 0


def compute(ctx):
    c, title, desc = ctx.c, ctx.title, ctx.desc
    density = _distinct(c["content"], desc)
    context = _distinct(c["context"], desc)
    app, app_hits = score_signals(desc, c["signals"])
    plat, plat_hits = score_signals(desc, focus_lx.PLATFORM_SIGNALS)
    res, _ = score_signals(desc, focus_lx.RESEARCH_SIGNALS)
    _, yes_sp = wx.sponsorship_signals(desc)
    signal = (app - plat - res + (15 if yes_sp else 0)
              + (5 if roles_lx.SENIOR.search(title) else 0)
              + (6 if focus_lx.TITLE_GOOD.search(title) else 0)
              - (10 if focus_lx.TITLE_PLATFORM.search(title) else 0))
    shape = ("platform" if (plat > app * 0.6 or focus_lx.TITLE_PLATFORM.search(title))
             else "research" if res > app * 0.5 else "application")
    kind, why = employer.kind_of(ctx.posting.company, desc, ctx.posting.industry)
    return {
        "focus_density": density,
        "focus_context": context,
        "focus_tier": "strong" if density >= 5 else "moderate" if density >= 2 else "weak",
        "signal": signal,
        "matched_terms": app_hits,
        "platform_terms": plat_hits,
        "shape": shape,
        "senior": bool(roles_lx.SENIOR.search(title)),
        "freelance": bool(roles_lx.FREELANCE.search(title) or roles_lx.FREELANCE.search(desc)),
        "employer": kind,
        "employer_why": why,
    }
