"""Tests for the AI features, run against local stand-in providers.

No network and no API key are needed. The stand-in server answers in each
provider's real reply format with whatever text the test sets, including
wrong and invented answers, to prove the checks reject them.

    python -m unittest discover -s tools/tests -v
"""
import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import sys
import tempfile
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


meeting = load("meeting-actions", "meeting_actions")
risk = load("risk-register", "risk_register")
lessons = load("lessons-learned", "lessons_learned")
cap = load("capacity-planner", "capacity_planner")
scope = load("scope-change", "scope_change")
status = load("status-report", "status_report")
room = load("control-room", "control_room")


def sample(folder, *name):
    return os.path.join(TOOLS, folder, "sample-data", *name)


class Stand(BaseHTTPRequestHandler):
    replies = {}       # provider -> text the "model" returns
    busy = {}          # provider -> how many times to answer "503 busy" first
    status = {}        # provider -> always answer with this HTTP status
    status_once = {}   # provider -> answer with this HTTP status one time
    seen = []          # (provider, lower-cased headers, body)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        provider = self.path.strip("/").split("/")[0]
        Stand.seen.append((provider, {k.lower(): v for k, v in self.headers.items()}, body, self.path))
        text = Stand.replies.get(provider)
        code = Stand.status.get(provider) or Stand.status_once.pop(provider, None)
        if code:
            self.send_response(code)
            self.end_headers()
            self.wfile.write(b'{"error": {"message": "refused"}}')
            return
        if Stand.busy.get(provider, 0) > 0:
            Stand.busy[provider] -= 1
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b'{"error": {"message": "high demand", "status": "UNAVAILABLE"}}')
            return
        if text is None:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"{}")
            return
        if provider == "claude":
            reply = {"content": [{"type": "text", "text": text}]}
        elif provider in ("openai", "nvidia", "tokenharbor"):
            reply = {"choices": [{"message": {"role": "assistant", "content": text}}]}
        else:
            reply = {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}}]}
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class WithProviders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Stand)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.saved = dict(os.environ)
        ai_assist._env_loaded = True          # never read a real .env during tests
        Stand.replies, Stand.seen, Stand.busy, Stand.status, Stand.status_once = {}, [], {}, {}, {}
        os.environ["PM_AI_RETRY_WAIT"] = "0"
        for name in ("PM_AI_MODEL", "PM_AI_BASE_URL", "PM_OPENAI_MODEL", "PM_GEMINI_MODEL", "PM_CLAUDE_MODEL"):
            os.environ.pop(name, None)
        os.environ.update(NO_PROXY="127.0.0.1", no_proxy="127.0.0.1",
                          OPENAI_API_KEY="k-openai", GEMINI_API_KEY="k-gemini", ANTHROPIC_API_KEY="k-claude",
                          PM_OPENAI_URL=self.base + "/openai",
                          PM_GEMINI_URL=self.base + "/gemini/{model}",
                          PM_CLAUDE_URL=self.base + "/claude",
                          PM_NVIDIA_URL=self.base + "/nvidia", PM_TOKENHARBOR_URL=self.base + "/tokenharbor")
        for name in ("NVIDIA_API_KEY", "TOKENHARBOR_API_KEY", "PM_NVIDIA_MODEL", "PM_TOKENHARBOR_MODEL"):
            os.environ.pop(name, None)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.saved)

    def quiet(self):
        return contextlib.redirect_stderr(io.StringIO())


