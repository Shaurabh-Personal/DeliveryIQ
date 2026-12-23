"""Tests for the four tools and the optional AI layer.

Run from the repository root:
    python -m unittest discover -s tools/tests -v

No network and no API key are needed: the AI layer is tested against a
small local stand-in server.
"""
import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import ai_assist  # noqa: E402


def load(folder, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(TOOLS, folder, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


status_report = load("status-report", "status_report")
meeting_actions = load("meeting-actions", "meeting_actions")
risk_register = load("risk-register", "risk_register")
scope_change = load("scope-change", "scope_change")


def sample(folder, name):
    return os.path.join(TOOLS, folder, "sample-data", name)


class StatusReport(unittest.TestCase):
    def setUp(self):
        self.a = status_report.analyse(status_report.load(sample("status-report", "issues.csv")),
                                       dt.date(2027, 1, 15))

    def test_counts(self):
        self.assertEqual((self.a["total"], self.a["done"]), (15, 4))
        self.assertEqual([i["key"] for i in self.a["overdue"]], ["DEMO-302", "DEMO-103", "DEMO-104"])
        self.assertEqual([i["key"] for i in self.a["blocked"]], ["DEMO-104"])

    def test_overall_status_is_red(self):
        self.assertEqual(self.a["overall"], "RED")

    def test_rag_rules(self):
        self.assertEqual(status_report.rag(0, 0, 5)[0], "GREEN")
        self.assertEqual(status_report.rag(1, 0, 5)[0], "AMBER")
        self.assertEqual(status_report.rag(3, 0, 20)[0], "RED")
        self.assertEqual(status_report.rag(0, 0, 0)[0], "GREEN")

    def test_workload_flags(self):
        report = status_report.render(self.a, "T")
        self.assertIn("| Dev A | 4 | 0 | 0 | Over 3 open items: rebalance |", report)
        self.assertIn("Needs an owner", report)


class MeetingActions(unittest.TestCase):
    def setUp(self):
        with open(sample("meeting-actions", "2027-01-14-steering-review.md"), encoding="utf-8") as f:
            self.r = meeting_actions.parse(f.read(), dt.date(2000, 1, 1))

    def test_actions_owners_and_dates(self):
        got = [(a["owner"], a["due"]) for a in self.r["actions"]]
        self.assertEqual(got, [("Daniel Kim", dt.date(2027, 1, 15)), ("Sam Lee", dt.date(2027, 1, 19)),
                               ("Arjun Rao", dt.date(2027, 1, 22)), ("Meera Iyer", dt.date(2027, 1, 22)),
                               ("", None)])

    def test_decisions_questions_risks(self):
        self.assertEqual(len(self.r["decisions"]), 2)
        self.assertEqual(len(self.r["questions"]), 2)
        self.assertEqual(len(self.r["risks"]), 2)

    def test_gaps_are_flagged(self):
        self.assertIn("action(s) 5 have no owner or no due date", meeting_actions.render(self.r))

    def test_relative_dates(self):
        thursday = dt.date(2027, 1, 14)
        cases = {"by Friday": dt.date(2027, 1, 15), "by Thursday": dt.date(2027, 1, 21),
                 "by tomorrow": dt.date(2027, 1, 15), "by end of week": dt.date(2027, 1, 15),
                 "by 3 Jan": dt.date(2028, 1, 3), "due 2027-02-01": dt.date(2027, 2, 1),
                 "by 31 Feb": None, "no date here": None}
        for text, want in cases.items():
            self.assertEqual(meeting_actions.resolve_due(text, thursday)[0], want, text)


class RiskRegister(unittest.TestCase):
    def setUp(self):
        with open(sample("risk-register", "project-brief.md"), encoding="utf-8") as f:
            self.text = f.read()
        with open(os.path.join(TOOLS, "risk-register", "risk_library.json"), encoding="utf-8") as f:
            self.lib = json.load(f)
        self.a = risk_register.analyse(self.text, self.lib)

    def test_ranked_by_score(self):
        scores = [r["score"] for r in self.a["risks"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual({r["id"] for r in self.a["risks"][:2]}, {"compliance", "fixed-date"})

    def test_every_risk_quotes_the_brief(self):
        for r in self.a["risks"]:
            self.assertIn(r["evidence"], " ".join(self.text.split()))

    def test_gaps_and_raid(self):
        self.assertIn("Budget", self.a["gaps"])
        self.assertEqual(len(self.a["assumptions"]), 1)
        self.assertEqual(len(self.a["dependencies"]), 1)

    def test_no_risks_in_unrelated_text(self):
        self.assertEqual(risk_register.analyse("The office picnic is on Saturday in the park.", self.lib)["risks"], [])

    def test_levels(self):
        self.assertEqual([risk_register.level(s) for s in (25, 15, 14, 8, 7, 1)],
                         ["High", "High", "Medium", "Medium", "Low", "Low"])


class ScopeChange(unittest.TestCase):
    def setUp(self):
        with open(sample("scope-change", "baseline.json"), encoding="utf-8") as f:
            self.base = json.load(f)
        with open(sample("scope-change", "change-request.json"), encoding="utf-8") as f:
            self.cr = json.load(f)

    def test_sample_recommends_swap(self):
        a = scope_change.analyse(self.base, self.cr)
        self.assertAlmostEqual(a["effort"], 9.5)
        self.assertEqual(a["days_left"], 12)
        self.assertEqual(a["recommendation"], "Swap scope")
        self.assertEqual([i["id"] for i in a["swap"]], ["DEMO-206", "DEMO-204"])

    def test_small_change_is_absorbed(self):
        self.base["team"]["people"] = 12
        a = scope_change.analyse(self.base, self.cr)
        self.assertEqual(a["recommendation"], "Absorb")

    def test_must_have_without_swap_moves_date(self):
        for i in self.base["backlog"]:
            i["priority"] = "must"
        a = scope_change.analyse(self.base, self.cr)
        self.assertEqual(a["recommendation"], "Move the date")
        self.assertGreater(a["new_date"], a["deadline"])
        self.assertLess(a["new_date"].weekday(), 5)

    def test_nice_to_have_is_deferred(self):
        self.cr["priority"] = "could"
        self.assertEqual(scope_change.analyse(self.base, self.cr)["recommendation"], "Defer")

    def test_working_days(self):
        self.assertEqual(scope_change.working_days(dt.date(2027, 1, 15), dt.date(2027, 1, 18)), 1)
        self.assertEqual(scope_change.add_working_days(dt.date(2027, 1, 15), 1), dt.date(2027, 1, 18))


class FakeProvider(BaseHTTPRequestHandler):
    seen = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        FakeProvider.seen.append(({k.lower(): v for k, v in self.headers.items()}, body))
        if self.path == "/claude":
            reply = {"content": [{"type": "text", "text": "Claude draft."}]}
        elif self.path == "/openai":
            reply = {"choices": [{"message": {"role": "assistant", "content": "OpenAI draft."}}]}
        else:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"{}")
            return
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class AILayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeProvider)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.saved = dict(os.environ)
        FakeProvider.seen.clear()
        os.environ.pop("PM_AI_MODEL", None)
        os.environ["PM_AI_RETRY_WAIT"] = "0"
        ai_assist._env_loaded = True          # never read a real .env during tests
        os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1"

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.saved)

    def test_off_by_default(self):
        self.assertEqual(ai_assist.section(None, "T", "p"), "")
        self.assertEqual(FakeProvider.seen, [])

    def test_claude_request_and_reply(self):
        os.environ.update(ANTHROPIC_API_KEY="test-key", PM_AI_BASE_URL=self.base + "/claude")
        out = ai_assist.section("claude", "Executive summary", "facts")
        self.assertIn("Claude draft.", out)
        self.assertIn("AI draft (claude). Review and edit before sharing.", out)
        headers, body = FakeProvider.seen[0]
        self.assertEqual(headers["x-api-key"], "test-key")
        self.assertEqual(body["messages"], [{"role": "user", "content": "facts"}])
        self.assertEqual(body["model"], "claude-haiku-5-5")

    def test_openai_request_and_reply(self):
        os.environ.update(OPENAI_API_KEY="test-key", PM_AI_BASE_URL=self.base + "/openai", PM_AI_MODEL="custom")
        self.assertEqual(ai_assist.draft("openai", "facts"), "OpenAI draft.")
        headers, body = FakeProvider.seen[0]
        self.assertEqual(headers["authorization"], "Bearer test-key")
        self.assertEqual(body["model"], "custom")

    def test_missing_key_and_server_error_do_not_break_the_tool(self):
        os.environ.pop("ANTHROPIC_API_KEY", None)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(ai_assist.section("claude", "T", "p"), "")
            os.environ.update(ANTHROPIC_API_KEY="k", PM_AI_BASE_URL=self.base + "/broken")
            self.assertEqual(ai_assist.section("claude", "T", "p"), "")
        self.assertIn("ANTHROPIC_API_KEY is not set", err.getvalue())
        self.assertIn("HTTP 500", err.getvalue())


if __name__ == "__main__":
    unittest.main()
