# Job Buddy

A personal job radar that runs on your own computer. Job Buddy searches job sites, filters every
posting against **your** profile, and shows what's left in a local dashboard with a link to each
advert. It never applies anywhere or contacts anyone: you read the list and decide.

- **Sources**: LinkedIn's public job pages, Workable, freehire, Ashby, Greenhouse, Lever and
  SmartRecruiters company boards, and remote job boards.
- **Filters**: focus, seniority, tech stack, languages, countries, remote region, visa wording,
  industries you'd rather avoid. Every filtered posting keeps the reason, so you can check.
- **Dashboard**: jobs, companies worth targeting, skills the market asks for, your application history.
- **Optional AI judge**: Claude Code or OpenAI Codex reads each match against your criteria and
  says apply, maybe or skip, and why. Off until you turn it on.

## Install

You need Python 3.10+ and Node 20.19+ (Node only to build the dashboard once).

```sh
git clone <this repository> jobbuddy && cd jobbuddy
python3 -m venv .venv
.venv/bin/pip install -e ".[web]"
cd frontend && npm install && npm run build && cd ..
```

## Run

```sh
.venv/bin/jobbuddy serve --open      # http://127.0.0.1:8766
```

The first time, it opens the Setup page: where you live, where you'd move, what you do. Save, then
press **Run now**. A first run can take up to an hour because LinkedIn is read politely.

Everything in the dashboard also works from a terminal:

| Command | What it does |
|---|---|
| `jobbuddy run` | search, filter, read, store, write a digest (since the last run; `--days 7` to choose) |
| `jobbuddy digest` / `stats` | print the latest digest / a summary |
| `jobbuddy refilter` | apply a changed profile to postings already stored |
| `jobbuddy recheck` / `enrich` | check which matches are still open / find their careers pages |
| `jobbuddy judge --limit 20` | let the AI judge read new matches |
| `jobbuddy schedule weekly` | print a crontab line (`daily`, `weekly`, `monthly`) |
| `jobbuddy export FILE.zip` / `import FILE.zip` | move to another machine |
| `jobbuddy where` | print the folder your data is in |

(`.venv/bin/jobbuddy`, or just `jobbuddy` after `source .venv/bin/activate`.)

## Your data

Your profile, settings, postings and application history live in one SQLite database in
`~/.local/share/jobbuddy` (or `$JOBBUDDY_HOME`), never in this folder. The dashboard listens on
127.0.0.1 only. The only thing that can send your profile anywhere is the AI judge, to the tool you
choose, and it leaves out your name.

To see how past applications went next to each company, point the profile at a spreadsheet
(`.xlsx` or `.csv`) with a company column; outcomes are read from a status column or from the colour
of the company cell (red rejected, orange interviewed, green offer).

## Development

```sh
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m unittest discover -s tests
cd frontend && npm run dev            # live reload; needs `jobbuddy serve` running too
npm run gen:api                       # after changing api/schemas.py
npm run typecheck && npm run lint
```

[docs/architecture.md](docs/architecture.md) explains how the parts fit and how to add a job site, a
rule or an AI back end.

## Please use it considerately

Job Buddy reads public pages at a slow pace for one person's own search. Check the terms of the
sites you enable, and keep the request rate low.

## Licence

MIT. Job Buddy grew out of [ai-job-search](https://github.com/MadsLorentzen/ai-job-search); see
[NOTICE](NOTICE) for what is included from it.