class Layer(WithProviders):
    def test_gemini_request_and_reply(self):
        Stand.replies["gemini"] = "Gemini draft."
        self.assertEqual(ai_assist.draft("gemini", "facts"), "Gemini draft.")
        provider, headers, body, path = Stand.seen[0]
        self.assertEqual(headers["x-goog-api-key"], "k-gemini")
        self.assertEqual(body["contents"], [{"role": "user", "parts": [{"text": "facts"}]}])
        self.assertIn("systemInstruction", body)
        self.assertTrue(path.endswith("/gemini-3.5-flash"))

    def test_nvidia_uses_the_openai_format_with_its_own_key_and_model(self):
        os.environ["NVIDIA_API_KEY"] = "k-nvidia"
        Stand.replies["nvidia"] = "Nemotron draft."
        self.assertEqual(ai_assist.draft("nvidia", "facts"), "Nemotron draft.")
        provider, headers, body, path = Stand.seen[0]
        self.assertEqual(headers["authorization"], "Bearer k-nvidia")
        self.assertEqual(body["model"], "nvidia/nemotron-3-ultra-550b-a55b")
        self.assertEqual(body["messages"][1], {"role": "user", "content": "facts"})

    def test_token_harbor_needs_a_model_to_be_chosen(self):
        os.environ["TOKENHARBOR_API_KEY"] = "k-th"
        with self.assertRaises(ai_assist.AIError) as caught:
            ai_assist.draft("tokenharbor", "p")
        self.assertIn("PM_TOKENHARBOR_MODEL", str(caught.exception))
        self.assertEqual(Stand.seen, [])
        os.environ["PM_TOKENHARBOR_MODEL"] = "some/model"
        Stand.replies["tokenharbor"] = "Gateway draft."
        self.assertEqual(ai_assist.draft("tokenharbor", "p"), "Gateway draft.")
        self.assertEqual(Stand.seen[0][2]["model"], "some/model")

    def test_gemini_and_nvidia_cross_check(self):
        os.environ["NVIDIA_API_KEY"] = "k-nvidia"
        Stand.replies.update(gemini='{"n": 1}', nvidia='{"n": 2}')
        self.assertEqual(ai_assist.collect(ai_assist.providers_arg("gemini,nvidia"), "p"),
                         {"gemini": {"n": 1}, "nvidia": {"n": 2}})

    def test_model_can_be_set_per_provider(self):
        os.environ["PM_GEMINI_MODEL"] = "my-model"
        Stand.replies.update(gemini="x", openai="y")
        ai_assist.draft("gemini", "p")
        ai_assist.draft("openai", "p")
        self.assertTrue(Stand.seen[0][3].endswith("/my-model"))
        self.assertEqual(Stand.seen[1][2]["model"], "gpt-6.2-sol")

    def test_providers_argument(self):
        self.assertEqual(ai_assist.providers_arg("openai, gemini"), ["openai", "gemini"])
        self.assertEqual(ai_assist.providers_arg("OpenAI,openai"), ["openai"])
        self.assertEqual(set(ai_assist.providers_arg("all")), {"claude", "openai", "gemini"})
        with self.assertRaises(SystemExit):
            ai_assist.providers_arg("bard")
        for name in ("OPENAI_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY"):
            os.environ.pop(name)
        with self.assertRaises(SystemExit):
            ai_assist.providers_arg("all")

    def test_json_is_pulled_out_of_messy_replies(self):
        self.assertEqual(ai_assist.parse_json('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(ai_assist.parse_json('Here you go: {"a": [1, 2]} hope it helps'), {"a": [1, 2]})
        for bad in ("no json here", "[1, 2]", '{"a": '):
            with self.assertRaises(ai_assist.AIError):
                ai_assist.parse_json(bad)

    def test_collect_skips_a_failing_provider(self):
        Stand.replies["openai"] = '{"ok": true}'          # gemini has no reply set: HTTP 500
        with self.quiet():
            got = ai_assist.collect(["openai", "gemini"], "p")
        self.assertEqual(got, {"openai": {"ok": True}})

    def test_a_busy_provider_is_retried(self):
        os.environ["PM_GEMINI_MODEL"] = "only-model"
        Stand.replies["gemini"], Stand.busy["gemini"] = "Answered on the third try.", 2
        self.assertEqual(ai_assist.draft("gemini", "p"), "Answered on the third try.")
        self.assertEqual(len(Stand.seen), 3)

    def test_fallback_to_the_next_model_when_the_first_stays_busy(self):
        Stand.replies["gemini"], Stand.busy["gemini"] = "From the second model.", 2
        with self.quiet() as err:
            self.assertEqual(ai_assist.draft("gemini", "p"), "From the second model.")
        paths = [seen[3] for seen in Stand.seen]
        self.assertEqual([p.rsplit("/", 1)[1] for p in paths],
                         ["gemini-3.5-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"])
        self.assertEqual(ai_assist.last_used["gemini"], "gemini-3.5-flash-lite")
        self.assertIn("used gemini-3.5-flash-lite", err.getvalue())

    def test_model_list_from_env_is_tried_in_order_then_gives_up(self):
        os.environ["PM_GEMINI_MODEL"] = "first, second"
        Stand.replies["gemini"], Stand.busy["gemini"] = "never reached", 99
        with self.assertRaises(ai_assist.AIError) as caught:
            ai_assist.draft("gemini", "p")
        self.assertEqual([seen[3].rsplit("/", 1)[1] for seen in Stand.seen], ["first"] * 2 + ["second"] * 3)
        self.assertIn("(first)", str(caught.exception))
        self.assertIn("(second)", str(caught.exception))

    def test_a_refused_key_is_not_retried_or_passed_to_another_model(self):
        Stand.status["gemini"] = 403
        with self.assertRaises(ai_assist.AIError):
            ai_assist.draft("gemini", "p")
        self.assertEqual(len(Stand.seen), 1)

    def test_rate_limit_moves_to_the_next_model_at_once(self):
        Stand.replies["gemini"], Stand.status_once["gemini"] = "ok", 429
        with self.quiet():
            self.assertEqual(ai_assist.draft("gemini", "p"), "ok")
        self.assertEqual([seen[3].rsplit("/", 1)[1] for seen in Stand.seen], ["gemini-3.5-flash", "gemini-3.5-flash-lite"])

    def test_a_model_the_account_cannot_pay_for_gives_way_to_the_next(self):
        os.environ.update(TOKENHARBOR_API_KEY="k-th", PM_TOKENHARBOR_MODEL="paid-model, free-model")
        Stand.replies["tokenharbor"], Stand.status_once["tokenharbor"] = "From the free model.", 402
        with self.quiet():
            self.assertEqual(ai_assist.draft("tokenharbor", "p"), "From the free model.")
        self.assertEqual([seen[2]["model"] for seen in Stand.seen], ["paid-model", "free-model"])

    def test_retries_stop_after_three_attempts(self):
        os.environ["PM_GEMINI_MODEL"] = "only-model"
        Stand.replies["gemini"], Stand.busy["gemini"] = "never reached", 5
        with self.assertRaises(ai_assist.AIError) as caught:
            ai_assist.draft("gemini", "p")
        self.assertIn("HTTP 503", str(caught.exception))
        self.assertEqual(len(Stand.seen), 3)

    def test_grounded(self):
        source = "Daniel:  I'll put together the **category mapping** for both sites."
        self.assertTrue(ai_assist.grounded("I\u2019ll put together the category mapping", source))
        self.assertFalse(ai_assist.grounded("Daniel will hire two contractors", source))
        self.assertFalse(ai_assist.grounded("sites", source))        # too short to prove anything
        self.assertFalse(ai_assist.grounded(None, source))

    def test_numbers_not_in(self):
        report = "Budget 90,000. SPI 0.85. 3 overdue."
        self.assertEqual(ai_assist.numbers_not_in("SPI is 0.85 on a budget of 90000 with 3 overdue.", report), [])
        self.assertEqual(ai_assist.numbers_not_in("We are 15% behind and will overrun by 12,500.", report),
                         ["15", "12500"])

    def test_section_flags_invented_figures(self):
        Stand.replies["openai"] = "Status is RED with 3 overdue items and a 40% chance of slipping."
        out = ai_assist.section(["openai"], "Summary", "p", source="RED: 3 overdue, 1 blocked")
        self.assertIn("Check before sending", out)
        self.assertIn("40", out)
        Stand.replies["openai"] = "Status is RED with 3 overdue items."
        self.assertIn("every figure in this draft appears", ai_assist.section(["openai"], "S", "p", source="3 overdue"))

    def test_section_falls_back_to_the_next_provider(self):
        Stand.replies["gemini"] = "From Gemini."
        with self.quiet():
            out = ai_assist.section(["openai", "gemini"], "S", "p")
        self.assertIn("AI draft (gemini)", out)

    def test_env_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, ".env")
            with open(path, "w", encoding="utf-8") as f:
                f.write('# comment\nOPENAI_API_KEY="from-file"\nNEW_SETTING = value \nEMPTY=\nnot a setting\n')
            os.environ.pop("NEW_SETTING", None)
            ai_assist.load_env(path)
        self.assertEqual(os.environ["OPENAI_API_KEY"], "k-openai")     # the environment wins
        self.assertEqual(os.environ["NEW_SETTING"], "value")
        self.assertNotIn("EMPTY", os.environ)


class MeetingAI(WithProviders):
    def setUp(self):
        super().setUp()
        with open(sample("meeting-actions", "2027-01-21-call-transcript.md"), encoding="utf-8") as f:
            self.notes = f.read()
        self.result = meeting.parse(self.notes, dt.date(2000, 1, 1))

    def reply(self):
        return json.dumps({
            "decisions": [{"text": "Integration is done when ten alerts in a row create tickets",
                           "quote": "Let's go with ten in a row as the bar."}],
            "actions": [
                {"task": "Send the test-environment credentials", "owner": "Lena", "due_phrase": "tomorrow",
                 "quote": "I'll send the credentials over tomorrow."},
                {"task": "Prepare the category mapping for both sites", "owner": "Daniel", "due_phrase": "Monday",
                 "quote": "I'll put together the category mapping for both sites and share it Monday."},
                {"task": "Hire two contractors", "owner": "Arjun", "due_phrase": "Friday",
                 "quote": "Arjun agreed to hire two contractors by Friday."},
                {"task": "Find out who signs off the mapping", "owner": "Priya Nair", "due_phrase": "",
                 "quote": "Not sure. Let's find out."}],
            "questions": [{"text": "Who signs off the mapping?",
                           "quote": "Who signs off the mapping, field service or the customer?"}],
            "risks": [{"text": "Pilot sites use different ticket categories",
                       "quote": "the two pilot sites use different ticket categories"}]})

    def test_rules_alone_find_no_actions_in_a_transcript(self):
        self.assertEqual(self.result["actions"], [])

    def test_ai_items_are_added_only_when_the_quote_is_real(self):
        meeting.ai_merge(self.result, self.notes, {"openai": json.loads(self.reply())})
        tasks = [a["task"] for a in self.result["actions"]]
        self.assertEqual(len(tasks), 3)
        self.assertNotIn("Hire two contractors", tasks)                # invented: quote is not in the notes
        self.assertEqual(self.result["ai"]["rejected"], 1)

    def test_dates_are_computed_by_code_and_owners_are_checked(self):
        meeting.ai_merge(self.result, self.notes, {"openai": json.loads(self.reply())})
        a = {x["task"]: x for x in self.result["actions"]}
        self.assertEqual(a["Send the test-environment credentials"]["owner"], "Lena Fischer")
        self.assertEqual(a["Send the test-environment credentials"]["due"], dt.date(2027, 1, 22))
        self.assertEqual(a["Prepare the category mapping for both sites"]["due"], dt.date(2027, 1, 25))
        self.assertEqual(a["Find out who signs off the mapping"]["owner"], "")   # Priya is not in these notes

    def test_existing_items_are_confirmed_not_duplicated(self):
        before = len(self.result["questions"])
        meeting.ai_merge(self.result, self.notes, {"openai": json.loads(self.reply())})
        self.assertEqual(len(self.result["questions"]), before)
        self.assertTrue(any(q["found_by"] == ["rules", "openai"] for q in self.result["questions"]))

    def test_two_providers_agreeing_are_recorded(self):
        data = json.loads(self.reply())
        meeting.ai_merge(self.result, self.notes, {"openai": data, "gemini": json.loads(self.reply())})
        self.assertEqual(len(self.result["actions"]), 3)
        self.assertTrue(all(a["found_by"] == ["openai", "gemini"] for a in self.result["actions"]))
        self.assertIn("openai + gemini", meeting.render(self.result))

    def test_command_line_end_to_end(self):
        Stand.replies["openai"] = "```json\n" + self.reply() + "\n```"
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "s.md")
            with contextlib.redirect_stdout(io.StringIO()):
                meeting.main([sample("meeting-actions", "2027-01-21-call-transcript.md"), "--ai", "openai", "-o", out])
            with open(out, encoding="utf-8") as f:
                text = f.read()
        self.assertIn("| Found by |", text)
        self.assertIn("1 rejected because the quote was not in the notes", text)
        self.assertIn("Lena Fischer | 2027-01-22", text)

    def test_hedged_dates_are_marked_tentative(self):
        data = {"actions": [{"task": "Get the first alert through to a ticket", "owner": "Arjun", "due_phrase": "end of week",
                             "quote": "I can get the first alert through to a ticket, probably end of week."}]}
        meeting.ai_merge(self.result, self.notes, {"nvidia": data})
        text = meeting.render(self.result)
        self.assertIn("| Arjun Rao | 2027-01-22 (tentative) | nvidia |", text)
        self.assertIn("(2027-01-22, tentative)", text)

    def test_question_the_ai_does_not_list_as_open_is_flagged_and_left_out_of_the_message(self):
        data = {"questions": [{"text": "Who signs off the mapping?",
                               "quote": "Who signs off the mapping, field service or the customer?"}]}
        meeting.ai_merge(self.result, self.notes, {"nvidia": data})
        text = meeting.render(self.result)
        body, message = text.split("## Follow-up message")
        self.assertIn("ten alerts in a row create tickets? *(the AI did not list this as open", body)
        self.assertNotIn("ten alerts in a row", message)
        self.assertIn("Who signs off the mapping, field service or the customer?", message)

    def test_speaker_names_are_dropped_from_questions(self):
        texts = [q["text"] for q in self.result["questions"]]
        self.assertEqual(texts, ["Can we say the integration is done when ten alerts in a row create tickets?",
                                 "Who signs off the mapping, field service or the customer?"])

    def test_a_sentence_one_provider_files_under_the_wrong_heading_is_dropped(self):
        quote = "We can't change categories on our side before March."
        risk = {"risks": [{"text": "Vendor can't change categories before March", "quote": quote}]}
        both = {"risks": risk["risks"], "decisions": [{"text": "Vendor cannot change categories before March", "quote": quote}]}
        meeting.ai_merge(self.result, self.notes, {"gemini": risk, "nvidia": both})
        self.assertEqual(self.result["decisions"], [])
        self.assertEqual([r["found_by"] for r in self.result["risks"]], [["gemini", "nvidia"]])
        self.assertEqual(self.result["ai"]["misfiled"], 1)
        self.assertIn("1 dropped because more sources filed the same sentence under another heading",
                      meeting.render(self.result))

    def test_a_lone_item_with_no_rival_heading_is_kept(self):
        data = {"decisions": [{"text": "Ten in a row is the bar", "quote": "Let's go with ten in a row as the bar."}]}
        meeting.ai_merge(self.result, self.notes, {"nvidia": data})
        self.assertEqual(len(self.result["decisions"]), 1)
        self.assertEqual(self.result["ai"]["misfiled"], 0)
        self.assertEqual(self.result["decisions"][0]["text"][-1], ".")

    def test_garbage_reply_changes_nothing(self):
        meeting.ai_merge(self.result, self.notes, {"openai": {"actions": "none", "decisions": [1, None, {}]}})
        self.assertEqual(self.result["actions"], [])
        self.assertEqual(self.result["decisions"], [])


