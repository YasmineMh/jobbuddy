"""The `jobbuddy` command.

    jobbuddy serve                    the dashboard (first time: the Setup page)
    jobbuddy run                      search, filter, read, store, write a digest
    jobbuddy run --days 7             ... going back 7 days
    jobbuddy digest                   print the latest digest
    jobbuddy stats                    a short summary in the terminal
    jobbuddy refilter                 apply a changed profile to postings already stored
    jobbuddy enrich | recheck         find careers pages | check which matches are still open
    jobbuddy judge --limit 20         let the AI judge read new matches
    jobbuddy history                  re-read your application spreadsheet
    jobbuddy profile show|load FILE   your profile as JSON
    jobbuddy settings                 sources and AI settings as JSON
    jobbuddy export|import FILE.zip   move to another machine
    jobbuddy schedule weekly          print a crontab line
"""
import argparse
import json
import shlex
import sys
from pathlib import Path

from . import __version__, db, paths


def parser():
    p = argparse.ArgumentParser(prog="jobbuddy", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"jobbuddy {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")
    s = sub.add_parser("serve", help="the dashboard")
    s.add_argument("--port", type=int, default=8766)
    s.add_argument("--open", action="store_true", help="open the browser")
    r = sub.add_parser("run", help="a full run")
    r.add_argument("--days", type=int, help="how far back to search; default: since the last run (1-30)")
    r.add_argument("--pages", type=int, help="LinkedIn pages per search; default from Settings")
    r.add_argument("--board-days", type=int, default=45, help="age limit for company boards")
    r.add_argument("--enrich", type=int, default=40, help="careers pages to look up afterwards")
    r.add_argument("--no-judge", action="store_true", help="skip the AI judge")
    for name, text, n in (("enrich", "read missing adverts and find careers pages", 60),
                          ("recheck", "check which matches are still open", 60)):
        sub.add_parser(name, help=text).add_argument("--limit", type=int, default=n)
    j = sub.add_parser("judge", help="let the AI judge read matches")
    j.add_argument("--limit", type=int, default=20)
    j.add_argument("--ids", default="", help="comma-separated posting ids")
    j.add_argument("--redo", action="store_true", help="judge again postings that have a verdict")
    for name, text in (("refilter", "apply the profile to stored postings"), ("digest", "print the latest digest"),
                       ("history", "re-read your application spreadsheet"), ("stats", "terminal summary"),
                       ("settings", "print sources and AI settings"), ("where", "print where the data is kept")):
        sub.add_parser(name, help=text)
    pr = sub.add_parser("profile", help="show or load your profile")
    pr.add_argument("action", choices=["show", "load"])
    pr.add_argument("file", nargs="?")
    sub.add_parser("export", help="write everything to a zip").add_argument("path")
    sub.add_parser("import", help="restore a zip written by export").add_argument("path")
    sub.add_parser("import-jobradar", help="import from the old jobradar tool").add_argument("path")
    sub.add_parser("schedule", help="print a crontab line").add_argument("cadence", choices=["daily", "weekly", "monthly"])
    return p


def main(argv=None):
    a = parser().parse_args(argv)
    if a.cmd == "serve":
        from . import server
        return server.serve(a.port, a.open)
    if a.cmd == "schedule":
        return schedule(a.cadence)
    if a.cmd == "where":
        print(paths.home())
        return 0
    if a.cmd in ("export", "import"):
        from . import portable
        return portable.export(a.path) if a.cmd == "export" else portable.restore(a.path)
    con = db.connect()
    try:
        return COMMANDS[a.cmd](con, a) or 0
    finally:
        con.close()


def _run(con, a):
    from . import run
    run.run(con, days=a.days, pages=a.pages, board_days=a.board_days, enrich_limit=a.enrich, use_judge=not a.no_judge)


def _enrich(con, a):
    from . import enrich
    enrich.run(con, a.limit)


def _recheck(con, a):
    from . import enrich
    enrich.recheck(con, a.limit)


def _judge(con, a):
    from . import judge
    ids = [int(x) for x in a.ids.split(",") if x.strip().isdigit()]
    judge.run(con, limit=a.limit, ids=ids or None, redo=a.redo)


def _refilter(con, a):
    from . import refilter
    refilter.run(con)


def _history(con, a):
    from . import history, settings
    p = settings.profile(con)
    if not p.history_file:
        print("No application file in your profile (Setup → Past applications).")
        return 1
    problem = history.refresh(con, p, force=True)
    print(problem or f"{con.execute('SELECT COUNT(*) FROM applications').fetchone()[0]} applications")
    return 1 if problem else 0


def _digest(con, a):
    from . import digest
    print(digest.latest() or "No digest yet: run `jobbuddy run` first.")


def _stats(con, a):
    from . import analytics, settings
    analytics.print_stats(con, settings.profile(con))


def _settings(con, a):
    from . import settings
    print(json.dumps({k: settings.get(con, k) for k in ("sources", "ai")}, indent=2, ensure_ascii=False))


def _profile(con, a):
    from . import settings
    from .profile import Profile, ProfileError
    if a.action == "show":
        print(settings.profile(con).to_json())
        return 0
    if not a.file:
        print("usage: jobbuddy profile load FILE.json", file=sys.stderr)
        return 2
    try:
        settings.save_profile(con, Profile.from_json(Path(a.file).expanduser().read_text(encoding="utf-8")))
    except (OSError, ProfileError) as e:
        print(e, file=sys.stderr)
        return 1
    print("Profile saved. Run `jobbuddy refilter` to apply it to postings already stored.")


def _import_jobradar(con, a):
    from . import jobradar_import
    jobradar_import.run(con, a.path)


COMMANDS = {"run": _run, "enrich": _enrich, "recheck": _recheck, "judge": _judge, "refilter": _refilter,
            "history": _history, "digest": _digest, "stats": _stats, "settings": _settings, "profile": _profile,
            "import-jobradar": _import_jobradar}


def schedule(cadence):
    when, days = {"daily": ("0 8 * * *", 2), "weekly": ("0 8 * * 1", 8), "monthly": ("0 8 1 * *", 30)}[cadence]
    log = paths.logs_dir() / "cron.log"
    print("# Add with `crontab -e`; it runs while the computer is on:")
    print(f"{when} {shlex.quote(sys.executable)} -m jobbuddy run --days {days} >> {shlex.quote(str(log))} 2>&1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
