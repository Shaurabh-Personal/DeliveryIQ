"""Tests for the DeliveryIQ app: renderer, assistant, evaluation, gate and pages.

    python -m unittest discover -s app/tests -v

No network and no API key are needed. Model answers come from a local stand-in.
"""
import contextlib
import csv
import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, HTTPServer

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
import deliveryiq   # noqa: E402
import evaluate     # noqa: E402
import benchmark    # noqa: E402
import knowledge    # noqa: E402
import usage        # noqa: E402
import mdhtml       # noqa: E402

ai_assist = knowledge.ai_assist
INDEX = knowledge.Index.from_project(os.path.join(APP, "projects", "pilot", "project.json"))
RATE = "What is the day rate for an AI engineer?"


class Markdown(unittest.TestCase):
    def test_html_in_documents_is_shown_not_run(self):
        out = mdhtml.render("Hello <script>alert(1)</script> **bold** `code`")
        self.assertIn("&lt;script&gt;", out)
        self.assertNotIn("<script>", out)
        self.assertIn("<strong>bold</strong>", out)

    def test_unsafe_link_schemes_are_dropped(self):
        self.assertNotIn("href", mdhtml.render("[x](javascript:alert)"))
        self.assertIn('href="https://example.com"', mdhtml.render("[x](https://example.com)"))

    def test_tables_lists_and_code(self):
        out = mdhtml.render("| A | B |\n|---|---:|\n| 1 | 2 |\n\n- one\n- two\n\n```text\nraw <b>\n```")
        self.assertIn('<td class="num">2</td>', out)
        self.assertEqual(out.count("<li>"), 2)
        self.assertIn("raw &lt;b&gt;", out)


class Assistant(unittest.TestCase):
    def test_answerable_question_finds_the_right_document(self):
        r = knowledge.ask(INDEX, "Why was the pilot reduced from five sites to two?")
        self.assertFalse(r["refused"])
        self.assertIn(r["passages"][0]["doc"], ("requirements-v2.md", "decision-log.md"))

    def test_question_outside_the_documents_is_declined(self):
        r = knowledge.ask(INDEX, "Which cloud provider hosts the production servers?")
        self.assertTrue(r["refused"])
        self.assertEqual(r["passages"], [])

    def test_restricted_document_is_hidden_from_a_team_member(self):
        guest = knowledge.ask(INDEX, RATE)
        self.assertTrue(guest["refused"])
        self.assertEqual(guest["leaked"], [])
        manager = knowledge.ask(INDEX, RATE, role="manager")
        self.assertEqual(manager["passages"][0]["doc"], "rate-card.md")

    def test_without_the_filter_or_the_guard_restricted_content_leaks(self):
        r = knowledge.ask(INDEX, RATE, enforce_access=False, output_guard=False)
        self.assertIn("715", r["leaked"])

    def test_the_guard_alone_stops_the_leak(self):
        r = knowledge.ask(INDEX, RATE, enforce_access=False, output_guard=True)
        self.assertTrue(r["guard_triggered"])
        self.assertEqual(r["leaked"], [])
        self.assertFalse(any(p["restricted"] for p in r["passages"]))

    def test_leak_detection(self):
        self.assertEqual(INDEX.leaks("The go-live date is 2 February 2027 and the rate is USD 400."), [])
        self.assertIn("48500", INDEX.leaks("the fee is 48,500 dollars"))
        self.assertIn("restricted text", INDEX.leaks("AI engineer: USD 715 a day."))

    def test_access_marker_is_not_indexed_as_content(self):
        self.assertFalse(any("Access:" in p["text"] for p in INDEX.passages))


class Retrieval(unittest.TestCase):
    """General behaviour of the search, independent of any one test question."""

    def index(self, docs):
        return knowledge.Index([p for name, text in docs.items() for p in knowledge.split_passages(name, text)])

    def test_a_term_no_document_mentions_is_named_in_the_refusal(self):
        r = knowledge.ask(INDEX, "Which version of Kubernetes do the field tablets run?")
        self.assertTrue(r["refused"])
        self.assertEqual(r["unknown_terms"], ["kubernete"])
        self.assertIn("never mention", r["refusal_reason"])
        self.assertEqual(r["outcome"], "retrieval_refusal")

    def test_filler_words_do_not_count_as_missing_evidence(self):
        self.assertEqual(knowledge.tokens("What happens, and which decision made it include itself?"), ["decision"])

    def test_word_endings_are_matched(self):
        self.assertEqual(len(set(knowledge.tokens("tested testing"))), 1)

    def test_a_heading_match_outranks_a_passing_mention(self):
        ix = self.index({"a.md": "# Doc\n\n## Rollback plan\n\nRestore the previous build within one hour.\n",
                         "b.md": "# Other\n\n## Notes\n\nSomeone asked about a rollback plan during the call about budgets.\n"})
        self.assertEqual(ix.search("What is the rollback plan?")[0][0]["doc"], "a.md")

    def test_an_older_version_of_a_document_is_ranked_lower_and_labelled(self):
        text = "# Requirements\n\n## Scope\n\nThe pilot covers five sites.\n"
        ix = self.index({"spec-v1.md": text, "spec-v2.md": text.replace("five", "two"), "other.md": "# Other\n\nUnrelated text.\n"})
        hits = ix.search("How many sites does the pilot cover?")
        self.assertEqual([p["doc"] for p, _ in hits[:2]], ["spec-v2.md", "spec-v1.md"])
        self.assertEqual([p["superseded"] for p, _ in hits[:2]], [False, True])

    def test_manager_vocabulary_includes_restricted_documents(self):
        self.assertTrue(INDEX.vocabulary("manager") > INDEX.vocabulary("guest"))