class RiskAI(WithProviders):
    def setUp(self):
        super().setUp()
        with open(sample("risk-register", "project-brief.md"), encoding="utf-8") as f:
            self.brief = f.read()
        with open(os.path.join(TOOLS, "risk-register", "risk_library.json"), encoding="utf-8") as f:
            self.a = risk.analyse(self.brief, json.load(f))
        self.good = {"risk": "Inconsistent device identifiers make the model learn from mismatched records.",
                     "category": "Data", "probability": 4, "impact": 5,
                     "quote": "We assume the service history export is complete and uses consistent device identifiers.",
                     "mitigation": "Reconcile identifiers on a sample before training.", "warning": "Join rate below 95%."}

    def test_verified_risk_is_added_scored_and_ranked(self):
        before = len(self.a["risks"])
        risk.ai_merge(self.a, self.brief, {"gemini": {"risks": [self.good]}})
        self.assertEqual(len(self.a["risks"]), before + 1)
        top = self.a["risks"][0]
        self.assertEqual((top["score"], top["level"], top["ref"]), (20, "High", "R1"))
        self.assertEqual(risk.source_of(top), "AI: gemini")
        self.assertEqual([r["ref"] for r in self.a["risks"]], [f"R{n}" for n in range(1, before + 2)])

    def test_invented_or_malformed_risks_are_rejected(self):
        bad = [dict(self.good, quote="The customer may cancel the contract."),
               dict(self.good, probability=9), dict(self.good, impact="high"), dict(self.good, risk=""), "nonsense"]
        before = len(self.a["risks"])
        risk.ai_merge(self.a, self.brief, {"openai": {"risks": bad}})
        self.assertEqual(len(self.a["risks"]), before)
        self.assertEqual(self.a["ai"]["rejected"], 5)

    def test_same_risk_from_two_providers_is_one_row(self):
        before = len(self.a["risks"])
        risk.ai_merge(self.a, self.brief, {"openai": {"risks": [self.good]}, "gemini": {"risks": [dict(self.good)]}})
        self.assertEqual(len(self.a["risks"]), before + 1)
        self.assertEqual(risk.source_of(self.a["risks"][0]), "AI: openai + gemini")
        self.assertIn("| Source |", risk.render(self.a, "T"))


