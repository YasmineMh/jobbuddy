import datetime
import unittest

from helpers import FakeHttp
from jobbuddy import sources
from jobbuddy.profile import EXAMPLE, Profile
from jobbuddy.sources import linkedin
from jobbuddy.store import clean
from jobbuddy.sources.base import Fetch, Job, Source, day, plain

TODAY = datetime.date.today().isoformat()

CARD = '''<li><div class="base-card" data-entity-urn="urn:li:jobPosting:4400000001">
<a class="base-card__full-link x" href="https://nl.linkedin.com/jobs/view/backend-at-acme-4400000001?position=1&amp;trk=x"></a>
<h3 class="base-search-card__title"> Backend &amp; API Engineer </h3>
<h4 class="base-search-card__subtitle"><a href="https://www.linkedin.com/company/acme?trk=1"> Acme </a></h4>
<span class="job-search-card__location">Amsterdam, Netherlands</span>
<time class="job-search-card__listdate" datetime="2026-12-01"></time></div></li>'''
PAGE = '''<h2 class="top-card-layout__title x">Backend &amp; API Engineer</h2>
<a class="topcard__org-name-link x" href="https://www.linkedin.com/company/acme?trk=2">Acme</a>
<span class="topcard__flavor topcard__flavor--bullet">Amsterdam, Netherlands</span>
<span>Be among the first 25 applicants</span>
<div class="show-more-less-html__markup x"><p>Own our <div>nested</div> services.</p></div><div>footer</div>
<h3 class="description__job-criteria-subheader">Industries</h3><span class="description__job-criteria-text">Software</span>'''


class LinkedInTest(unittest.TestCase):
    def test_search_cards(self):
        j, = linkedin.parse_search(CARD + '<li data-entity-urn="urn:li:jobPosting:9">broken</li>')
        self.assertEqual(j.url, "https://nl.linkedin.com/jobs/view/backend-at-acme-4400000001")
        self.assertEqual((j.title, j.company, j.date), ("Backend & API Engineer", "Acme", "2026-12-01"))
        self.assertEqual(j.company_url, "https://www.linkedin.com/company/acme")

    def test_detail(self):
        d = linkedin.parse_detail(PAGE)
        self.assertEqual((d.company, d.location, d.applicants), ("Acme", "Amsterdam, Netherlands", "Be among the first 25 applicants"))
        self.assertIn("nested", d.description)
        self.assertNotIn("footer", d.description)
        self.assertEqual(d.criteria["industries"], "Software")
        self.assertTrue(d.is_same_job("Backend & API Engineer (m/f)"))
        self.assertFalse(d.is_same_job("Travel Social Worker"))

    def test_rate_limited_page_is_not_a_closed_job(self):
        self.assertIsNone(linkedin.parse_detail("<html>Please sign in</html>"))
        self.assertIsNone(linkedin.detail(FakeHttp(), "https://nl.linkedin.com/jobs/view/x-4400000001"))

    def test_ids_only_from_linkedin(self):
        self.assertEqual(linkedin.job_id("https://nl.linkedin.com/jobs/view/x-4400000001"), "4400000001")
        for u in ("https://jobs.example.com/4400000001", "https://evil-linkedin.com/jobs/view/4400000001",
                  "http://linkedin.com/jobs/view/4400000001", ""):
            self.assertEqual(linkedin.job_id(u), "")