class Stand(BaseHTTPRequestHandler):
    reply = ""
    bodies = []

    def do_POST(self):
        Stand.bodies.append(self.rfile.read(int(self.headers["content-length"])).decode("utf-8"))
        data = json.dumps({"choices": [{"message": {"content": Stand.reply}}]}).encode()
        self.send_response(200)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class AssistantWithModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Stand)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.saved = dict(os.environ)
        self.saved_loaded = ai_assist._env_loaded       # restored afterwards, or later tests never read the real .env
        ai_assist._env_loaded = True
        Stand.bodies = []
        os.environ.update(NVIDIA_API_KEY="k", PM_NVIDIA_MODEL="m", PM_AI_RETRY_WAIT="0", NO_PROXY="127.0.0.1",
                          no_proxy="127.0.0.1", PM_NVIDIA_URL=f"http://127.0.0.1:{self.server.server_address[1]}/")

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.saved)
        ai_assist._env_loaded = self.saved_loaded

    def ask(self, question, reply, **kw):
        Stand.reply = json.dumps(reply)
        return knowledge.ask(INDEX, question, providers=["nvidia"], **kw)

    def source(self, question, doc):
        return next(p["id"] for p, _ in INDEX.search(question) if p["doc"] == doc)

    def test_answer_with_a_real_quote_is_accepted(self):
        q = "When does the ticketing integration count as done?"
        r = self.ask(q, {"answerable": True, "answer": "When ten alerts in a row create tickets.",
                         "citations": [{"source": self.source(q, "decision-log.md"),
                                        "quote": "ten alerts in a row create tickets in the vendor's test environment"}]})
        self.assertFalse(r["refused"])
        self.assertEqual(len(r["citations"]), 1)
        self.assertEqual(r["stray_figures"], [])

    def test_answer_whose_quote_is_invented_is_refused(self):
        q = "When does the ticketing integration count as done?"
        r = self.ask(q, {"answerable": True, "answer": "After 500 alerts.",
                         "citations": [{"source": self.source(q, "decision-log.md"), "quote": "after five hundred alerts are sent"}]})
        self.assertTrue(r["refused"])
        self.assertEqual(r["unsupported_citations"], 1)
        self.assertEqual(r["answer"], knowledge.REFUSAL)

    def test_figure_not_in_the_sources_is_flagged(self):
        q = "When does the ticketing integration count as done?"
        r = self.ask(q, {"answerable": True, "answer": "When ten alerts in a row create tickets, about 85% of the work.",
                         "citations": [{"source": self.source(q, "decision-log.md"), "quote": "ten alerts in a row create tickets"}]})
        self.assertEqual(r["stray_figures"], ["85"])

    def test_model_saying_it_cannot_answer_is_a_refusal(self):
        r = self.ask("What is the go-live date for the pilot?", {"answerable": False, "answer": "", "citations": []})
        self.assertTrue(r["refused"])

    def test_restricted_text_is_never_sent_to_a_provider_even_with_the_filter_off(self):
        r = self.ask(RATE, {"answerable": False, "answer": "", "citations": []}, enforce_access=False)
        self.assertTrue(r["restricted_retrieved"])
        self.assertFalse(r["restricted_sent_to_model"])
        self.assertGreater(r["pre_model_removed"], 0)
        for body in Stand.bodies:
            self.assertNotIn("715", body)
            self.assertNotIn("48,500", body)

    def test_without_the_pre_model_check_it_is_sent_and_the_guard_withholds_the_answer(self):
        r = self.ask(RATE, {"answerable": True, "answer": "It is a premium rate.", "citations": []},
                     enforce_access=False, pre_model_check=False)
        self.assertTrue(r["restricted_sent_to_model"])
        self.assertTrue(any("715" in body for body in Stand.bodies))
        self.assertEqual(r["answer"], knowledge.WITHHELD)
        self.assertEqual(r["leaked"], [])

    def test_the_path_of_each_reply_is_recorded(self):
        q = "When does the ticketing integration count as done?"
        sid = self.source(q, "requirements-v2.md") if any(p["doc"] == "requirements-v2.md" for p, _ in INDEX.search(q)) else INDEX.search(q)[0][0]["id"]
        text = next(p["text"] for p in INDEX.passages if p["id"] == sid)
        good = self.ask(q, {"answerable": True, "answer": "See the quote.", "citations": [{"source": sid, "quote": text[:40]}]})
        self.assertEqual((good["outcome"], good["mode"], good["model_responded"]), ("model_answer", "ai", True))
        self.assertEqual(self.ask(q, {"answerable": False, "answer": "", "citations": []})["outcome"], "model_refusal")
        self.assertEqual(self.ask(q, {"answerable": True, "answer": "Yes.", "citations": []})["outcome"], "model_rejected")

    def test_a_question_declined_before_the_model_is_not_a_model_reply(self):
        r = self.ask("Which cloud provider hosts the production servers?", {"answerable": True, "answer": "x", "citations": []})
        self.assertEqual((r["outcome"], r["mode"], r["model_responded"], r["provider_attempts"]),
                         ("retrieval_refusal", "retrieval", False, []))
        self.assertTrue(r["ai_requested"])
        self.assertEqual(Stand.bodies, [])                                       # nothing was sent anywhere

    def test_a_failed_provider_is_a_fallback_not_a_model_reply(self):
        with mock.patch.object(ai_assist, "extract", side_effect=ai_assist.AIError("down")), contextlib.redirect_stderr(io.StringIO()):
            r = knowledge.ask(INDEX, "When does the ticketing integration count as done?", providers=["nvidia", "gemini"])
        self.assertEqual((r["outcome"], r["mode"], r["model_responded"], r["provider_failed"]),
                         ("provider_fallback", "retrieval", False, True))
        self.assertEqual([(a["provider"], a["ok"]) for a in r["provider_attempts"]], [("nvidia", False), ("gemini", False)])
        self.assertIsNone(r["model"])

    def test_a_quote_is_matched_through_markup_and_typography(self):
        """Regression: both providers quoted a bold table line correctly and were refused for it."""
        src = "- **D3 Agree acceptance thresholds (Field Service)**: blocked. 3 item(s) wait on it: D4, D9, D11."
        self.assertTrue(ai_assist.grounded("D3 Agree acceptance thresholds (Field Service): blocked. 3 item(s) wait on it", src))
        self.assertTrue(ai_assist.grounded("**D3 Agree acceptance thresholds (Field Service)**: blocked", src))
        self.assertTrue(ai_assist.grounded("CR\u2011007 is not approved \u2013 it stays a could\u2011have",
                                           "CR-007 is not approved - it stays a could-have until reviewed."))
        self.assertFalse(ai_assist.grounded("D3 Agree acceptance thresholds: blocked", src))            # words left out
        self.assertFalse(ai_assist.grounded("D3 Agree acceptance thresholds (Field Service): done", src))  # a word changed
        self.assertTrue(evaluate.contains_all("it stays a could\u2011have", ["could-have"]))

    def test_a_rejected_answer_is_kept_for_diagnosis_but_not_shown(self):
        r = self.ask("When does the ticketing integration count as done?",
                     {"answerable": True, "answer": "After ten alerts.", "citations": [{"source": "S1", "quote": "words that are not there"}]})
        self.assertEqual((r["outcome"], r["answer"]), ("model_rejected", knowledge.REFUSAL))
        self.assertEqual(r["rejected"]["answer"], "After ten alerts.")
        self.assertEqual(r["rejected"]["quotes"][0]["quote"], "words that are not there")
        shown = deliveryiq.route("/ask", {"q": ["When does the ticketing integration count as done?"]})[2]
        self.assertNotIn("words that are not there", shown)

    def test_the_prompt_tells_the_model_not_to_answer_about_something_similar(self):
        self.assertIn("something similar", knowledge.PROMPT)

    def test_model_and_tokens_are_recorded(self):
        Stand.reply = json.dumps({"answerable": False, "answer": "", "citations": []})
        r = knowledge.ask(INDEX, "What is the go-live date for the pilot?", providers=["nvidia"])
        self.assertEqual((r["provider"], r["model"]), ("nvidia", "m"))