class LessonsAI(WithProviders):
    def setUp(self):
        super().setUp()
        self.retros = lessons.load(sample("lessons-learned", "retros"))
        with open(os.path.join(TOOLS, "lessons-learned", "themes.json"), encoding="utf-8") as f:
            self.themes = json.load(f)
        self.lines = lessons.problem_lines(self.retros)
        self.office = next(n for n, _, line in self.lines if "office move" in line)
        self.demo = next(n for n, _, line in self.lines if "staging environment" in line)

    def test_ai_matches_change_the_counts(self):
        plain = lessons.analyse(self.retros, self.themes)
        replies = {"openai": {"assignments": [{"line": self.office, "themes": ["People stretched or unavailable"]}]}}
        extra = lessons.ai_assignments(self.retros, self.themes, replies)
        tuned = lessons.analyse(self.retros, self.themes, extra)
        count = lambda a: next(t["retros"] for t in a["themes"] if t["theme"] == "People stretched or unavailable")  # noqa: E731
        self.assertEqual((count(plain), count(tuned)), (1, 2))
        self.assertEqual(tuned["unmatched"], [])
        self.assertEqual(tuned["ai_added"], 1)

    def test_both_providers_must_agree(self):
        replies = {"openai": {"assignments": [{"line": self.office, "themes": ["People stretched or unavailable"]}]},
                   "gemini": {"assignments": [{"line": self.office, "themes": ["Estimates too optimistic"]}]}}
        self.assertEqual(lessons.ai_assignments(self.retros, self.themes, replies), {})

    def test_bad_lines_and_one_off_new_themes_are_ignored(self):
        replies = {"openai": {"assignments": [
            {"line": 999, "themes": ["Estimates too optimistic"]},
            {"line": self.office, "themes": ["Office logistics"]},
            {"line": self.demo, "themes": ["A theme name that is far too long to be useful"]},
            {"line": "x", "themes": ["Estimates too optimistic"]}, "junk"]}}
        self.assertEqual(lessons.ai_assignments(self.retros, self.themes, replies), {})

    def test_a_new_theme_needs_two_problems(self):
        replies = {"openai": {"assignments": [{"line": self.office, "themes": ["Logistics disruption"]},
                                              {"line": self.demo, "themes": ["logistics disruption"]}]}}
        extra = lessons.ai_assignments(self.retros, self.themes, replies)
        self.assertEqual(len(extra), 2)
        a = lessons.analyse(self.retros, self.themes, extra)
        self.assertIn("Logistics disruption", [t["theme"] for t in a["themes"]])


