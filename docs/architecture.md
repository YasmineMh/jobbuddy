# How Job Buddy works

```
sources/  ->  run.py  ->  gates/  ->  store.py  ->  SQLite  ->  analytics.py  ->  api/  ->  frontend/
(job sites)   (one run)   (rules)     (merge)      (db.py)      (questions)                (React)
```

Only `profile.py` knows anything about a person. Rules, default searches, ranking, labels and the AI
prompt are all built from a `Profile`; nothing personal is in the code.

## A run

1. Every enabled source is searched at the same time (`sources.fetch_all`); one failing site is
   logged and the others carry on.
2. Known URLs are marked as seen again. The same company and title under another URL is skipped.
3. LinkedIn results arrive without their advert, so those whose title passes the rules are opened
   once. If LinkedIn doesn't answer, the posting waits as `unknown` and is retried for 14 days. An
   unanswered page is never read as "closed".
4. The rules give a verdict: `match`, `filtered` (with the reason and the sentence that decided it)
   or `flagged` (matches, but carries an industry tag you asked for).
5. Links are checked, careers pages looked up, re-posts of one vacancy grouped (`dedupe.py`), and
   the AI judge reads new matches if it is on.

Where a job can be done from (`workplace.py`) is a label, not a filter: at home, remote from home,
remote with the region unclear, or a move with or without sponsorship.

## Rules worth knowing before changing something

- A posting's URL is its identity and is stored exactly as the site gave it. Never build or edit one.
- Adverts are untrusted text. They pass through `vendor/posting_guard.py` before storage, and the
  AI back ends run in an empty directory with no tools.
- A company's own careers page beats any other copy of the advert.
- `gates/rules.py` lists the rules in order. `title_only` rules can drop a posting before it is opened.

## Adding things

- **A job site**: subclass `Source` in `sources/` (id, label, fields, `defaults`, `fetch`) and add it
  to `REGISTRY`. The settings form is generated from `fields`.
- **A rule**: subclass `Rule` in `gates/rules.py`, add it to `ORDER`, label its bucket in
  `gates/__init__.py`, and test it.
- **A focus area, stack, skill or country**: add an entry in `lexicon/`. The Setup page picks it up.
- **An AI back end**: subclass `Provider` (or `CliProvider`) in `ai/` and add it to `REGISTRY`.
- **A database change**: append a script to `SCHEMA` in `db.py`; never edit an earlier one.
