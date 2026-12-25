"""Ranking. A score orders the matches; it never hides one.

The list is long, so ordering is filtering in practice: the score uses what predicts a useful
application (your markets, competition, sponsorship, a direct employer, how strongly the advert is
on your focus) rather than keyword density alone.
"""
import re

EMPLOYER = {"direct": 25, "unknown": 10, "consultancy": 5, "recruiter": 0}


def words_rx(words):
    """Match any of these words or phrases, from the start of a word ("insur" finds "insurance")."""
    words = [re.escape(w.strip()) for w in words if w.strip()]
    return re.compile(r"\b(?:" + "|".join(words) + ")", re.I) if words else None


class Scorer:
    def __init__(self, profile):
        self.profile = profile
        self.likes, self.dislikes = words_rx(profile.interests), words_rx(profile.disinterests)

    def market(self, reading):
        w = self.profile.markets.weights
        best = max([w.get(c, 0) for c in reading.places] or [0])
        return max(best, self.profile.markets.remote) if reading.remote else best

    def score(self, title, desc, reading, features, applicants_n=None):
        blob = f"{title} {(desc or '')[:2500]}"
        n = applicants_n
        competition = 0 if n is None else 40 if n <= 25 else 30 if n <= 50 else 15 if n <= 100 else 0
        total = (EMPLOYER.get(features.get("employer", "unknown"), 10)
                 + (12 if self.likes and self.likes.search(blob) else 0)
                 - (15 if self.dislikes and self.dislikes.search(blob) else 0)
                 + self.market(reading) + competition
                 + (35 if reading.visa == "offered" else 0)
                 + min(features.get("focus_density", 0), 8) * 5      # capped: no reward for keyword stuffing
                 + min(features.get("focus_context", 0), 6) * 4
                 + min(features.get("signal", 0), 60) * 0.5)
        return round(total, 1)


__all__ = ["Scorer", "words_rx"]
