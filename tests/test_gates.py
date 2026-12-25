"""Rule behaviour, including the real misses each pattern was written for."""
import unittest

from jobbuddy.gates import Gatekeeper, Posting
from jobbuddy.profile import Languages, Markets, Profile, Roles, Stack

AI_BODY = ("You will build RAG pipelines and LLM agents in Python with FastAPI, Qdrant and LangChain, "
           "work on embeddings and semantic search, and own evaluation. ") * 3


def profile(**kw):
    base = dict(home_country="ES", citizenships=["TN"],
                languages=Languages(read=["en", "fr"], work=["en", "fr"]),
                markets=Markets(relocate=["FR", "DE"]),
                roles=Roles(focus=["ai_ml", "backend"], require_focus_content="ai_ml",
                            exclude_title_words=["founding", "lead", "manager"]),
                stack=Stack(primary=["python"], avoid=["java", "php", "fullstack", "hardware", "frontend"]),
                values_flags=["defence", "gambling"])
    base.update(kw)
    return Profile(**base).validate()


def judge(title, desc=AI_BODY, location="Paris, France", company="Acme", prof=None):
    return Gatekeeper(prof or profile()).evaluate(Posting("https://x/1", title, company, location, desc))


class TestTitles(unittest.TestCase):
    def test_match(self):
        d = judge("Senior AI Engineer")
        self.assertEqual(d.verdict, "match", d.hits)

    def test_not_engineering(self):
        self.assertEqual(judge("Account Executive").reason.bucket, "not_engineering")

    def test_junior_and_study_programme(self):
        self.assertEqual(judge("Junior ML Engineer").reason.bucket, "junior")
        d = judge("NLP Engineer", AI_BODY + " This is a work-study programme combined with a Master's.")
        self.assertEqual(d.reason.bucket, "junior")

    def test_junior_allowed_when_profile_says_so(self):
        p = profile(roles=Roles(focus=["ai_ml"], exclude_junior=False))
        self.assertEqual(judge("Junior ML Engineer", prof=p).verdict, "match")

    def test_excluded_title_words(self):
        self.assertEqual(judge("Founding AI Engineer").reason.bucket, "title_rejected")

    def test_french_title_word_order(self):
        self.assertEqual(judge("Ingénieur IA F/H").verdict, "match")

    def test_off_focus(self):
        self.assertEqual(judge("Civil Engineer").reason.bucket, "title_not_target")

    def test_decomposed_accents(self):
        self.assertEqual(judge("Développeur Python Senior").verdict, "match")


class TestStack(unittest.TestCase):
    def test_strict_title(self):
        self.assertEqual(judge("Senior Full-Stack AI Engineer").reason.bucket, "stack")

    def test_java_dominance_with_neutral_title(self):
        body = "Our stack is Java, Spring Boot, Kotlin, Maven and the JVM. We use LLM and RAG. " * 2
        d = judge("Artificial Intelligence Engineer", body + AI_BODY.replace("Python", "Go").replace("FastAPI", "gin")
                  .replace("LangChain", "x"))
        self.assertEqual(d.reason.rule, "stack_dominance", d.hits)

    def test_fullstack_body_not_checked_for_ai_titles(self):
        body = AI_BODY + " We are hiring a full-stack engineer."
        self.assertEqual(judge("Senior AI Engineer", body).verdict, "match")
        self.assertEqual(judge("Senior Software Engineer", body).reason.rule, "stack_role")


class TestLanguages(unittest.TestCase):
    def test_required(self):
        self.assertEqual(judge("ML Engineer", AI_BODY + " Fluent German is required.").reason.bucket, "language")

    def test_english_and_x(self):
        self.assertEqual(judge("ML Engineer", AI_BODY + " You speak English and Dutch.").reason.bucket, "language")

    def test_optional_is_not_required(self):
        self.assertEqual(judge("ML Engineer", AI_BODY + " German is a plus.").verdict, "match")

    def test_either_including_a_work_language(self):
        self.assertEqual(judge("ML Engineer", AI_BODY + " Fluency in French/German.").verdict, "match")

    def test_profile_decides(self):
        p = profile(languages=Languages(read=["en"], work=["en", "de"]))
        self.assertEqual(judge("ML Engineer", AI_BODY + " Fluent German is required.", prof=p).verdict, "match")

    def test_unreadable(self):
        body = ("Wir suchen einen Engineer mit Erfahrung und Kenntnisse für die Aufgaben, die wir werden "
                "und sind mit der Plattform. ") * 4
        self.assertEqual(judge("ML Engineer", body + AI_BODY[:100]).reason.bucket, "unreadable")


