"""Job sites. To add one, write a Source (sources/base.py) and add it to REGISTRY."""
import concurrent.futures
import queue

from .base import Fetch, Job, Source
from .boards import Ashby, Greenhouse, Lever, SmartRecruiters
from .linkedin import LinkedIn
from .search import Freehire, RemoteBoards, Workable

REGISTRY = [LinkedIn(), Freehire(), Workable(), Ashby(), Greenhouse(), Lever(), SmartRecruiters(), RemoteBoards()]
BY_ID = {s.id: s for s in REGISTRY}
BOARDS = {k: BY_ID[k] for k in ("ashby", "greenhouse", "lever")}      # boards we can look a company up on


def defaults(profile):
    return {s.id: s.defaults(profile) for s in REGISTRY}


def schema():
    return [s.schema() for s in REGISTRY]


def validate(cfg):
    unknown = set(cfg) - set(BY_ID)
    if unknown:
        raise ValueError(f"unknown source {sorted(unknown)[0]!r}")
    return {sid: BY_ID[sid].validate(c) for sid, c in cfg.items()}


def fetch_all(cfg, f: Fetch, registry=None):
    """Every job from every enabled source, each source in its own thread (the HTTP client spaces
    requests per host). One failing source is logged and the others carry on.
    Returns (jobs without duplicate URLs, {source id: error})."""
    registry = registry or REGISTRY
    on = [s for s in registry if cfg[s.id].get("enabled", True)]
    q, errors = queue.Queue(), {}

    def work(s):
        try:
            for j in s.fetch(cfg[s.id], f):
                q.put(j)
        except Exception as e:             # one site changing its format must not end the run
            errors[s.id] = f"{type(e).__name__}: {e}"
            f.log(f"  {s.id}: stopped early - {errors[s.id]}")

    if on:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(on)) as pool:
            list(pool.map(work, on))
    jobs = {}
    while not q.empty():
        j = q.get()
        if j.url and j.title and j.url not in jobs:
            jobs[j.url] = j
    return list(jobs.values()), errors


__all__ = ["BOARDS", "BY_ID", "Fetch", "Job", "REGISTRY", "Source", "defaults", "fetch_all", "schema", "validate"]