class CapacityAI(WithProviders):
    def setUp(self):
        super().setUp()
        self.people, self.allocs, self.off = cap.load(sample("capacity-planner"))
        self.a = cap.analyse(self.people, self.allocs, self.off, dt.date(2027, 1, 18), 6)
        self.good = {"from_person": "Dev A", "to_person": "Dev C", "project": "Platform support",
                     "days_per_week": 1, "start_week": "2027-01-18", "weeks": 3, "reason": "Dev C has room"}

    def check(self, **change):
        return cap.check_move(dict(self.good, **change), self.people, self.allocs, self.off, self.a["weeks"])

    def test_a_good_move_is_verified_with_its_effect(self):
        self.assertEqual(self.check(), ("Verified", "removes 3 of 12 over-allocated person-days"))

    def test_moves_that_do_not_add_up_are_rejected(self):
        self.assertIn("same team", self.check(to_person="QA B")[1])
        self.assertIn("not in people.csv", self.check(to_person="Dev Z")[1])
        self.assertIn("fewer than", self.check(days_per_week=3)[1])
        self.assertIn("over-allocate Dev C", self.check(project="Predictive maintenance pilot", days_per_week=4)[1])
        self.assertIn("does not reduce", self.check(from_person="Dev C", to_person="Dev B",
                                                     project="Customer portal upgrade", start_week="2027-02-15")[1])
        self.assertIn("missing a field", self.check(start_week="next week")[1])
        self.assertEqual(self.check(weeks=0)[0], "Rejected")

    def test_report_section(self):
        Stand.replies["openai"] = json.dumps({"moves": [self.good, dict(self.good, to_person="QA B")]})
        Stand.replies["gemini"] = json.dumps({"moves": [self.good]})
        text = cap.ai_moves(["openai", "gemini"], "report", self.people, self.allocs, self.off, self.a["weeks"])
        self.assertIn("| openai + gemini | **Verified** |", text)
        self.assertIn("| openai | **Rejected** |", text)

    def test_no_reply_adds_nothing(self):
        with self.quiet():
            self.assertEqual(cap.ai_moves(["openai"], "report", self.people, self.allocs, self.off, self.a["weeks"]), "")


