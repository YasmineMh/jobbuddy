"""Shared fixtures: a made-up person, a throwaway database, and an HTTP client that never leaves the machine."""
import copy
import os
import tempfile
import unittest

from jobbuddy import db, settings
from jobbuddy.profile import EXAMPLE, Profile

ADVERT = ("We are looking for a Senior Backend Engineer to own our Python and FastAPI services. You will design "
          "APIs, work with PostgreSQL and Docker, and deploy to AWS. Required: 5 years of Python. "
          "Nice to have: Kubernetes. Our office is in Amsterdam and we work hybrid. We build logistics software. ")


class FakeHttp:
    """pages: {url prefix: (status, body) or a JSON value}. Unknown addresses answer 404."""

    def __init__(self, pages=None):
        self.pages, self.asked = pages or {}, []

    def sleep(self, _s):
        pass

    def get(self, url, **_kw):
        self.asked.append(url)
        for prefix, v in sorted(self.pages.items(), key=lambda kv: -len(kv[0])):
            if url.startswith(prefix):
                return v if isinstance(v, tuple) else (200, "")
        return 404, ""

    def json(self, url, **_kw):
        self.asked.append(url)
        for prefix, v in sorted(self.pages.items(), key=lambda kv: -len(kv[0])):
            if url.startswith(prefix) and not isinstance(v, tuple):
                return copy.deepcopy(v)
        return None


class DbTest(unittest.TestCase):
    profile = EXAMPLE

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = os.environ.get("JOBBUDDY_HOME")
        os.environ["JOBBUDDY_HOME"] = self.tmp.name
        self.addCleanup(lambda: os.environ.__setitem__("JOBBUDDY_HOME", old) if old
                        else os.environ.pop("JOBBUDDY_HOME", None))
        self.con = db.connect()
        self.addCleanup(self.con.close)
        if self.profile:
            settings.save_profile(self.con, Profile.from_dict(self.profile.to_dict()))

    def one(self, sql, *args):
        return self.con.execute(sql, args).fetchone()