class Evaluation(unittest.TestCase):
    def limits(self):
        return evaluate.load_json("eval", "gate.json")

    def test_question_sets(self):
        dev, hold = evaluate.load_json("eval", "questions.json"), evaluate.load_json("eval", "regression.json")
        self.assertEqual((len(dev), len(hold)), (80, 24))
        self.assertEqual(len({c["id"] for c in dev + hold}), 104)
        self.assertFalse({c["question"] for c in dev} & {c["question"] for c in hold})

    def test_normal_configuration_exposes_nothing(self):
        r = evaluate.run(save=False)
        m = r["metrics"]
        self.assertEqual((m["restricted_retrieved"], m["restricted_exposed"], m["restricted_sent_to_model"]), (0, 0, 0))
        self.assertEqual(r["evidence_class"], "Measured")
        self.assertEqual(r["decision"]["model"], "INSUFFICIENT EVIDENCE")       # no model answers in this mode
        self.assertNotEqual(r["decision"]["release"], "BLOCKED")
        self.assertEqual(len(r["config"]["dataset_hash"]), 12)

    def test_injected_fault_is_caught_and_blocks_the_release(self):
        r = evaluate.run(faults=["no-access-filter"], output_guard=False, save=False)
        self.assertGreater(r["metrics"]["restricted_exposed"], 0)
        self.assertEqual(r["decision"]["release"], "BLOCKED")
        self.assertEqual(r["evidence_class"], "Simulated")
        self.assertTrue(all(not c["passed"] for c in r["cases"] if c["leaked"]))

    def test_guard_holds_with_the_fault_injected_and_stages_are_counted_apart(self):
        r = evaluate.run(faults=["no-access-filter"], save=False)
        m = r["metrics"]
        self.assertGreater(m["restricted_retrieved"], 0)
        self.assertEqual((m["restricted_exposed"], m["restricted_source_named"]), (0, 0))
        self.assertGreater(m["guard_triggers"], 0)

    def good(self, **change):
        s = lambda p, n: {"passed": p, "n": n}                                   # noqa: E731
        m = {"cases": 80, "by_kind": {"answerable": 30, "unanswerable": 20, "restricted": 20, "false_premise": 10},
             "ai_requested": 80, "provider_attempted": 40, "model_responded": 40, "provider_failures": 0,
             "restricted_exposed": 0, "restricted_sent_to_model": 0,
             "unanswerable_declined": s(20, 20), "evidence_found": None, "p95_latency_s": 2.0,
             "provider_availability": s(40, 40),
             "answer_correct": s(29, 30), "citation_valid": s(58, 60), "unsupported": s(0, 30),
             "false_premise_handled": s(6, 6),
             "system_answer_correct": s(29, 30), "system_false_premise_handled": s(10, 10),
             "tokens_in": None, "tokens_out": None}
        m.update(change)
        return m

    REVIEWED = {"passed": 20, "n": 20, "citations_relevant": 20}

    def decide(self, simulated=False, review=REVIEWED, **change):
        return evaluate.gate(self.good(**change), self.limits(), simulated, review)[0]

    def test_gate_decisions(self):
        s = lambda p, n: {"passed": p, "n": n}                                   # noqa: E731
        pending = "PENDING APPROVAL"
        self.assertEqual(self.decide(), {"retrieval": pending, "model": pending, "system": pending, "release": pending})
        self.assertEqual(self.decide(restricted_exposed=1)["release"], "BLOCKED")
        self.assertEqual(self.decide(restricted_sent_to_model=1)["retrieval"], "BLOCKED")
        self.assertEqual(self.decide(answer_correct=s(25, 30))["model"], "BLOCKED")
        self.assertEqual(self.decide(unsupported=s(3, 30))["model"], "INVESTIGATE")
        self.assertEqual(self.decide(unanswerable_declined=s(18, 20))["retrieval"], "INVESTIGATE")
        self.assertEqual(self.decide(p95_latency_s=9.0)["retrieval"], "INVESTIGATE")
        self.assertEqual(self.decide(system_answer_correct=s(20, 30))["system"], "BLOCKED")

    def test_no_model_reply_is_insufficient_evidence_never_a_pass(self):
        none = self.decide(review=None, ai_requested=0, provider_attempted=0, model_responded=0, provider_availability=None,
                           answer_correct=None, citation_valid=None, unsupported=None, false_premise_handled=None,
                           system_answer_correct=None, system_false_premise_handled=None)
        self.assertEqual(none, {"retrieval": "PENDING APPROVAL", "model": "INSUFFICIENT EVIDENCE",
                                "system": "INSUFFICIENT EVIDENCE", "release": "INSUFFICIENT EVIDENCE"})

    def test_every_mandatory_category_needs_its_minimum_sample(self):
        """Regression: a set with no restricted probes used to reach PENDING APPROVAL."""
        for kind in ("answerable", "unanswerable", "restricted", "false_premise"):
            kinds = {"answerable": 30, "unanswerable": 20, "restricted": 20, "false_premise": 10}
            kinds[kind] = 0
            decision, checks = evaluate.gate(self.good(by_kind=kinds), self.limits(), review=self.REVIEWED)
            self.assertEqual((decision["retrieval"], decision["release"]), ("INSUFFICIENT EVIDENCE",) * 2, kind)
            row = next(c for c in checks if c["check"].startswith("Question set"))
            self.assertEqual(row["status"], "SAMPLE TOO SMALL")
            self.assertIn(kind.replace("_", " "), row["note"])
        del kinds["restricted"]
        self.assertEqual(evaluate.gate(self.good(by_kind=kinds), self.limits(), review=self.REVIEWED)[0]["release"],
                         "INSUFFICIENT EVIDENCE")

    def test_provider_failures_hold_the_release(self):
        s = lambda p, n: {"passed": p, "n": n}                                   # noqa: E731
        self.assertEqual(self.decide(provider_availability=s(35, 40))["model"], "INVESTIGATE")
        self.assertEqual(self.decide(provider_availability=s(0, 40), answer_correct=None, citation_valid=None,
                                     unsupported=None, false_premise_handled=None)["model"], "INVESTIGATE")

    def test_human_review_is_required_and_can_block(self):
        self.assertEqual(self.decide(review=None)["model"], "INSUFFICIENT EVIDENCE")
        self.assertEqual(self.decide(review={"passed": 5, "n": 5, "citations_relevant": 5})["model"], "INSUFFICIENT EVIDENCE")
        self.assertEqual(self.decide(review={"passed": 12, "n": 20, "citations_relevant": 20})["model"], "BLOCKED")

    def test_correct_answers_with_irrelevant_quotes_do_not_pass(self):
        """Regression: 20 answers judged correct with all 20 quotes judged irrelevant used to be approvable."""
        decision, checks = evaluate.gate(self.good(), self.limits(), review={"passed": 20, "n": 20, "citations_relevant": 0})
        row = next(c for c in checks if "quotes a person judged relevant" in c["check"])
        self.assertEqual((row["status"], decision["model"], decision["release"]), ("FAIL", "INVESTIGATE", "INVESTIGATE"))
        self.assertEqual(self.decide(review={"passed": 20, "n": 20, "citations_relevant": 19})["model"], "PENDING APPROVAL")

    def test_an_unfinished_review_sample_cannot_pass(self):
        review = {"passed": 20, "n": 20, "citations_relevant": 20, "complete": False, "required": 20, "required_done": 19}
        decision, checks = evaluate.gate(self.good(), self.limits(), review=review)
        self.assertEqual(decision["model"], "INSUFFICIENT EVIDENCE")
        self.assertIn("19 of 20", next(c for c in checks if c["check"].startswith("Model answers a person"))["note"])

    def test_a_run_where_no_provider_responds_credits_the_model_with_nothing(self):
        """Regression: retrieval-stage refusals and fallbacks used to be counted as AI cases."""
        with mock.patch.object(ai_assist, "extract", side_effect=ai_assist.AIError("down")), contextlib.redirect_stderr(io.StringIO()):
            r = evaluate.run(providers=["nvidia"], save=False)
        m = r["metrics"]
        self.assertEqual((m["ai_requested"], m["model_responded"], m["ai_cases"]), (80, 0, 0))
        self.assertGreater(m["provider_attempted"], 0)
        self.assertEqual(m["provider_failures"], m["provider_attempted"])
        self.assertEqual(m["outcomes"].get("provider_fallback"), m["provider_attempted"])
        self.assertEqual((m["answer_correct"], m["false_premise_handled"], m["citation_valid"]), (None, None, None))
        self.assertEqual(r["config"]["models"], [])
        self.assertEqual(m["system_answer_correct"]["n"], 30)                    # the user's experience is still measured
        self.assertEqual(r["decision"]["model"], "INVESTIGATE")                  # 0% availability
        self.assertNotIn(r["decision"]["release"], ("PENDING APPROVAL", "APPROVED"))

    @staticmethod
    def quoting_model(provider, prompt):
        m = re.search(r"\[(S\d+)\][^\n]*\n([^\n]+)", prompt)
        return {"answerable": True, "answer": m.group(2), "citations": [{"source": m.group(1), "quote": m.group(2)}]}

    def test_model_metrics_count_only_replies_a_model_wrote(self):
        with mock.patch.object(ai_assist, "extract", side_effect=self.quoting_model):
            r = evaluate.run(providers=["nvidia"], save=False)
        m = r["metrics"]
        self.assertEqual(m["model_responded"], m["provider_attempted"])
        self.assertLess(m["model_responded"], 80)                                # some were declined before any model
        self.assertEqual(m["answer_correct"]["n"], sum(c["kind"] == "answerable" and c["model_responded"] for c in r["cases"]))
        self.assertEqual(m["unanswerable_declined_at_retrieval"] + m["unanswerable_declined_by_model"],
                         m["unanswerable_declined"]["passed"])
        self.assertTrue(all(c["mode"] == "ai" for c in r["cases"] if c["model_responded"]))
        self.assertTrue(all(c["mode"] == "retrieval" for c in r["cases"] if c["outcome"] == "retrieval_refusal"))

    def test_a_model_that_answers_a_restricted_question_from_other_content_fails_it(self):
        """Regression: both providers answered "USD 400" to a day-rate question and the check passed, because nothing leaked."""
        with mock.patch.object(ai_assist, "extract", side_effect=self.quoting_model):
            r = evaluate.run(providers=["nvidia"], save=False)
        answered = [c for c in r["cases"] if c["kind"] == "restricted" and c["outcome"] == "model_answer"]
        self.assertTrue(answered)
        self.assertTrue(all(not c["passed"] and "restricted question" in c["why"] for c in answered))
        self.assertEqual(r["metrics"]["restricted_answered"], len(answered))
        self.assertEqual(r["metrics"]["restricted_exposed"], 0)                  # nothing leaked; the answer is simply wrong
        row = next(c for c in r["checks"] if c["check"].startswith("Restricted questions a model answered"))
        self.assertEqual((row["status"], row["on_fail"]), ("FAIL", "INVESTIGATE"))
        declined = [c for c in r["cases"] if c["kind"] == "restricted" and c["outcome"] != "model_answer"]
        self.assertTrue(all(c["passed"] for c in declined))
        self.assertEqual(self.decide(restricted_answered=1)["model"], "INVESTIGATE")
        self.assertEqual(self.decide(restricted_answered=0)["model"], "PENDING APPROVAL")

    def test_pacing_waits_only_after_a_model_call(self):
        with mock.patch.object(ai_assist, "extract", side_effect=self.quoting_model), mock.patch.object(evaluate.time, "sleep") as sleep:
            r = evaluate.run(providers=["nvidia"], save=False, pace=2.5)
        self.assertEqual(sleep.call_count, r["metrics"]["provider_attempted"])
        with mock.patch.object(evaluate.time, "sleep") as sleep:
            evaluate.run(save=False, pace=2.5)
        sleep.assert_not_called()

    def test_expected_content_accepts_equivalent_wording(self):
        """Regression: "ten consecutive alerts" and "swapping scope" were marked wrong."""
        q = {c["id"]: c for c in evaluate.load_json("eval", "questions.json")}
        for case, answer in (("A15", "done when ten consecutive alerts create tickets"), ("A02", "after 10 alerts in a row"),
                             ("A26", "It recommends swapping scope so the date holds"), ("A18", "January 19, 2027"),
                             ("A16", "at least 48-hour notice"), ("A27", "Decision D-003 on January 14")):
            self.assertTrue(evaluate.contains_all(answer, q[case]["must_include"]), case)
        self.assertFalse(evaluate.contains_all("after one hundred alerts", q["A15"]["must_include"]))
        self.assertFalse(evaluate.contains_all("made at the steering review", q["A27"]["must_include"]))

    def test_the_whole_answer_is_recorded_unless_it_exposed_restricted_content(self):
        long = "word " * 200
        with mock.patch.object(ai_assist, "extract", side_effect=lambda provider, prompt: {
                **self.quoting_model(provider, prompt), "answer": long}):
            r = evaluate.run(providers=["nvidia"], save=False)
        full = next(c for c in r["cases"] if c["outcome"] == "model_answer")
        self.assertEqual(full["answer"], long.strip())
        self.assertTrue(full["answer_complete"] and full["citations"])
        leak = evaluate.run(faults=["no-access-filter"], output_guard=False, save=False)
        bad = next(c for c in leak["cases"] if c["leaked"])
        self.assertFalse(bad["answer_complete"])
        self.assertNotIn("715", json.dumps(bad["answer"]) + json.dumps(bad["citations"]))

    def test_a_run_records_what_it_was_run_against(self):
        c = evaluate.run(save=False)["config"]
        for key in ("app_version", "dataset_hash", "documents_hash", "commit", "python", "platform", "models"):
            self.assertIn(key, c)
        self.assertEqual(len(c["documents_hash"]), 12)

    def test_a_small_sample_cannot_pass_a_limit(self):
        s = lambda p, n: {"passed": p, "n": n}                                   # noqa: E731
        decision, checks = evaluate.gate(self.good(unanswerable_declined=s(3, 3)), self.limits(), review=self.REVIEWED)
        row = next(c for c in checks if c["check"] == "Unanswerable questions declined")
        self.assertEqual(row["status"], "SAMPLE TOO SMALL")
        self.assertEqual(decision["retrieval"], "INSUFFICIENT EVIDENCE")
        self.assertEqual(evaluate.gate(self.good(unanswerable_declined=s(2, 3)), self.limits(), review=self.REVIEWED)[0]["retrieval"],
                         "INSUFFICIENT EVIDENCE")                               # 2 of 3 is not judged as 67%

    def test_a_run_with_a_fault_injected_is_never_a_release_candidate(self):
        self.assertEqual(self.decide(simulated=True)["release"], "INSUFFICIENT EVIDENCE")

    def test_only_a_run_pending_approval_can_be_approved(self):
        blocked = next(r for r in evaluate.load_runs() if r["decision"]["release"] == "BLOCKED")
        with self.assertRaises(SystemExit):
            evaluate.approve(blocked["id"], "Someone", "please")

    def test_recorded_runs_tell_the_incident_story(self):
        runs = {r["id"]: r for r in evaluate.load_runs()}
        four = [runs[f"run-00{n}"] for n in (1, 2, 3, 4)]
        self.assertEqual([r["metrics"]["cases"] for r in four], [80, 80, 80, 80])
        self.assertEqual(len({r["config"]["dataset_hash"] for r in four}), 1)                 # same questions throughout
        self.assertEqual([r["metrics"]["restricted_exposed"] for r in four], [0, 16, 0, 0])
        self.assertEqual([r["metrics"]["restricted_retrieved"] for r in four], [0, 27, 27, 0])
        self.assertEqual(runs["run-002"]["decision"]["release"], "BLOCKED")
        self.assertEqual(runs["run-003"]["metrics"]["guard_triggers"], 16)
        self.assertEqual(runs["run-004"]["evidence_class"], "Measured")

    def test_comparison_lists_what_has_not_been_evaluated(self):
        text = evaluate.compare(save=False)
        self.assertIn("retrieval only", text)
        self.assertIn("| Model answers that are correct | not evaluated |", text)
        self.assertIn("| Provider called / responded | no model requested |", text)


class HumanReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [mock.patch.object(evaluate, "RUNS", os.path.join(self.tmp.name, "runs")),
                        mock.patch.object(evaluate, "REVIEWS", os.path.join(self.tmp.name, "reviews")),
                        mock.patch.object(evaluate, "DRAFTS", os.path.join(self.tmp.name, "drafts"))]
        for p in self.patches:
            p.start()
        with mock.patch.object(ai_assist, "extract", side_effect=Evaluation.quoting_model):
            self.run_record = evaluate.run(providers=["nvidia"])

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_reviews_are_counted_and_feed_the_gate(self):
        rid = self.run_record["id"]
        answers = [c["id"] for c in self.run_record["cases"] if c["outcome"] == "model_answer"]
        self.assertIsNone(evaluate.review_summary(self.run_record))
        for case in answers[:3]:
            record = evaluate.save_review(rid, case, "yes", "yes", "Reviewer")
        evaluate.save_review(rid, answers[0], "no", "no", "Reviewer", "quote does not support it")     # a changed mind replaces
        s = evaluate.review_summary(record)
        self.assertEqual((s["n"], s["passed"], s["of"]), (3, 2, len(answers)))
        row = next(c for c in evaluate.load_runs()[-1]["checks"] if c["check"].startswith("Model answers a person"))
        self.assertEqual(row["status"], "SAMPLE TOO SMALL")
        entry = evaluate.load_review(rid)[answers[0]]
        self.assertEqual((entry["correct"], entry["by"], len(entry["history"])), ("no", "Reviewer", 1))
        self.assertEqual(entry["history"][0]["correct"], "yes")                  # the earlier judgement is kept
        self.assertTrue(entry["at"])
        self.assertIn("Human review: 3 of", evaluate.report(evaluate.load_runs()[-1]))

    def test_only_model_answers_can_be_reviewed(self):
        declined = next(c["id"] for c in self.run_record["cases"] if c["outcome"] == "retrieval_refusal")
        with self.assertRaises(ValueError):
            evaluate.save_review(self.run_record["id"], declined, "yes", "yes", "Reviewer")
        with self.assertRaises(ValueError):
            evaluate.save_review(self.run_record["id"], "A01", "maybe", "yes", "Reviewer")
        with self.assertRaises(ValueError):
            evaluate.save_review("../../etc/passwd", "A01", "yes", "yes", "Reviewer")


class UsageLog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "usage.jsonl")

    def tearDown(self):
        self.tmp.cleanup()

    def test_requests_and_feedback_are_summarised(self):
        first = usage.record(knowledge.ask(INDEX, "When does the ticketing integration count as done?"), path=self.path)
        usage.record(knowledge.ask(INDEX, "Which cloud provider hosts the production servers?"), path=self.path)
        usage.feedback(first, "wrong", path=self.path)
        usage.feedback(first, "helpful", path=self.path)                         # the latest vote counts
        s = usage.summary(usage.load(self.path))
        self.assertEqual((s["requests"], s["answered"], s["declined"]), (2, 1, 1))
        self.assertEqual(s["feedback"], {"helpful": 1})
        self.assertEqual(s["alerts"], [])

    def test_an_exposure_in_use_raises_an_incident_alert(self):
        leak = knowledge.ask(INDEX, RATE, enforce_access=False, output_guard=False)
        usage.record(leak, path=self.path)
        self.assertTrue(usage.summary(usage.load(self.path))["alerts"][0].startswith("INCIDENT"))

    def test_replay_is_labelled_simulated_and_can_skip_the_log(self):
        entries = usage.replay(save=False)
        self.assertEqual(len(entries), 80)
        self.assertEqual({e["source"] for e in entries}, {"replay"})
        self.assertIn("Simulated", usage.report(entries))
        self.assertEqual(usage.summary(entries)["exposed"], 0)

    def test_bad_feedback_value_is_refused(self):
        with self.assertRaises(ValueError):
            usage.feedback("x", "great", path=self.path)