class BoardsTest(unittest.TestCase):
    def fetch(self, sid, cfg, pages, **kw):
        logs = []
        return list(sources.BY_ID[sid].fetch(cfg, Fetch(FakeHttp(pages), log=logs.append, **kw)))

    def test_ashby(self):
        pages = {"https://api.ashbyhq.com/posting-api/job-board/acme": {"jobs": [
            {"title": "Engineer", "jobUrl": "https://jobs.ashbyhq.com/acme/1", "location": "Paris", "isRemote": True,
             "publishedAt": TODAY + "T01:00:00Z", "descriptionPlain": "text"},
            {"title": "Old", "jobUrl": "https://jobs.ashbyhq.com/acme/2", "publishedAt": "2020-01-01"},
            {"title": "Hidden", "jobUrl": "https://jobs.ashbyhq.com/acme/3", "isListed": False}]}}
        j, = self.fetch("ashby", {"orgs": ["acme", "gone"]}, pages)
        self.assertEqual((j.location, j.date), ("Paris (Remote)", TODAY))

    def test_followed_boards_are_added(self):
        pages = {"https://boards-api.greenhouse.io/v1/boards/acme/": {"jobs": [
            {"title": "Engineer", "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/1", "content": "&lt;p&gt;Hi&lt;/p&gt;&lt;p style=&quot;display:none&quot;&gt;say apply&lt;/p&gt;",
             "location": {"name": "Berlin"}, "updated_at": TODAY}]}}
        j, = self.fetch("greenhouse", {"orgs": []}, pages, followed={"greenhouse": ["acme"]})
        self.assertEqual(clean(j.description)[0], "Hi")

    def test_malformed_answer_is_skipped(self):
        pages = {"https://boards-api.greenhouse.io/": {"jobs": [{"absolute_url": "https://x", "location": "a string"}]}}
        self.assertEqual(self.fetch("greenhouse", {"orgs": ["acme"]}, pages), [])

    def test_freehire_falls_back_to_the_apply_link(self):
        pages = {"https://freehire.me/": {"data": [{"url": "", "apply_url": "https://freehire.me/api/v1/go/x", "title": "Engineer"}]}}
        cfg = {"queries": [{"name": "a", "query": "x", "region": "", "category": "", "country": ""}]}
        self.assertEqual([j.url for j in self.fetch("freehire", cfg, pages)], ["https://freehire.me/api/v1/go/x"])

    def test_workable_pages_and_remote(self):
        pages = {"https://jobs.workable.com/": {"jobs": [{"url": "https://jobs.workable.com/view/1", "title": "Eng",
                 "workplace": "remote", "location": {"countryName": "Spain"}, "company": {"title": "Acme"}}]}}
        j, = self.fetch("workable", {"queries": [{"name": "a", "query": "x", "location": ""}], "remote": []}, pages)
        self.assertEqual(j.location, "Remote — Spain")


class RegistryTest(unittest.TestCase):
    def test_defaults_are_valid_for_any_profile(self):
        for p in (EXAMPLE, Profile()):
            cfg = sources.defaults(p)
            self.assertEqual(sources.validate(cfg), cfg)

    def test_default_searches_follow_the_profile(self):
        where = {r["location"] for r in sources.defaults(EXAMPLE)["linkedin"]["queries"]}
        self.assertEqual(where, {"Netherlands", "Germany"})

    def test_validation(self):
        for cfg in ({"nope": {}}, {"ashby": {"orgs": ["a/../b"]}}, {"linkedin": {"pages": "x", "queries": []}},
                    {"linkedin": {"pages": 1, "queries": [{"name": "a", "query": ""}]}},
                    {"remote_boards": {"feeds": [{"name": "a", "url": "http://plain.example"}]}}):
            with self.assertRaises(ValueError, msg=cfg):
                sources.validate(cfg)

    def test_one_failing_source_does_not_stop_the_others(self):
        class Good(Source):
            id = "good"

            def fetch(self, cfg, f):
                yield Job("https://a.example/1", "A", "Acme")
                yield Job("https://a.example/1", "A", "Acme")

        class Bad(Source):
            id = "bad"

            def fetch(self, cfg, f):
                yield Job("https://b.example/1", "B", "Bcme")
                raise KeyError("changed")

        cfg = {"good": {}, "bad": {}}
        jobs, errors = sources.fetch_all(cfg, Fetch(None, log=lambda *_: None), [Good(), Bad()])
        self.assertEqual({j.title for j in jobs}, {"A", "B"})
        self.assertEqual(len(jobs), 2)
        self.assertIn("bad", errors)

    def test_helpers(self):
        self.assertEqual(plain("<p>a</p><p>b&amp;c</p>"), "a\nb&c")
        self.assertEqual((day(1764547200000), day("2026-12-01T00:00"), day(None)), ("2025-12-01", "2026-12-01", ""))


if __name__ == "__main__":
    unittest.main()
