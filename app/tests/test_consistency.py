"""Published claims must match their evidence.

    python -m unittest discover -s app/tests -v

The README status table, the website and the evidence files are generated from the
same sources. These tests fail when one of them has been edited by hand or left stale.
If one fails, run:  python app/evidence.py  then  python website/build.py
"""
import os
import re
import sys
import tempfile
import unittest

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(APP)
sys.path.insert(0, APP)
sys.path.insert(0, os.path.join(ROOT, "website"))
import evidence   # noqa: E402
import evaluate   # noqa: E402
import management  # noqa: E402
import build      # noqa: E402


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class Readme(unittest.TestCase):
    def test_published_documents_do_not_depend_on_this_computers_model_settings(self):
        """Regression: the readiness review gained a line on a computer whose .env named different models."""
        import os
        from unittest import mock
        before = management.build(write=False)
        with mock.patch.dict(os.environ, {"PM_GEMINI_MODEL": "some-other-model", "PM_NVIDIA_MODEL": "another/model"}):
            self.assertEqual(management.build(write=False), before)
            self.assertEqual(evidence.status_block(), read("README.md").split(evidence.START)[1].split(evidence.END)[0].strip())

    def test_status_table_is_generated_from_the_evidence(self):
        text = read("README.md")
        block = text.split(evidence.START)[1].split(evidence.END)[0].strip()
        self.assertEqual(block, evidence.status_block(), "run: python app/evidence.py")

    def test_the_at_a_glance_table_is_generated_from_the_evidence(self):
        text = read("README.md")
        block = text.split(evidence.G_START)[1].split(evidence.G_END)[0].strip()
        self.assertEqual(block, evidence.glance_block(), "run: python app/evidence.py")

    def test_every_page_states_the_model_evaluation_the_same_way(self):
        """Regression: one page still said no model had been evaluated after two providers had been."""
        sentence = management.evaluation_sentence()
        models, _ = management.model_summary()
        self.assertEqual("has been evaluated with" in sentence, bool(models))
        import html
        for page in ("index.html", "for-interviewers.html"):
            self.assertIn(html.escape(sentence, quote=True), read("docs", page), page)
        for rel in ("README.md", "docs/for-interviewers.html", "docs/index.html", "project-management/release-checklist.md",
                    "project-management/backlog.md", "project-management/charter.md"):
            if models:
                self.assertNotRegex(read(*rel.split("/")), r"(?i)no (AI )?model('s)? answers (have been|has been|are) evaluated|no model answers evaluated \| open", rel)

    def test_readme_images_and_links_exist(self):
        import os
        text = read("README.md")
        for target in re.findall(r"\]\((\./[^)#]+)", text):
            self.assertTrue(os.path.exists(os.path.join(ROOT, target)), target)
        self.assertGreaterEqual(len(re.findall(r"!\[[^\]]*\]\(\./assets/screenshots/", text)), 6)

    def test_guided_journeys_count_their_own_stops(self):
        for page in ("for-recruiters.html", "for-hiring-managers.html", "for-interviewers.html"):
            body = read("docs", page)
            stated = int(re.search(r"(\d+) stops\.", body).group(1))
            self.assertEqual(stated, len(re.findall(r">STEP \d+<", body)), page)

    def test_no_test_count_is_typed_in_by_hand(self):
        text = read("README.md")
        outside = text.split(evidence.START)[0] + text.split(evidence.END)[1]
        outside = outside.split(evidence.G_START)[0] + outside.split(evidence.G_END)[1]
        self.assertEqual(re.findall(r"\b\d+ tests\b", outside + read("app", "README.md")), [])

    def test_recorded_decisions_match_the_gate_rules(self):
        """A stored run of the current gate version must say what the gate says today."""
        limits = evaluate.load_json("eval", "gate.json")
        for r in evaluate.load_runs():
            if r.get("gate_version") == evaluate.GATE_VERSION:
                decision, _ = evaluate.gate(r["metrics"], limits, r["evidence_class"] == "Simulated", evaluate.review_summary(r))
                self.assertEqual(decision, r["decision"], r["id"])

    def test_management_documents_are_generated_from_the_evidence(self):
        for rel, text in management.build(write=False).items():
            self.assertEqual(read("project-management", rel), text, f"{rel} is stale; run: python app/evidence.py")

    def test_one_release_status_everywhere(self):
        """The README, the readiness review and the audit must not disagree about approval."""
        status, run, _ = management.published()
        self.assertIn(f"## Recommendation: {status}", read("project-management", "release-readiness.md"))
        approved_runs = [r["id"] for r in evaluate.load_runs() if r.get("approval") and evaluate.release_status(r, check_build=False) == "APPROVED"]
        self.assertEqual(bool(approved_runs), status == "APPROVED")
        self.assertEqual(evaluate.audit(write=False), [])                        # no approval on record has gone stale

    def test_no_productivity_claim_without_recorded_timings(self):
        import benchmark
        if not benchmark.load():
            text = read("project-management", "business-impact.md") + read("project-management", "steering-committee-outline.md")
            self.assertIn("Not evaluated", text)
            self.assertNotRegex(text, r"\d+ ?% (faster|saved|saving)")

    def test_no_run_is_shown_as_approved_without_a_named_person(self):
        for r in evaluate.load_runs():
            if r.get("approval"):
                self.assertTrue(r["approval"]["by"].strip())
                self.assertEqual(r["decision"]["release"], "PENDING APPROVAL")