class TestGeography(unittest.TestCase):
    def test_home_and_markets(self):
        self.assertEqual(judge("ML Engineer", location="Madrid, Spain").verdict, "match")
        self.assertEqual(judge("ML Engineer", location="Berlin, Germany").verdict, "match")

    def test_outside_markets(self):
        self.assertEqual(judge("ML Engineer", location="Warsaw, Poland").reason.bucket, "geography")

    def test_remote_fenced_by_location(self):
        d = judge("ML Engineer", AI_BODY + " This is a fully remote role.", location="Remote - Canada, UK, USA")
        self.assertEqual(d.reason.bucket, "geography")

    def test_remote_eu_covers_spain(self):
        d = judge("ML Engineer", AI_BODY + " Fully remote. Work from anywhere in the EU.", location="Remote")
        self.assertEqual(d.verdict, "match")

    def test_unknown_place_is_not_unclear(self):
        d = judge("ML Engineer", AI_BODY + " Fully remote.", location="Remote — Thailand")
        self.assertEqual(d.reason.bucket, "geography")

    def test_region_in_title(self):
        d = judge("Senior Software Engineer LATAM", AI_BODY + " Fully remote.", location="Remote — Remote")
        self.assertEqual(d.reason.bucket, "geography")

    def test_perk_does_not_open_an_office_city(self):
        d = judge("ML Engineer", AI_BODY + " Flexible hours & work setup - work from anywhere.",
                  location="Warsaw, Poland")
        self.assertEqual(d.reason.bucket, "geography")


class TestValues(unittest.TestCase):
    def test_flag_not_drop(self):
        d = judge("ML Engineer", company="Thales")
        self.assertEqual((d.verdict, d.flags), ("flagged", ["defence"]))

    def test_flag_kept_alongside_a_drop(self):
        d = judge("Junior ML Engineer", company="Thales")
        self.assertEqual((d.verdict, d.flags), ("filtered", ["defence"]))

    def test_gaming_alone_is_not_gambling(self):
        self.assertEqual(judge("ML Engineer", AI_BODY + " We make video gaming tools.").verdict, "match")

    def test_unselected_category_ignored(self):
        self.assertEqual(judge("ML Engineer", AI_BODY + " We run an online casino.",
                               prof=profile(values_flags=[])).verdict, "match")


class TestContent(unittest.TestCase):
    def test_insufficient_focus(self):
        body = "We build accounting software in Python. You will write clean code and review PRs. " * 4
        self.assertEqual(judge("Software Engineer", body.replace("Python", "Ruby")).reason.bucket,
                         "insufficient_focus")

    def test_core_title_needs_no_buzzwords(self):
        body = "We build accounting software in Python. You will write clean code and review PRs. " * 4
        self.assertEqual(judge("Senior Python Developer", body).verdict, "match")

    def test_no_description(self):
        self.assertEqual(judge("ML Engineer", "").reason.bucket, "no_description")

    def test_phd(self):
        self.assertEqual(judge("ML Engineer", AI_BODY + " PhD required.").reason.bucket, "phd")
        self.assertEqual(judge("ML Engineer", AI_BODY + " PhD required.",
                               prof=profile(roles=Roles(focus=["ai_ml"], phd=True))).verdict, "match")

    def test_citizenship(self):
        body = AI_BODY + " Applications are open to nationals of OECD member countries only."
        self.assertEqual(judge("ML Engineer", body).reason.bucket, "citizenship")
        self.assertEqual(judge("ML Engineer", body, prof=profile(citizenships=["FR"])).verdict, "match")


if __name__ == "__main__":
    unittest.main()