class ScopeAndReports(WithProviders):
    def setUp(self):
        super().setUp()
        self.cal = {"overall": {"likely": 1.2, "cautious": 1.5},
                    "types": {"Feature": {"likely": 1.1, "cautious": 1.3, "based_on": "Feature", "sample": 6},
                              "Integration": {"likely": 1.5, "cautious": 1.6, "based_on": "Integration", "sample": 6}}}
        self.cr = {"id": "CR-1", "title": "Service manager dashboard",
                   "description": "Service managers need a dashboard showing open alerts."}

    def test_work_type_needs_a_valid_type_a_real_quote_and_agreement(self):
        Stand.replies["openai"] = '{"work_type": "Feature", "quote": "a dashboard showing open alerts"}'
        self.assertEqual(scope.ai_work_type(["openai"], self.cr, self.cal), "Feature")
        Stand.replies["gemini"] = '{"work_type": "Integration", "quote": "a dashboard showing open alerts"}'
        self.assertIsNone(scope.ai_work_type(["openai", "gemini"], self.cr, self.cal))
        Stand.replies["openai"] = '{"work_type": "Rocket science", "quote": "a dashboard"}'
        self.assertIsNone(scope.ai_work_type(["openai"], self.cr, self.cal))
        Stand.replies["openai"] = '{"work_type": "Feature", "quote": "connects to the billing system"}'
        self.assertIsNone(scope.ai_work_type(["openai"], self.cr, self.cal))

    def test_status_report_summary_is_figure_checked(self):
        Stand.replies["gemini"] = "Overall RED. 3 items are overdue and 1 is blocked. Expect a 2 week slip."
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "r.md")
            with contextlib.redirect_stdout(io.StringIO()):
                status.main([sample("status-report", "issues.csv"), "--as-of", "2027-01-15",
                             "--ai", "gemini", "-o", out])
            with open(out, encoding="utf-8") as f:
                text = f.read()
        self.assertIn("AI draft (gemini)", text)
        self.assertIn("every figure in this draft appears in the report above", text)

    def test_control_room_passes_ai_to_the_text_tools(self):
        path = sample("control-room", "project.json")
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        Stand.replies["openai"] = json.dumps({
            "actions": [{"task": "Chase the vendor for API access", "owner": "Arjun", "due_phrase": "Friday",
                         "quote": "the ticketing vendor has not confirmed API access for the test environment"}],
            "risks": []})
        r = room.gather(cfg, os.path.dirname(path), ["openai"])
        self.assertIn("Chase the vendor for API access", [a["task"] for a in r["actions"]])
        self.assertIn("ai", r["risks"])


if __name__ == "__main__":
    unittest.main()