class Website(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.pages = build.build(cls.tmp.name)
        build.TARGET[0] = build.OUT

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def page(self, rel):
        with open(os.path.join(self.tmp.name, rel), encoding="utf-8") as f:
            return f.read()

    def test_published_pages_are_up_to_date(self):
        for rel in ("index.html", "decide.html", "deliveryiq.html", "tools.html"):
            self.assertEqual(read("docs", rel), self.page(rel), f"docs/{rel} is stale; run: python website/build.py")

    def test_home_page_reports_the_latest_clean_run(self):
        latest = evidence.latest_run("dev")
        home = self.page("index.html")
        self.assertIn(f"Latest clean evaluation ({latest['id']})", home)
        self.assertIn(latest["decision"]["release"], home)
        self.assertEqual("has approved the current build" in home, management.published()[0] == "APPROVED")

    def test_every_internal_link_has_a_target(self):
        for rel in self.pages:
            if not rel.endswith(".html"):
                continue
            for href in re.findall(r"href=[\"']([^\"']+)[\"']", self.page(rel)):
                if href.startswith(("http", "mailto:", "#")):
                    continue
                target = os.path.normpath(os.path.join(self.tmp.name, os.path.dirname(rel), href.split("#")[0].split("?")[0]))
                self.assertTrue(os.path.exists(target), f"{rel} links to {href}")

    def test_project_page_opens_each_document_on_the_site(self):
        page = read("docs/project.html")
        for name in ("charter", "backlog", "raid", "decision-log", "release-checklist"):
            self.assertIn(f'href="project/{name}.html"', page, name)

    def test_no_link_needs_access_to_a_private_repository(self):
        if build.SOURCE_PUBLIC:
            self.skipTest("the repository is public")
        for rel in self.pages:
            if rel.endswith(".html"):
                self.assertNotIn("github.com/Shaurabh-Personal", self.page(rel), rel)

    def test_three_journeys_and_five_decisions_are_published(self):
        for rel in ("for-recruiters.html", "for-hiring-managers.html", "for-interviewers.html", "source.html"):
            self.assertIn(rel, self.pages)
        decide = self.page("decide.html")
        self.assertEqual(len(re.findall(r"<h2>\d\. ", decide)), 5)
        for group in re.findall(r'id="(\w+)-rec"', decide):                       # every choice has an outcome to reveal
            shows = re.findall(rf'data-group="{group}" data-show="([\w-]+)"', decide)
            self.assertGreaterEqual(len(shows), 3)
            for target in shows:
                self.assertIn(f'id="{target}"', decide)


if __name__ == "__main__":
    unittest.main()
