"""What you change in the app, stored in the `settings` table.

Every section has defaults in code and the database holds only what differs, so a setting added in a
later version appears with its default.

    profile   who you are and what you want (profile.py); set on the Setup page
    sources   which job sites run, with which searches and company boards (sources/)
    ai        the AI judge: which tool and model, your criteria (judge.py)
"""
import copy
import json

from . import ai, db, sources
from .profile import Profile

AI_DEFAULTS = {
    "provider": "off",            # an id from ai.REGISTRY
    "model": "",                  # "" = the tool's own default
    "auto_per_run": 25,           # judge this many new matches at the end of each run (0 = none)
    "criteria": "",               # what makes a job worth applying to, in your words
    "guide": "",                  # optional: a longer evaluation guide sent along with it
}


def _stored(con, key):
    row = con.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    try:
        return json.loads(row[0]) if row else {}
    except ValueError:
        return {}


def _write(con, key, value):
    con.execute("INSERT INTO settings(key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE "
                "SET value = excluded.value, updated_at = excluded.updated_at",
                (key, json.dumps(value, ensure_ascii=False), db.now()))
    con.commit()


# ---------------------------------------------------------------- profile
def configured(con):
    return con.execute("SELECT 1 FROM settings WHERE key = 'profile'").fetchone() is not None


def profile(con):
    """The saved profile, or an empty one before first setup."""
    data = _stored(con, "profile")
    return Profile.from_dict(data) if data else Profile()


def save_profile(con, data):
    """Validate and store. Raises ProfileError (a ValueError) naming the field."""
    p = data.validate() if isinstance(data, Profile) else Profile.from_dict(data)
    _write(con, "profile", p.to_dict())
    from . import store
    store.apply_profile(con, p)
    return p


# ---------------------------------------------------------------- sources and AI
def get(con, section):
    if section == "sources":
        base = sources.defaults(profile(con))
        for sid, cfg in _stored(con, "sources").items():
            if sid in base:
                base[sid].update(cfg)
        return base
    if section == "ai":
        base = copy.deepcopy(AI_DEFAULTS)
        base.update({k: v for k, v in _stored(con, "ai").items() if k in base})
        return base
    raise ValueError(f"unknown settings section {section!r}")


def validate_ai(cfg):
    out = copy.deepcopy(AI_DEFAULTS)
    out["provider"] = cfg.get("provider", out["provider"])
    if out["provider"] not in ai.REGISTRY:
        raise ValueError("unknown AI back end")
    provider = ai.REGISTRY[out["provider"]]
    model = cfg.get("model", provider.default_model)
    if not isinstance(model, str) or not provider.valid_model(model.strip()):
        raise ValueError(f"'{model}' is not a model {provider.label} accepts")
    out["model"] = model.strip()
    try:
        out["auto_per_run"] = max(0, min(200, int(cfg.get("auto_per_run", out["auto_per_run"]))))
    except (TypeError, ValueError):
        raise ValueError("'judge per run' must be a number") from None
    out["criteria"] = str(cfg.get("criteria") or "")[:8000]
    out["guide"] = str(cfg.get("guide") or "")[:60000]
    return out


def save(con, section, value):
    """Validate and store one section; a partial value keeps the rest. Returns the effective section."""
    value = value or {}
    if section == "sources":
        value = {**_stored(con, "sources"), **sources.validate(value)}
    elif section == "ai":
        current = get(con, "ai")
        merged = {**current, **value}
        if merged["provider"] != current["provider"] and "model" not in value:
            merged.pop("model")               # a new back end starts on its own default model
        value = validate_ai(merged)
    else:
        raise ValueError(f"unknown settings section {section!r}")
    _write(con, section, value)
    return get(con, section)


def reset(con, section, item=None):
    """Back to the defaults: a whole section, or one source."""
    if section not in ("sources", "ai"):
        raise ValueError(f"unknown settings section {section!r}")
    if section == "sources" and item:
        stored = _stored(con, "sources")
        stored.pop(item, None)
        _write(con, "sources", stored)
    else:
        con.execute("DELETE FROM settings WHERE key = ?", (section,))
        con.commit()
    return get(con, section)