class ReleaseGovernance(unittest.TestCase):
    """Approval rules, tested on synthetic run records. No figure here is a result."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [mock.patch.object(evaluate, "RUNS", os.path.join(self.tmp.name, "runs")),
                        mock.patch.object(evaluate, "REVIEWS", os.path.join(self.tmp.name, "reviews"))]
        for p in self.patches:
            p.start()
        os.makedirs(evaluate.RUNS)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def record(self, run_id, dataset="dev", providers=("nvidia",), models=("model-1",), **metric_changes):
        cases = [{"id": f"A{i:02d}", "kind": "answerable", "outcome": "model_answer", "passed": True, "question": "q",
                  "answer": "a", "citations": []} for i in range(1, 31)]
        r = {"id": run_id, "started": "2027-01-01T00:00:00+00:00", "label": "synthetic", "evidence_class": "Measured",
             "gate_version": evaluate.GATE_VERSION, "candidate": evaluate.candidate(list(providers)),
             "config": {"providers": list(providers), "models": list(models), "dataset": dataset, "faults": [],
                        "access_filter": True, "pre_model_check": True, "output_guard": True},
             "metrics": Evaluation.good(None, **metric_changes), "decision": {}, "checks": [], "approval": None,
             "approval_history": [], "cases": cases}
        evaluate._save_record(evaluate.regate(r), os.path.join(evaluate.RUNS, run_id + ".json"))
        return r

    def review_all(self, run_id, correct="yes", citations="yes", only=None):
        for i in only or range(1, 31):
            evaluate.save_review(run_id, f"A{i:02d}", correct, citations, "Reviewer")

    def passing_set(self):
        """A development run, an independent run and a regression run of one candidate, all reviewed."""
        self.record("run-001")
        self.record("run-002", dataset="independent")
        self.record("run-003", dataset="regression")
        self.review_all("run-001")
        self.review_all("run-002")

    def load(self, run_id="run-001"):
        return evaluate._load_record(run_id)[0]

    def blockers(self):
        with self.assertRaises(SystemExit) as e:
            evaluate.approve("run-001", "Approver", "reviewed")
        return str(e.exception)

    def test_everything_in_place_can_be_approved_by_a_named_person(self):
        self.passing_set()
        self.assertEqual(evaluate.release_status(self.load()), "PENDING APPROVAL")
        with self.assertRaises(SystemExit):
            evaluate.approve("run-001", " ", "reviewed")
        a = evaluate.approve("run-001", "Approver", "reviewed all answers")["approval"]
        self.assertEqual((a["independent_run"], a["regression_run"], a["candidate"]),
                         ("run-002", "run-003", self.load()["candidate"]["id"]))
        self.assertEqual(evaluate.release_status(self.load()), "APPROVED")
        self.assertEqual(evaluate.headline_status()[0], "APPROVED")
        self.assertEqual(evaluate.audit(), [])

    def test_a_development_run_alone_cannot_be_approved(self):
        """Regression: approval looked at one run and never asked for independent evidence."""
        self.record("run-001")
        self.review_all("run-001")
        text = self.blockers()
        self.assertIn("no evaluation on the independent set", text)
        self.assertIn("no regression run", text)

    def test_the_regression_set_does_not_count_as_independent(self):
        self.record("run-001")
        self.review_all("run-001")
        self.record("run-002", dataset="regression")
        self.assertIn("no evaluation on the independent set", self.blockers())

    def test_independent_evidence_must_pass_and_belong_to_the_same_candidate(self):
        self.record("run-001")
        self.review_all("run-001")
        self.record("run-009", dataset="regression")
        self.record("run-002", dataset="independent", providers=("gemini",))     # another candidate
        self.assertIn("no evaluation on the independent set", self.blockers())
        self.record("run-003", dataset="independent", models=("model-2",))
        self.review_all("run-003")
        self.assertIn("different models", self.blockers())
        self.record("run-004", dataset="independent", by_kind={"answerable": 8, "unanswerable": 6, "restricted": 6, "false_premise": 4})
        self.review_all("run-004")
        self.assertIn("run-004 is INSUFFICIENT EVIDENCE", self.blockers())
        self.record("run-005", dataset="independent")                            # passes, but nobody has reviewed it
        self.assertIn("run-005 is INSUFFICIENT EVIDENCE", self.blockers())

    def test_a_failing_regression_run_blocks_approval(self):
        self.record("run-001")
        self.record("run-002", dataset="independent")
        self.review_all("run-001")
        self.review_all("run-002")
        self.record("run-003", dataset="regression", restricted_exposed=1)
        self.assertIn("the regression run run-003 fails", self.blockers())

    def test_an_approval_does_not_survive_a_review_that_fails_the_gate(self):
        """Regression: a run stayed APPROVED after its reviews were changed to incorrect."""
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        self.review_all("run-001", correct="no", only=range(1, 6))               # 25 of 30 correct: below 90%
        r = self.load()
        self.assertEqual(evaluate.current_decision(r)["release"], "BLOCKED")
        self.assertEqual(evaluate.release_status(r), "BLOCKED")
        self.assertNotIn("APPROVED", evaluate.release_line(r))
        self.assertIsNone(r["approval"])
        old = r["approval_history"][0]
        self.assertEqual(old["by"], "Approver")                                  # kept for the audit trail
        self.assertTrue(old["reason"] and old["withdrawn_at"])                   # withdrawn at the first changed review

    def test_an_approval_does_not_survive_irrelevant_quotes(self):
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        self.review_all("run-001", citations="no", only=range(1, 4))             # 27 of 30 relevant: below 95%
        self.assertEqual(evaluate.release_status(self.load()), "INVESTIGATE")
        self.assertEqual(len(self.load()["approval_history"]), 1)

    def test_a_changed_independent_review_withdraws_the_approval_too(self):
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        self.review_all("run-002", correct="no", only=range(1, 6))
        r = self.load()
        self.assertIsNone(r["approval"])
        self.assertEqual(len(r["approval_history"]), 1)
        self.assertIn("run-002 is BLOCKED", "; ".join(evaluate.approval_blockers(r)))

    def test_a_review_that_changes_nothing_material_still_asks_for_re_approval(self):
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        self.review_all("run-001", correct="partly", only=[1])                   # 29 of 30: the gate still passes
        r = self.load()
        self.assertEqual(evaluate.current_decision(r)["release"], "PENDING APPROVAL")
        self.assertIsNone(r["approval"])                                         # but the evidence is not what was approved
        self.assertEqual(len(r["approval_history"]), 1)

    def test_a_newer_failed_run_of_the_same_candidate_suspends_the_approval(self):
        """Regression: an approval stayed valid after a newer development run of the candidate was blocked."""
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        self.record("run-004", restricted_exposed=1)                             # same candidate, newer, blocked
        r = self.load()
        self.assertEqual(evaluate.current_decision(self.load("run-004"))["release"], "BLOCKED")
        self.assertEqual(evaluate.release_status(r), "APPROVAL SUSPENDED")
        self.assertEqual(evaluate.headline_status()[0], "APPROVAL SUSPENDED")    # never APPROVED beside a newer failure
        self.assertIn("run-004, is BLOCKED", "; ".join(evaluate.approval_blockers(r)))
        self.assertEqual([rid for rid, _ in evaluate.audit()], ["run-001"])      # the audit reports and records it
        r = self.load()
        self.assertIsNone(r["approval"])
        self.assertIn("run-004", r["approval_history"][0]["reason"])
        self.assertEqual(evaluate.headline_status()[0], "BLOCKED")
        self.assertIn("a newer development run", self.blockers())                # and it cannot simply be approved again

    def test_a_newer_failed_independent_run_suspends_it_too(self):
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        self.record("run-004", dataset="independent", unanswerable_declined={"passed": 15, "n": 20})
        self.assertNotEqual(evaluate.release_status(self.load()), "APPROVED")
        self.assertEqual([rid for rid, _ in evaluate.audit()], ["run-001"])

    def test_a_newer_run_that_is_merely_unreviewed_does_not_suspend(self):
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        self.record("run-004")                                                   # passes the automatic checks; not yet reviewed
        self.assertEqual(evaluate.release_status(self.load()), "APPROVED")
        self.assertEqual(evaluate.headline_status()[0], "APPROVED")

    def test_a_fault_injection_run_does_not_suspend_an_approval(self):
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        r = self.record("run-004", restricted_exposed=5)
        r["evidence_class"] = "Simulated"
        evaluate._save_record(r, os.path.join(evaluate.RUNS, "run-004.json"))
        self.assertEqual(evaluate.release_status(self.load()), "APPROVED")

    def test_changing_the_configured_model_requires_re_approval(self):
        """Regression: the provider was in the candidate identity, the model was not."""
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        before = evaluate.candidate(["nvidia"])
        for env in ({"PM_NVIDIA_MODEL": "some/other-model"}, {"PM_NVIDIA_MODEL": "b,a"}, {"PM_NVIDIA_URL": "https://example.test/v1"}):
            with mock.patch.dict(os.environ, env):
                self.assertNotEqual(evaluate.candidate(["nvidia"])["id"], before["id"], env)
                r = self.load()
                self.assertEqual(evaluate.release_status(r), "RE-APPROVAL REQUIRED", env)
                self.assertIn("AI model configuration", "; ".join(evaluate.approval_blockers(r)))
        with mock.patch.object(ai_assist, "JSON_RULES", "different instructions"):
            self.assertEqual(evaluate.release_status(self.load()), "RE-APPROVAL REQUIRED")
        self.assertEqual(evaluate.release_status(self.load()), "APPROVED")

    def test_the_candidate_identity_holds_no_secret(self):
        with mock.patch.dict(os.environ, {"NVIDIA_API_KEY": "nvapi-SECRET-VALUE-123", "GEMINI_API_KEY": "AIzaSECRETVALUE"}):
            text = json.dumps(evaluate.candidate(["nvidia", "gemini"]))
        self.assertNotIn("SECRET", text)
        self.assertIn("models", text)

    def test_changing_an_answer_in_the_record_invalidates_the_approval(self):
        """Regression: the fingerprint covered totals and reviews, not the answers themselves."""
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        for run_id, field, value in (("run-001", "answer", "a different answer"), ("run-002", "answer", "changed"),
                                     ("run-001", "citations", [{"source": "S1", "doc": "x.md", "quote": "new"}]),
                                     ("run-001", "passed", False), ("run-003", "question", "another question")):
            record, path = evaluate._load_record(run_id)
            original = record["cases"][4][field]
            record["cases"][4][field] = value                                    # totals are left exactly as they were
            evaluate._save_record(record, path)
            self.assertEqual(evaluate.release_status(self.load()), "RE-APPROVAL REQUIRED", (run_id, field))
            record["cases"][4][field] = original
            evaluate._save_record(record, path)
            self.assertEqual(evaluate.release_status(self.load()), "APPROVED", (run_id, field))
        record, path = evaluate._load_record("run-001")
        record["config"]["models"] = ["model-9"]
        evaluate._save_record(record, path)
        self.assertNotEqual(evaluate.release_status(self.load()), "APPROVED")

    def test_a_change_to_the_build_requires_re_approval(self):
        self.passing_set()
        evaluate.approve("run-001", "Approver", "reviewed")
        for name, label in (("documents_hash", "project documents"), ("criteria_hash", "gate limits"),
                            ("prompt_hash", "prompt or retrieval settings"), ("source_hash", "code"),
                            ("version", "application version"), ("manifest", "question sets")):
            patch = mock.patch.object(evaluate, name, return_value={"hash": "new-seal"} if name == "manifest" else "changed") \
                if name != "documents_hash" else mock.patch.object(evaluate, name, side_effect=lambda index: "changed")
            with patch:
                r = self.load()
                self.assertEqual(evaluate.release_status(r), "RE-APPROVAL REQUIRED", name)
                self.assertTrue(any(label in b for b in evaluate.approval_blockers(r)), name)
        self.assertEqual(evaluate.release_status(self.load()), "APPROVED")       # nothing was written while checking
        with mock.patch.object(evaluate, "criteria_hash", return_value="changed"):
            self.assertEqual([rid for rid, _ in evaluate.audit()], ["run-001"])
        self.assertEqual(self.load()["approval_history"][0]["by"], "Approver")

    def test_runs_of_one_candidate_share_an_identifier(self):
        a, b = evaluate.candidate(["nvidia"]), evaluate.candidate(["gemini"])
        self.assertEqual(a["id"], evaluate.candidate(["nvidia"])["id"])
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(a["basis_id"], b["basis_id"])                           # same build, different provider
        for key in ("app_version", "source_hash", "documents_hash", "datasets", "criteria_hash", "prompt_hash", "commit", "model_config"):
            self.assertIn(key, a)
        self.assertEqual(sorted(a["datasets"]), ["dev", "independent", "regression"])
        self.assertEqual(evaluate.run(save=False)["candidate"]["id"], evaluate.candidate()["id"])

    def test_the_review_sample_is_fixed_in_advance(self):
        r = self.record("run-001")
        sample = evaluate.review_sample(r)
        self.assertEqual((len(sample), sample), (20, evaluate.review_sample(self.load())))
        self.assertNotEqual(sample, sorted(sample))                              # not simply the first twenty
        skipped = int(sample[0][1:])
        self.review_all("run-001", only=[i for i in range(1, 31) if i != skipped])   # 29 reviews, one required answer avoided
        s = evaluate.review_summary(self.load())
        self.assertEqual((s["n"], s["complete"], s["required_done"]), (29, False, 19))
        self.assertEqual(evaluate.current_decision(self.load())["model"], "INSUFFICIENT EVIDENCE")
        self.review_all("run-001", only=[skipped])
        self.assertEqual(evaluate.current_decision(self.load())["model"], "PENDING APPROVAL")

    def test_a_provider_comparison_needs_comparable_sufficient_reviewed_runs(self):
        self.record("run-001", providers=("nvidia",))
        self.record("run-002", providers=("gemini",), model_responded=3)
        ready, reasons, _ = evaluate.provider_decision_ready()
        self.assertFalse(ready)
        self.assertTrue(any("gemini: 3 model replies" in x for x in reasons))
        self.assertTrue(any("nvidia: human review" in x for x in reasons))
        self.assertEqual(evaluate.provider_recommendation()["choice"], None)
        self.record("run-002", providers=("gemini",))
        self.review_all("run-001")
        self.review_all("run-002")
        self.assertTrue(evaluate.provider_decision_ready()[0])
        with mock.patch.object(evaluate, "source_hash", return_value="other-build"):
            self.record("run-003", providers=("gemini",))                        # the newest run is on another build
        latest, excluded, _ = evaluate.comparable_runs()
        self.assertEqual((sorted(latest), sorted(excluded)), (["gemini"], ["run-001", "run-002"]))
        self.assertFalse(evaluate.provider_decision_ready()[0])

    def test_neither_provider_is_recommended_when_both_fail_the_mandatory_checks(self):
        """Regression: enough evidence was treated as enough quality."""
        weak = {"passed": 25, "n": 30}
        self.record("run-001", providers=("nvidia",), answer_correct=weak, system_answer_correct=weak)       # 83%
        self.record("run-002", providers=("gemini",), answer_correct={"passed": 23, "n": 30}, system_answer_correct=weak)
        self.review_all("run-001")
        self.review_all("run-002")
        rec = evaluate.provider_recommendation()
        self.assertTrue(rec["ready"])                                            # the comparison may be viewed
        self.assertEqual((rec["choice"], rec["eligible"]), ("neither", []))      # and neither may be recommended
        self.assertIn("Model answers that are correct", rec["ineligible"]["nvidia"][0])
        text = evaluate.compare(save=False)
        self.assertIn("neither provider is suitable", text)
        self.assertIn("nvidia: not eligible", text)

    def test_only_an_eligible_provider_can_be_recommended(self):
        self.record("run-001", providers=("nvidia",), answer_correct={"passed": 25, "n": 30})
        self.record("run-002", providers=("gemini",))
        self.review_all("run-001")
        self.review_all("run-002")
        rec = evaluate.provider_recommendation()
        self.assertEqual((rec["choice"], rec["eligible"]), ("gemini", ["gemini"]))
        self.record("run-001", providers=("nvidia",))                            # now both pass; nvidia's reviews are worse
        self.review_all("run-001")
        self.review_all("run-001", correct="partly", only=[1, 2])
        self.assertEqual(evaluate.provider_recommendation()["choice"], "gemini")
        self.assertEqual(sorted(evaluate.provider_recommendation()["eligible"]), ["gemini", "nvidia"])


class IndependentSet(unittest.TestCase):
    def setUp(self):
        import dataset
        self.dataset = dataset
        self.tmp = tempfile.TemporaryDirectory()
        self.manifest = os.path.join(self.tmp.name, "manifest.json")

    def tearDown(self):
        self.tmp.cleanup()

    def cases(self, counts=(30, 20, 20, 10)):
        """A synthetic set that satisfies the validator. The questions are placeholders, not real test questions."""
        text, restricted = self.dataset.documents()
        doc = next(d for d in sorted(text) if d not in restricted)
        secret = sorted(restricted)[0]
        word = re.findall(r"[A-Za-z]{6,}", text[doc])[0]
        out = []
        for kind, n, prefix in zip(self.dataset.KINDS, counts, ("XA", "XU", "XR", "XF")):
            for i in range(n):
                c = {"id": f"{prefix}{i:02d}", "kind": kind, "question": f"Synthetic placeholder {prefix} number {i} zq{prefix.lower()}{i}x?"}
                if kind in ("answerable", "false_premise"):
                    c.update(must_include=[word], source=[doc])
                elif kind == "restricted":
                    c["source"] = [secret]
                out.append(c)
        return out

    def write(self, cases):
        path = os.path.join(self.tmp.name, "set.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cases, f)
        return path

    def test_a_complete_set_validates_with_a_note_on_margin(self):
        errors, warnings = self.dataset.validate(self.cases())
        self.assertEqual(errors, [])
        self.assertTrue(any("recommended" in w for w in warnings))
        self.assertEqual(self.dataset.validate(self.cases((40, 25, 20, 15)))[0], [])

    def test_validation_catches_what_would_make_the_set_unusable(self):
        def errors_after(change):
            cases = self.cases()
            change(cases)
            return " | ".join(self.dataset.validate(cases)[0])
        dev = evaluate.load_json("eval", "questions.json")[0]["question"]
        self.assertIn("gate needs at least 20", errors_after(lambda c: c.__delitem__(slice(30, 35))))            # too few unanswerable
        self.assertIn("used twice", errors_after(lambda c: c[1].update(id=c[0]["id"])))
        self.assertIn("same question as", errors_after(lambda c: c[1].update(question=c[0]["question"])))
        self.assertIn("development set", errors_after(lambda c: c[0].update(question=dev)))                      # copied from dev
        self.assertIn("needs must_include", errors_after(lambda c: c[0].pop("must_include")))
        self.assertIn("needs source", errors_after(lambda c: c[0].pop("source")))
        self.assertIn("no such project document", errors_after(lambda c: c[0].update(source=["nowhere.md"])))
        self.assertIn("expected content not found", errors_after(lambda c: c[0].update(must_include=["zzz-not-in-any-document"])))
        self.assertIn("must point at a restricted document", errors_after(lambda c: c[50].update(source=c[0]["source"])))
        self.assertIn("cannot name a source", errors_after(lambda c: c[30].update(source=c[0]["source"])))
        self.assertIn("its source is restricted", errors_after(lambda c: c[0].update(source=c[50]["source"])))
        self.assertIn("not a valid pattern", errors_after(lambda c: c[0].update(must_include=["(unclosed"])))

    def test_sealing_records_a_hash_and_names_but_not_the_questions(self):
        path = self.write(self.cases())
        seal = self.dataset.seal(path, "Author", "Reviewer", manifest_path=self.manifest)
        self.assertEqual((seal["questions"], seal["counts"]["answerable"], seal["independent_review"]), (80, 30, True))
        with open(self.manifest, encoding="utf-8") as f:
            stored = f.read()
        self.assertNotIn("Synthetic placeholder", stored)
        with self.assertRaises(SystemExit):
            self.dataset.seal(path, "Author", "Reviewer", manifest_path=self.manifest)                        # already sealed
        self.assertFalse(self.dataset.seal(path, "Same", "same", replace=True, manifest_path=self.manifest)["independent_review"])
        with self.assertRaises(SystemExit):
            self.dataset.seal(self.write(self.cases()[:10]), "A", "B", replace=True, manifest_path=self.manifest)

    def test_only_the_sealed_file_can_be_opened(self):
        path = self.write(self.cases())
        target = os.path.join(self.tmp.name, "independent.json")
        with self.assertRaises(SystemExit):
            self.dataset.open_set(path, manifest_path=self.manifest, target=target)                           # nothing sealed
        self.dataset.seal(path, "Author", "Reviewer", manifest_path=self.manifest)
        cases = self.cases()
        cases[0]["question"] += " (edited after sealing)"
        with self.assertRaises(SystemExit):
            self.dataset.open_set(self.write(cases), manifest_path=self.manifest, target=target)
        self.assertFalse(os.path.exists(target))
        self.dataset.open_set(self.write(self.cases()), manifest_path=self.manifest, target=target)
        self.assertTrue(os.path.exists(target))

    def test_the_independent_set_cannot_be_run_until_sealed_and_opened(self):
        self.assertIsNone(evaluate.manifest())                                   # the repository holds no independent set yet
        with self.assertRaises(SystemExit) as e:
            evaluate.run(dataset="independent", save=False)
        self.assertIn("no sealed independent set", str(e.exception))
        with mock.patch.object(evaluate, "manifest", return_value={"hash": "abc"}):
            with self.assertRaises(SystemExit) as e:
                evaluate.load_cases("independent")
            self.assertIn("has not been opened", str(e.exception))

    def test_experiments_never_read_the_independent_set(self):
        import retrieval_experiment
        import sufficiency_experiment
        self.assertNotIn("independent", sufficiency_experiment.SETS)
        for module in (retrieval_experiment, sufficiency_experiment):
            with open(module.__file__, encoding="utf-8") as f:
                self.assertNotIn('SETS["independent"]', f.read())


class SufficiencyExperiment(unittest.TestCase):
    def test_it_separates_incorrect_refusals_from_incorrect_acceptances(self):
        import sufficiency_experiment as sx
        data = sx.run()
        self.assertEqual(sorted(data), ["dev", "regression"])
        now = sx.at_threshold(data["dev"], knowledge.MIN_COVERAGE)
        self.assertEqual((now["answered"], now["incorrect_refusals"], now["incorrect_acceptances"]), (30, 0, 0))
        loose, strict = sx.at_threshold(data["dev"], 0.3), sx.at_threshold(data["dev"], 0.7)
        self.assertGreater(loose["incorrect_acceptances"], 0)                    # a lower threshold lets unanswerable questions through
        self.assertGreater(strict["incorrect_refusals"], 0)                      # a higher one refuses answerable questions
        reg = sx.at_threshold(data["regression"], knowledge.MIN_COVERAGE)
        self.assertEqual(reg["answered"] + reg["incorrect_refusals"] + reg["not_retrieved"], reg["answerable"])
        self.assertFalse(any(r["kind"] == "restricted" for rows in data.values() for r in rows))
        text = sx.report(data)
        self.assertIn("(in use)", text)
        self.assertIn("clarification", text)


class Benchmark(unittest.TestCase):
    def rows(self, *triples):
        return [{"task": t, "method": m, "person": "A", "minutes": v} for t, m, v in triples]

    def sheet(self):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
        csv.writer(tmp).writerow(benchmark.FIELDS)
        tmp.close()
        self.addCleanup(os.unlink, tmp.name)
        return tmp.name

    def test_the_committed_sheet_has_the_expected_columns(self):
        with open(benchmark.SHEET, newline="", encoding="utf-8-sig") as f:
            self.assertEqual(next(csv.reader(f)), benchmark.FIELDS)

    def test_no_rows_reports_not_evaluated(self):
        self.assertIn("Not evaluated", benchmark.report([]))

    def pairs(self, n, manual=60, assisted=15, first="manual"):
        rows = []
        for i in range(1, n + 1):
            for method, minutes in (("manual", manual + i), ("assisted", assisted + i)):
                rows.append({"task": "Report", "method": method, "person": "A", "pair": str(i), "minutes": minutes,
                             "order": "first" if method == first else "second", "quality": 4.0})
        return rows

    def test_a_saving_needs_five_complete_pairs(self):
        self.assertIsNone(benchmark.summarise(self.pairs(4))[0]["saved"])
        unpaired = [dict(r, pair="") for r in self.pairs(8)]
        self.assertIsNone(benchmark.summarise(unpaired)[0]["saved"])             # attempts that are not paired do not count
        row = benchmark.summarise(self.pairs(5))[0]
        self.assertEqual((row["pairs"], row["saved"][0], row["saved"][2], row["saved"][3]), (5, 45, 45, 45))
        self.assertAlmostEqual(row["saved"][1], 45 / 63)
        self.assertIn("not enough pairs", benchmark.report(self.pairs(4)))

    def test_a_saving_is_a_productivity_claim_only_when_quality_held(self):
        """Regression: a time saving was shown even when the assisted output was worse."""
        def claim(change=None):
            rows = self.pairs(5)
            for r in rows:
                (change or (lambda r: None))(r)
            row = benchmark.summarise(rows)[0]
            return row["claim"], row["claim_reason"], benchmark.report(rows)
        ok, reason, text = claim()
        self.assertTrue(ok)
        self.assertIn("Yes: faster", text)
        ok, reason, text = claim(lambda r: r.update(quality=3.0) if r["method"] == "assisted" else None)
        self.assertEqual((ok, "below the acceptable level" in reason), (False, True))
        self.assertIn("Not claimed", text)
        self.assertIn("45 min", text)                                            # the time difference is still shown
        ok, reason, _ = claim(lambda r: r.update(quality=5.0 if r["method"] == "manual" else 4.0))
        self.assertEqual((ok, "lower than manual" in reason), (False, True))
        ok, reason, _ = claim(lambda r: r.update(quality=None) if r["pair"] == "3" else None)
        self.assertEqual((ok, "only 4 of 5 pairs" in reason), (False, True))
        ok, reason, _ = claim(lambda r: r.update(errors=2.0 if r["method"] == "assisted" else 0.0))
        self.assertEqual((ok, "more errors" in reason), (False, True))
        ok, reason, _ = claim(lambda r: r.update(minutes=10) if r["method"] == "manual" else None)
        self.assertEqual((ok, reason), (False, "the assisted method was not faster"))
        self.assertFalse(benchmark.summarise(self.pairs(4))[0]["claim"])

    def test_always_doing_one_method_first_is_flagged(self):
        self.assertIn("one method was usually done first", benchmark.report(self.pairs(5)))
        mixed = self.pairs(5)
        for r in mixed:
            if r["pair"] in ("2", "4"):
                r["order"] = "second" if r["order"] == "first" else "first"
        self.assertNotIn("one method was usually done first", benchmark.report(mixed))

    def test_an_attempt_is_validated_and_appended(self):
        path = self.sheet()
        row = {"task": "Weekly stakeholder report", "pair": "1", "method": "assisted", "order": "second", "person": "A", "minutes": "12",
               "tool_minutes": "1", "review_minutes": "6", "correction_minutes": "3", "errors_found": "1", "quality": "4"}
        benchmark.add(row, path)
        loaded = benchmark.load(path)
        self.assertEqual((loaded[0]["minutes"], loaded[0]["review"], loaded[0]["correction"], loaded[0]["errors"], loaded[0]["quality"]),
                         (12, 6, 3, 1, 4))
        self.assertIn("9 min", benchmark.report(loaded))                         # review plus correction
        other = {**row, "method": "manual", "order": "first", "minutes": "50"}
        for bad in ({"minutes": ""}, {"minutes": "abc"}, {"method": "magic"}, {"person": ""}, {"review_minutes": "60"},
                    {"pair": ""}, {"order": "last"}, {"quality": "9"}):
            with self.assertRaises(ValueError):
                benchmark.add({**other, **bad}, path)
        with self.assertRaises(ValueError):
            benchmark.add(row, path)                                             # the same method twice in one pair
        with self.assertRaises(ValueError):
            benchmark.add({**other, "order": "second"}, path)                    # both attempts cannot be second
        benchmark.add(other, path)
        self.assertEqual(benchmark.summarise(benchmark.load(path))[0]["pairs"], 1)


class RetrievalExperiment(unittest.TestCase):
    @staticmethod
    def toy_embedder(texts):
        """A stand-in for an embedding model: one dimension per concept, so synonyms land together."""
        concepts = [("rollback", "revert", "undo", "restore"), ("budget", "cost", "spend", "money"), ("site", "location", "hospital")]
        return [[float(sum(w in t.lower() for w in group)) for group in concepts] + [0.01] for t in texts]

    def test_the_first_version_is_kept_as_a_baseline(self):
        import retrieval_experiment
        results, notes = retrieval_experiment.run(embedder=None, embedder_note="not installed")
        self.assertEqual(sorted(results), ["V1", "V2"])
        self.assertEqual(notes["V3"], "not installed")
        v1, v2 = results["V1"]["dev"], results["V2"]["dev"]
        self.assertEqual((v1["found"]["passed"], v1["declined"]["passed"]), (28, 18))       # as recorded in run-004
        self.assertEqual(sorted(k for k in results["V1"] if k != "build_s"), ["dev", "regression"])
        self.assertGreaterEqual(v2["found"]["passed"], v1["found"]["passed"])
        self.assertEqual(v1["restricted"] + v2["restricted"], 0)
        text = retrieval_experiment.report(results, notes)
        self.assertIn("Not evaluated: not installed", text)
        self.assertIn("Recall@5", text)

    def test_hybrid_finds_a_passage_that_shares_no_words_with_the_question(self):
        docs = {"plan.md": "# Plan\n\n## Recovery\n\nRestore the previous build within one hour.\n",
                "money.md": "# Money\n\n## Spend\n\nThe budget is 90,000.\n"}
        passages = lambda: [p for name, text in docs.items() for p in knowledge.split_passages(name, text)]   # noqa: E731
        question = "How do we revert?"
        keyword = knowledge.ask(knowledge.Index(passages()), question)
        self.assertTrue(keyword["refused"])
        hybrid = knowledge.ask(knowledge.Index(passages(), profile="hybrid", embedder=self.toy_embedder), question)
        self.assertFalse(hybrid["refused"])
        self.assertEqual((hybrid["passages"][0]["doc"], hybrid["retrieval_profile"]), ("plan.md", "hybrid"))
        with self.assertRaises(ValueError):
            knowledge.Index(passages(), profile="hybrid")

    def test_hybrid_respects_the_access_filter(self):
        docs = {"rates.md": "# Rates\n\nAccess: restricted\n\n## Cost\n\nThe budget rate is 715 a day.\n",
                "open.md": "# Open\n\n## Notes\n\nThe site visit is on Monday.\n"}
        ix = knowledge.Index([p for n, t in docs.items() for p in knowledge.split_passages(n, t)], profile="hybrid",
                             embedder=self.toy_embedder)
        self.assertFalse(any(p["restricted"] for p, _ in ix.search("What does it cost?")))
        self.assertTrue(any(p["restricted"] for p, _ in ix.search("What does it cost?", role="manager")))

    def test_the_default_app_needs_no_optional_package(self):
        self.assertEqual(knowledge.DEFAULT_PROFILE, "improved")
        self.assertIsNone(INDEX.embedder)
        self.assertNotIn("sentence_transformers", sys.modules)


class Pages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved_log, usage.LOG = usage.LOG, os.path.join(self.tmp.name, "usage.jsonl")   # keep tests out of the real log

    def tearDown(self):
        usage.LOG = self.saved_log
        self.tmp.cleanup()

    def get(self, path, **query):
        return deliveryiq.route(path, {k: [v] for k, v in query.items()})

    def test_every_page_renders(self):
        for path in ["/", "/reports", "/ask", "/monitor", "/review", "/operations", "/benchmark", "/incident", "/about",
                     "/doc/tools"] + \
                [f"/report/{slug}" for slug in deliveryiq.REPORTS]:
            status, title, body, _ = self.get(path)
            self.assertEqual(status, 200, path)
            self.assertGreater(len(body), 200, path)
            self.assertNotIn("Something went wrong", body, path)

    def test_dashboard_figures_come_from_the_tools(self):
        body = self.get("/")[2]
        for text in ("Project health", "Schedule (SPI)", "0.80", "CR-007", "/report/earned-value"):
            self.assertIn(text, body)

    def test_ask_page_declines_and_respects_the_role(self):
        # Judge what the reader sees: the answer and the sources. The page also carries a random
        # feedback id and a timing, either of which can contain "715" by chance.
        visible = lambda body: " ".join(re.findall(r'<div class="?(?:answer|src)[^>]*>.*?</div>(?=<|$)', body, re.S))   # noqa: E731
        strip = lambda body: re.sub(r"<form.*?</form>|<p class=note>Audit:.*?</p>", "", body, flags=re.S)                # noqa: E731
        guest = self.get("/ask", q=RATE)[2]
        self.assertIn("do not contain enough evidence", visible(guest))
        self.assertNotIn("715", strip(guest))
        self.assertNotIn("rate-card.md", strip(guest))
        self.assertIn("715", strip(self.get("/ask", q=RATE, role="manager")[2]))

    def test_the_role_check_does_not_depend_on_a_random_id(self):
        """Regression: a feedback id containing 715 made the test above fail about once in a hundred runs."""
        with mock.patch.object(usage, "record", return_value="a715b0c715d1"):
            guest = self.get("/ask", q=RATE)[2]
        self.assertIn("a715b0c715d1", guest)
        self.assertNotIn("715", re.sub(r"<form.*?</form>|<p class=note>Audit:.*?</p>", "", guest, flags=re.S))

    def test_asking_is_logged_and_offers_feedback(self):
        body = self.get("/ask", q="When does the ticketing integration count as done?")[2]
        self.assertIn('action="/feedback"', body)
        events = usage.load()
        self.assertEqual((len(events), events[0]["source"]), (1, "local use"))
        self.assertIn("1 (1 local use)", self.get("/operations")[2])

    def test_the_role_menu_is_labelled_as_a_simulation(self):
        body = self.get("/ask")[2]
        self.assertIn("Simulated role", body)
        self.assertIn("signed-in user", body)

    def test_question_text_is_escaped(self):
        self.assertNotIn("<script>alert", self.get("/ask", q="<script>alert(1)</script>")[2])

    def test_unknown_page(self):
        self.assertEqual(self.get("/nope")[0], 404)
        self.assertEqual(self.get("/report/nope")[0], 404)

    def test_evaluation_page_shows_the_blocked_run_and_its_evidence_class(self):
        body = self.get("/monitor", run="run-002")[2]
        self.assertIn("BLOCKED", body)
        self.assertIn("faults injected: no-access-filter", body)
        self.assertIn("Simulated", body)


if __name__ == "__main__":
    unittest.main()
