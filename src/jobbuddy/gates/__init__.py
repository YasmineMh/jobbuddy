"""Rules that decide whether a posting matches a profile. See engine.Gatekeeper."""
from .base import Decision, Hit, Posting
from .engine import Gatekeeper

__all__ = ["BUCKET_LABEL", "TITLE_BUCKETS", "Decision", "Gatekeeper", "Hit", "Posting"]

BUCKET_LABEL = {
    "not_engineering": "Not an engineering role", "junior": "Junior / study programme",
    "title_rejected": "Title word you exclude", "title_not_target": "Title outside your focus",
    "management": "Management", "stack": "Stack you avoid", "geography": "Outside your markets",
    "no_description": "No description", "language": "Needs a language you don't work in",
    "unreadable": "Written in a language you don't read", "phd": "PhD required",
    "citizenship": "Nationals only", "values": "Values tag",
    "sponsorship": "No visa sponsorship (old rule)", "not_judged": "Not judged (old import)", "insufficient_focus": "Too little on-focus content",
}
TITLE_BUCKETS = ("not_engineering", "junior", "title_rejected", "title_not_target", "management", "stack")
