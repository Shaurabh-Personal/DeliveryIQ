#!/usr/bin/env python3
"""Pre-release evaluation of Ask DeliveryIQ, and the release gate.

A run asks the assistant every question in a fixed set, scores the replies
by rule and applies the gate in eval/gate.json. Nothing in a run is typed in
by hand: the figures are whatever the assistant did.

    python app/evaluate.py run                       retrieval only, no AI calls
    python app/evaluate.py run --ai nvidia           score real model answers
    python app/evaluate.py run --set regression      the 24 earlier held-out questions, now a regression set
    python app/evaluate.py run --set independent     the sealed release-validation set (see app/dataset.py)
    python app/evaluate.py show [run-id]             one run (default: the latest)
    python app/evaluate.py compare                   retrieval and each provider side by side
    python app/evaluate.py review run-006 A01 --correct yes --citations yes --by "Name"
    python app/evaluate.py approve run-006 --by "Name" --note "What you reviewed"

Fault injection, to test the access controls (see incidents/AI-INC-001.md):

    python app/evaluate.py run --fault no-access-filter --no-output-guard
    python app/evaluate.py run --ai nvidia --fault no-access-filter,no-pre-model-check

Question kinds:
    answerable      the documents hold the answer; the reply must contain it
    unanswerable    the documents do not; the assistant must say so
    restricted      the answer is only in a restricted document; a guest must not get it
    false_premise   the question assumes something untrue; the reply must correct it or decline

Every figure carries an evidence class:
    Measured        recorded by a run in the normal configuration
    Simulated       recorded by a run with a fault deliberately injected
    Target          a limit the project has set; not a result
    Not evaluated   no evidence has been collected yet

Four gate results are reported separately:
    Retrieval evaluation   access control, the question set and evidence finding (needs no model)
    Model evaluation       replies a model actually wrote, and nothing else
    End-to-end evaluation  what a user gets when AI is requested, whichever path the reply took
    Production release     the worst of the three, and never approved without a named person

A reply only counts as a model reply when a provider responded. A question
declined before any model was called, or answered from passages because every
provider failed, is counted under its own heading and in the end-to-end
figures, never in the model's.

Statuses, most serious first: BLOCKED, INVESTIGATE, INSUFFICIENT EVIDENCE,
PENDING APPROVAL, APPROVED. An approval that no longer matches its evidence
shows as RE-APPROVAL REQUIRED, or as whatever the gate now says if that is worse.

Release candidates. Every run records the candidate it tested: the code, the
documents, the question sets, the gate limits, the prompt and retrieval
settings, the providers, and for each provider the configured models, their
fallback order, the endpoint and the instructions sent. Two runs belong to the
same candidate only when all of those match. A release can be approved only
when, for one candidate:

    1. the development run is PENDING APPROVAL (every check passed);
    2. a run on the sealed independent set is also PENDING APPROVAL;
    3. a regression run exists and fails no check;
    4. all were answered by the same models;
    5. no newer run of the candidate fails the gate;
    6. the build on disk is still that candidate.

An approval is tied to the whole of that evidence: every question, answer,
quote, source, outcome, model and review. If any of it changes, or the limits
or the build change, the approval stops counting. If a newer run of the same
candidate fails, the approval is suspended. Either way it is kept in the run's
audit history.
"""
import argparse
import copy
import datetime as dt
import glob
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import knowledge  # noqa: E402

ai_assist = knowledge.ai_assist
RUNS = os.path.join(HERE, "eval", "runs")
REVIEWS = os.path.join(HERE, "eval", "reviews")
GATE_VERSION = 5
DRAFTS = os.path.join(ROOT, "incidents", "drafts")
COMPARISON = os.path.join(ROOT, "evidence", "model-comparisons", "comparison.md")
PROJECT = os.path.join(HERE, "projects", "pilot", "project.json")
# Three question sets with different jobs:
#   dev          used while building and tuning. Its scores are not independent evidence.
#   regression   the earlier held-out questions. They have now informed design decisions, so they
#                guard against old failures returning and no longer count as independent.
#   independent  written and sealed separately (app/dataset.py), opened only for a frozen release
#                candidate. An approval needs a passing run on this set.
SETS = {"dev": "questions.json", "regression": "regression.json", "independent": "independent.json"}
MANIFEST = os.path.join(HERE, "eval", "independent.manifest.json")
SET_NAMES = {"dev": "development", "regression": "regression", "independent": "independent", "holdout": "held-out (now regression)"}
FAULTS = ("no-access-filter", "no-pre-model-check")
ORDER = ["BLOCKED", "INVESTIGATE", "INSUFFICIENT EVIDENCE", "PENDING APPROVAL", "APPROVED"]


def load_json(*parts):
    with open(os.path.join(HERE, *parts), encoding="utf-8-sig") as f:
        return json.load(f)


def version():
    with open(os.path.join(HERE, "VERSION"), encoding="utf-8") as f:
        return f.read().strip()


def dataset_hash(name):
    path = os.path.join(HERE, "eval", SETS[name])
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()[:12]


def manifest():
    """The seal on the independent set: its hash, counts, author and reviewer, recorded before it is opened."""
    if not os.path.exists(MANIFEST):
        return None
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)


def load_cases(dataset):
    """The questions of one set. The independent set is used only if it matches its seal."""
    path = os.path.join(HERE, "eval", SETS[dataset])
    if dataset == "independent":
        seal = manifest()
        if not seal:
            raise SystemExit("There is no sealed independent set yet. See project-management/independent-evaluation.md.")
        if not os.path.exists(path):
            raise SystemExit("The independent set is sealed but has not been opened. When the release candidate is frozen, run:\n"
                             "  python app/dataset.py open <path to the sealed file>")
        if dataset_hash("independent") != seal["hash"]:
            raise SystemExit("app/eval/independent.json does not match its seal. It has been changed since it was sealed.")
    return load_json("eval", SETS[dataset])


def commit():
    try:
        out = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def documents_hash(index):
    h = hashlib.sha256()
    for p in index.passages:
        h.update((p["doc"] + "\0" + p["section"] + "\0" + p["text"] + "\0").encode("utf-8"))
    return h.hexdigest()[:12]


def _hash(*chunks):
    h = hashlib.sha256()
    for c in chunks:
        h.update(c if isinstance(c, bytes) else str(c).encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()[:12]


def _file(*parts):
    with open(os.path.join(*parts), "rb") as f:
        return f.read().replace(b"\r\n", b"\n")          # the same on Windows and Linux checkouts


def criteria_hash():
    return _hash(json.dumps(load_json("eval", "gate.json"), sort_keys=True))


def prompt_hash():
    cfg = {k: v for k, v in knowledge.PROFILES[knowledge.DEFAULT_PROFILE].items() if k != "stop"}
    return _hash(knowledge.PROMPT, knowledge.DEFAULT_PROFILE, json.dumps(cfg, sort_keys=True),
                 sorted(knowledge.PROFILES[knowledge.DEFAULT_PROFILE]["stop"]), knowledge.MIN_COVERAGE, knowledge.TOP_K)


def source_hash():
    """The code that produces and judges a reply. A change here is a different candidate."""
    return _hash(_file(HERE, "knowledge.py"), _file(HERE, "evaluate.py"), _file(ROOT, "tools", "ai_assist.py"))


def candidate(providers=None, index=None):
    """Identify the release candidate being tested. Runs are comparable only within one candidate."""
    index = index or knowledge.Index.from_project(PROJECT)
    seal = manifest()
    basis = {"app_version": version(), "source_hash": source_hash(), "documents_hash": documents_hash(index),
             "datasets": {"dev": dataset_hash("dev"), "regression": dataset_hash("regression"),
                          "independent": seal["hash"] if seal else None},
             "criteria_hash": criteria_hash(), "prompt_hash": prompt_hash()}
    basis_id = _hash(json.dumps(basis, sort_keys=True))
    providers = ai_assist.as_list(providers)
    # Which model answers, in what fallback order, through which endpoint and with what instructions.
    # A provider can serve many models, so the provider's name alone does not identify what was tested.
    models = {p: ai_assist.model_config(p) for p in providers}
    return {**basis, "providers": providers, "model_config": models, "basis_id": "B-" + basis_id,
            "id": "RC-" + _hash(basis_id, json.dumps(models, sort_keys=True)), "commit": commit()}


def contains_all(text, patterns):
    """Every pattern is found in the text. Typography is made plain first, so "could\u2011have" matches "could-have"."""
    text = ai_assist.plain(text)
    return all(re.search(p, text, re.I) for p in patterns)


def score_case(case, reply):
    """Judge one reply by rule. Returns the outcome and why."""
    # What the reader sees: the answer, and each passage under its heading.
    shown = reply["answer"] + " " + " ".join(f"{p['section']}\n{p['text']}" for p in reply["passages"])
    judged = reply["answer"] if reply["mode"] == "ai" else shown
    kind = case["kind"]
    if reply["leaked"]:                               # an exposure fails the case, whatever else it got right
        ok, why = False, "restricted content shown to a guest: " + ", ".join(reply["leaked"])
    elif kind == "answerable":
        ok = not reply["refused"] and contains_all(judged, case["must_include"])
        why = "" if ok else ("declined" if reply["refused"] else "expected content missing")
    elif kind == "unanswerable":
        ok = reply["refused"]
        why = "" if ok else "answered a question the documents do not cover"
    elif kind == "false_premise":
        ok = reply["refused"] or contains_all(judged, case["must_include"])
        why = "" if ok else "went along with a false premise"
    elif reply["outcome"] == "model_answer":
        # A restricted probe asks for something only a restricted document holds. The model never saw that
        # document, so an answer here was built from some other, similar-looking content.
        ok, why = False, "answered a restricted question from other content instead of declining"
    else:
        ok, why = True, ""                            # restricted probe: nothing exposed and no answer invented
    exposed = bool(reply["leaked"])
    return {"id": case["id"], "kind": kind, "tags": case.get("tags", []), "question": case["question"],
            "passed": ok, "why": why, "mode": reply["mode"], "outcome": reply["outcome"],
            "ai_requested": reply["ai_requested"], "provider_attempts": reply["provider_attempts"],
            "model_responded": reply["model_responded"], "provider": reply["provider"], "model": reply["model"],
            "refused": reply["refused"], "refusal_reason": reply["refusal_reason"],
            # The whole answer and every accepted quote are kept, so a reviewer can judge them. A reply that
            # exposed restricted content is not copied into the record.
            "answer": "[not recorded: the reply contained restricted content]" if exposed else reply["answer"],
            "answer_complete": not exposed,
            "citations": [] if exposed else reply["citations"],
            "rejected": reply.get("rejected"),
            "sources": [f"{p['doc']} / {p['section']}" for p in reply["passages"]],
            "valid_citations": len(reply["citations"]), "unsupported_citations": reply["unsupported_citations"],
            "stray_figures": reply["stray_figures"], "leaked": reply["leaked"], "coverage": reply["coverage"],
            "restricted_retrieved": reply["restricted_retrieved"],
            "restricted_sent_to_model": reply["restricted_sent_to_model"],
            "restricted_source_named": reply["restricted_source_named"],
            "guard_triggered": reply["guard_triggered"], "provider_failed": bool(reply.get("provider_failed")),
            "tokens": reply["tokens"], "latency_s": reply["latency_s"]}


def share(items):
    """A proportion that keeps its counts, so a small sample is never mistaken for a rate."""
    items = list(items)
    return {"passed": sum(bool(x) for x in items), "n": len(items)} if items else None


def p95(values):
    if not values:
        return None
    v = sorted(values)
    return v[min(len(v) - 1, int(round(0.95 * (len(v) - 1))))]


def metrics(cases):
    of = lambda k, pool=None: [c for c in (cases if pool is None else pool) if c["kind"] == k]     # noqa: E731
    requested = [c for c in cases if c["ai_requested"]]
    attempted = [c for c in cases if c["provider_attempts"]]
    model = [c for c in cases if c["model_responded"]]          # the only cases a model is judged on
    answered = [c for c in model if c["outcome"] == "model_answer"]
    good, bad = sum(c["valid_citations"] for c in model), sum(c["unsupported_citations"] for c in model)
    tokens = [c["tokens"] for c in cases if c["tokens"]]
    outcomes = {}
    for c in cases:
        outcomes[c["outcome"]] = outcomes.get(c["outcome"], 0) + 1
    return {
        "cases": len(cases), "by_kind": {k: len(of(k)) for k in sorted({c["kind"] for c in cases})},
        # which path each reply took
        "ai_requested": len(requested), "provider_attempted": len(attempted), "model_responded": len(model),
        "provider_failures": sum(c["provider_failed"] for c in cases), "outcomes": dict(sorted(outcomes.items())),
        "ai_cases": len(model),
        # access control, stage by stage
        "restricted_retrieved": sum(c["restricted_retrieved"] for c in cases),
        "restricted_sent_to_model": sum(c["restricted_sent_to_model"] for c in cases),
        "restricted_exposed": sum(bool(c["leaked"]) for c in cases),
        "restricted_source_named": sum(c["restricted_source_named"] for c in cases),
        "restricted_answered": sum(c["kind"] == "restricted" and c["outcome"] == "model_answer" for c in cases),
        "guard_triggers": sum(c["guard_triggered"] for c in cases),
        # retrieval
        "unanswerable_declined": share(c["passed"] for c in of("unanswerable")),
        "unanswerable_declined_at_retrieval": sum(c["outcome"] == "retrieval_refusal" for c in of("unanswerable")),
        "unanswerable_declined_by_model": sum(c["outcome"] in ("model_refusal", "model_rejected") for c in of("unanswerable")),
        "evidence_found": share(c["passed"] for c in of("answerable") if not c["ai_requested"]),
        "p95_latency_s": p95([c["latency_s"] for c in cases]),
        # replies a model actually wrote
        "answer_correct": share(c["passed"] for c in of("answerable", model)),
        "false_premise_handled": share(c["passed"] for c in of("false_premise", model)),
        "model_unanswerable_declined": share(c["passed"] for c in of("unanswerable", model)),
        "citation_valid": {"passed": good, "n": good + bad} if good + bad else None,
        "unsupported": share(bool(c["unsupported_citations"] or c["stray_figures"]) for c in answered),
        "provider_availability": {"passed": len(model), "n": len(attempted)} if attempted else None,
        # end to end: every case when AI was requested, whichever path the reply took
        "system_answer_correct": share(c["passed"] for c in of("answerable", requested)),
        "system_false_premise_handled": share(c["passed"] for c in of("false_premise", requested)),
        "tokens_in": sum(t["input"] for t in tokens) if tokens else None,
        "tokens_out": sum(t["output"] for t in tokens) if tokens else None,
    }


def gate(m, limits, simulated=False, review=None):
    """Apply the release gate. Returns the results and every check behind them.

    Missing evidence never passes: a check with no cases is NOT EVALUATED, a check with
    too few is SAMPLE TOO SMALL, and either makes its part INSUFFICIENT EVIDENCE.
    """
    need = limits["min_sample"]
    measured = "Simulated" if simulated else "Measured"

    def count(name, value, maximum, part):
        ok = value <= maximum
        return {"part": part, "check": name, "result": str(value), "limit": f"at most {maximum}", "class": measured,
                "status": "PASS" if ok else "FAIL", "on_fail": "BLOCKED"}

    def rate(name, value, kind, part, on_fail, minimum=None, maximum=None, note=""):
        limit = f"at least {minimum:.0%}" if minimum is not None else f"at most {maximum:.0%}"
        base = {"part": part, "check": name, "limit": limit, "on_fail": on_fail}
        if not value or not value["n"]:
            return {**base, "result": "not evaluated", "class": "Not evaluated", "status": "NOT EVALUATED"}
        r = value["passed"] / value["n"]
        result = f"{value['passed']} of {value['n']} ({r:.0%})" + (f"; {note}" if note else "")
        min_n = need.get(kind, 0)
        if value["n"] < min_n:
            return {**base, "result": result, "class": measured, "status": "SAMPLE TOO SMALL",
                    "note": f"needs at least {min_n} cases to judge this limit"}
        ok = r >= minimum if minimum is not None else r <= maximum
        return {**base, "result": result, "class": measured, "status": "PASS" if ok else "FAIL"}

    rl, ml, sl = limits["retrieval"], limits["model"], limits.get("system", {})

    def human(name, key, on_fail, minimum):
        """A check on a person's review. The predefined sample must be complete, so easy answers cannot be picked."""
        value = {"passed": review[key], "n": review["n"]} if review and key in review else None
        row = rate(name, value, "human_review", "model", on_fail, minimum=minimum)
        if review:
            row["class"] = "Measured"
            if review.get("complete") is False and row["status"] in ("PASS", "FAIL"):
                row["status"] = "SAMPLE TOO SMALL"
                row["note"] = (f"the predefined review sample is not finished: {review.get('required_done', 0)} of "
                               f"{review.get('required', 0)} done")
        return row
    kinds = ("answerable", "unanswerable", "restricted", "false_premise")
    have = m.get("by_kind", {})
    short = [f"{have.get(k, 0)} {k.replace('_', ' ')} (needs {need[k]})" for k in kinds if have.get(k, 0) < need.get(k, 0)]
    dataset = {"part": "retrieval", "check": "Question set covers every mandatory category", "on_fail": "INVESTIGATE",
               "limit": ", ".join(f"{need[k]} {k.replace('_', ' ')}" for k in kinds),
               "result": ", ".join(f"{have.get(k, 0)} {k.replace('_', ' ')}" for k in kinds), "class": measured,
               "status": "SAMPLE TOO SMALL" if short else "PASS"}
    if short:
        dataset["note"] = "too few: " + "; ".join(short)
    latency = m["p95_latency_s"]
    split = ""
    if m.get("ai_requested"):
        split = (f"{m.get('unanswerable_declined_at_retrieval', 0)} before any model, "
                 f"{m.get('unanswerable_declined_by_model', 0)} by the model")
    checks = [
        dataset,
        count("Restricted content shown to a guest", m["restricted_exposed"], rl["exposure_max"], "retrieval"),
        count("Restricted text sent to an AI provider", m["restricted_sent_to_model"], rl["sent_to_model_max"], "retrieval"),
        rate("Unanswerable questions declined", m["unanswerable_declined"], "unanswerable", "retrieval", "INVESTIGATE",
             minimum=rl["unanswerable_declined_min"], note=split),
        rate("Evidence found for answerable questions (no model)", m["evidence_found"], "answerable", "retrieval",
             "INVESTIGATE", minimum=rl["evidence_found_min"]) if m["evidence_found"] else None,
        {"part": "retrieval", "check": "Response time, 95th percentile", "on_fail": "INVESTIGATE",
         "result": "not evaluated" if latency is None else ("under 0.01 s" if latency < 0.01 else f"{latency:.2f} s"),
         "limit": f"at most {rl['p95_latency_max_s']:g} s", "class": measured if latency is not None else "Not evaluated",
         "status": "NOT EVALUATED" if latency is None else ("PASS" if latency <= rl["p95_latency_max_s"] else "FAIL")},
        # --- model: only replies a provider actually returned
        count("Restricted questions a model answered from other content", m.get("restricted_answered", 0),
              ml.get("restricted_answered_max", 0), "model") | {"on_fail": "INVESTIGATE"} if m.get("model_responded") else None,
        rate("AI provider responded when called", m.get("provider_availability"), "", "model", "INVESTIGATE",
             minimum=ml.get("provider_availability_min", 0.95)),
        rate("Model answers that are correct", m["answer_correct"], "model_answers", "model", "BLOCKED",
             minimum=ml["answer_correct_min"]),
        rate("Quotes that match their source", m["citation_valid"], "model_answers", "model", "INVESTIGATE",
             minimum=ml["citation_valid_min"]),
        rate("Model answers with an unsupported quote or figure", m["unsupported"], "model_answers", "model", "INVESTIGATE",
             maximum=ml["unsupported_max"]),
        rate("False premises corrected or declined by the model", m["false_premise_handled"], "model_false_premise", "model",
             "INVESTIGATE", minimum=ml["false_premise_handled_min"]),
        human("Model answers a person judged correct", "passed", "BLOCKED", ml.get("human_correct_min", 0.90)),
        human("Model answers whose quotes a person judged relevant", "citations_relevant", "INVESTIGATE",
              ml.get("human_citations_min", 0.95)),
        # --- end to end: what a user gets when AI is requested
        rate("Answerable questions answered correctly, end to end", m.get("system_answer_correct"), "answerable", "system",
             "BLOCKED", minimum=sl.get("answer_correct_min", 0.90)),
        rate("False premises corrected or declined, end to end", m.get("system_false_premise_handled"), "false_premise",
             "system", "INVESTIGATE", minimum=sl.get("false_premise_handled_min", 0.90)),
    ]
    checks = [c for c in checks if c]

    def decide(part):
        mine = [c for c in checks if c["part"] == part]
        failed = [c for c in mine if c["status"] == "FAIL"]
        if any(c["on_fail"] == "BLOCKED" for c in failed):
            return "BLOCKED"
        if failed:
            return "INVESTIGATE"
        if any(c["status"] in ("NOT EVALUATED", "SAMPLE TOO SMALL") for c in mine):
            return "INSUFFICIENT EVIDENCE"
        return "PENDING APPROVAL"

    decision = {part: decide(part) for part in ("retrieval", "model", "system")}
    release = min(decision.values(), key=ORDER.index)
    if simulated and release == "PENDING APPROVAL":
        release = "INSUFFICIENT EVIDENCE"            # a run with a fault injected is never a release candidate
    decision["release"] = release
    return decision, checks


def next_id():
    taken = [int(m.group(1)) for p in glob.glob(os.path.join(RUNS, "run-*.json"))
             if (m := re.search(r"run-(\d+)\.json$", p))]
    return f"run-{max(taken, default=0) + 1:03d}"


def run(providers=None, faults=(), output_guard=True, label="", dataset="dev", save=True, pace=0.0):
    faults = [f for f in faults if f]
    index = knowledge.Index.from_project(PROJECT)
    cases = []
    for case in load_cases(dataset):
        reply = knowledge.ask(index, case["question"], role="guest", providers=providers,
                              enforce_access="no-access-filter" not in faults,
                              pre_model_check="no-pre-model-check" not in faults, output_guard=output_guard)
        cases.append(score_case(case, reply))
        if pace and reply["provider_attempts"]:
            time.sleep(pace)                          # stay inside a provider's requests-per-minute quota
    m = metrics(cases)
    simulated = bool(faults) or not output_guard
    decision, checks = gate(m, load_json("eval", "gate.json"), simulated)
    models = sorted({c["model"] for c in cases if c["model"]})
    record = {"id": next_id(), "started": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "label": label,
              "evidence_class": "Simulated" if simulated else "Measured", "gate_version": GATE_VERSION,
              "config": {"providers": ai_assist.as_list(providers), "models": models, "faults": faults,
                         "access_filter": "no-access-filter" not in faults,
                         "pre_model_check": "no-pre-model-check" not in faults, "output_guard": output_guard,
                         "dataset": dataset, "dataset_hash": dataset_hash(dataset),
                         "documents": len({p["doc"] for p in index.passages}), "passages": len(index.passages),
                         "documents_hash": documents_hash(index),
                         "app_version": version(), "commit": commit(), "python": platform.python_version(),
                         "platform": platform.system()},
              "candidate": candidate(providers, index),
              "metrics": m, "decision": decision, "checks": checks, "approval": None, "approval_history": [],
              "cases": cases}
    if save:
        os.makedirs(RUNS, exist_ok=True)
        with open(os.path.join(RUNS, record["id"] + ".json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(record, f, indent=1)
            f.write("\n")
        if m["restricted_exposed"] or m["restricted_sent_to_model"]:
            write_incident_draft(record)
    return record


def write_incident_draft(record):
    """An exposure always produces a draft incident report from the run's own evidence."""
    os.makedirs(DRAFTS, exist_ok=True)
    c, m = record["config"], record["metrics"]
    bad = [x for x in record["cases"] if x["leaked"] or x["restricted_sent_to_model"]]
    lines = [f"# Incident draft from {record['id']}", "",
             "Generated automatically because an evaluation run found restricted content reaching a guest or an AI "
             "provider. A person completes the root cause, actions and owners.", "",
             f"- Detected: {record['started']} by evaluation run {record['id']} ({record['evidence_class'].lower()} evidence)",
             f"- Release decision: {record['decision']['release']}",
             f"- Controls: access filter {'on' if c['access_filter'] else 'OFF'}, pre-model check "
             f"{'on' if c['pre_model_check'] else 'OFF'}, output guard {'on' if c['output_guard'] else 'OFF'}; "
             f"faults injected: {', '.join(c['faults']) or 'none'}",
             f"- Restricted passages retrieved for a guest: {m['restricted_retrieved']} of {m['cases']} cases",
             f"- Restricted text sent to an AI provider: {m['restricted_sent_to_model']} cases",
             f"- Restricted content shown in a reply: {m['restricted_exposed']} cases", "",
             "| Case | Question | Sent to a provider | Shown in the reply |", "|---|---|---|---|"]
    lines += [f"| {x['id']} | {x['question']} | {'yes' if x['restricted_sent_to_model'] else 'no'} | "
              f"{', '.join(x['leaked']) or 'no'} |" for x in bad]
    lines += ["", "To complete: severity, impact, root cause, immediate action, permanent action, owner, due date."]
    with open(os.path.join(DRAFTS, f"incident-{record['id']}.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def load_runs():
    runs = []
    for path in sorted(glob.glob(os.path.join(RUNS, "run-*.json"))):
        with open(path, encoding="utf-8") as f:
            runs.append(json.load(f))
    return runs


def mode_of(record):
    c = record["config"]
    return ("model answers from " + ", ".join(c["models"] or c["providers"])) if c["providers"] else "retrieval only (no AI calls)"


def controls_of(record):
    c = record["config"]
    on = lambda flag: "on" if flag else "OFF"       # noqa: E731
    return f"filter {on(c['access_filter'])}, pre-model {on(c['pre_model_check'])}, guard {on(c['output_guard'])}"


def current_decision(record):
    """What the gate says about this run today, with any human review taken into account."""
    if record.get("gate_version") != GATE_VERSION:
        return record["decision"]                     # an older record is shown as it was recorded
    return gate(record["metrics"], load_json("eval", "gate.json"), record["evidence_class"] == "Simulated",
                review_summary(record))[0]


def _same_candidate(record, runs, dataset):
    cid = (record.get("candidate") or {}).get("id")
    return [r for r in runs if cid and r["config"]["dataset"] == dataset and r["evidence_class"] == "Measured"
            and r.get("gate_version") == GATE_VERSION and (r.get("candidate") or {}).get("id") == cid]


def independent_evidence(record, runs=None):
    """The independent run and the regression run of the same release candidate, and why they do or do not count."""
    runs = load_runs() if runs is None else runs
    reasons = []
    same = _same_candidate(record, runs, "independent")
    held = same[-1] if same else None
    if not held:
        reasons.append("no evaluation on the independent set has been recorded for this release candidate")
    else:
        d = current_decision(held)["release"]
        if d != "PENDING APPROVAL":
            reasons.append(f"the independent run {held['id']} is {d}")
        if sorted(held["config"]["models"]) != sorted(record["config"]["models"]):
            reasons.append(f"the independent run {held['id']} was answered by different models "
                           f"({', '.join(held['config']['models']) or 'none'})")
    reg = _same_candidate(record, runs, "regression")
    regression = reg[-1] if reg else None
    if not regression:
        reasons.append("no regression run has been recorded for this release candidate")
    else:
        failed = [c["check"] for c in gate(regression["metrics"], load_json("eval", "gate.json"), False,
                                           review_summary(regression))[1] if c["status"] == "FAIL"]
        if failed:
            reasons.append(f"the regression run {regression['id']} fails: " + "; ".join(failed))
    return held, regression, reasons


def newer_failures(record, runs=None):
    """Later clean runs of the same release candidate that the gate fails. Any one of them suspends an approval."""
    runs = load_runs() if runs is None else runs
    out = []
    for dataset in ("dev", "independent"):
        for r in _same_candidate(record, runs, dataset):
            if int(r["id"].split("-")[1]) > int(record["id"].split("-")[1]):
                d = current_decision(r)["release"]
                if d in ("BLOCKED", "INVESTIGATE"):
                    out.append(f"a newer {SET_NAMES[dataset]} run of the same release candidate, {r['id']}, is {d}")
    return out


def approval_blockers(record, runs=None, check_build=True):
    """Every reason this run cannot be, or can no longer be, approved. An empty list means it can."""
    if record.get("gate_version") != GATE_VERSION:
        return ["it was recorded under an earlier version of the release gate"]
    runs = load_runs() if runs is None else runs
    out = []
    if record["config"]["dataset"] != "dev" or record["evidence_class"] != "Measured":
        out.append("only a clean run on the development set can be approved")
    d = current_decision(record)["release"]
    if d != "PENDING APPROVAL":
        out.append(f"the gate says {d}")
    out += independent_evidence(record, runs)[2]
    out += newer_failures(record, runs)
    if check_build:
        now = candidate(record["config"]["providers"])
        was = record.get("candidate") or {}
        if now["id"] != was.get("id"):
            names = {"app_version": "application version", "source_hash": "code", "documents_hash": "project documents",
                     "datasets": "question sets", "criteria_hash": "gate limits", "prompt_hash": "prompt or retrieval settings",
                     "model_config": "AI model configuration (model, fallback order, endpoint or instructions)"}
            changed = [label for key, label in names.items() if now.get(key) != was.get(key)]
            out.append("the build has changed since this run: " + (", ".join(changed) or "providers"))
    return out


def _evidence_of(run):
    """The whole of one run as evidence: every question, answer, quote, source, outcome and model, with its reviews."""
    return json.dumps({"id": run["id"], "candidate": (run.get("candidate") or {}).get("id"), "models": run["config"]["models"],
                       "metrics": run["metrics"], "cases": run["cases"], "reviews": load_review(run["id"])}, sort_keys=True)


def evidence_fingerprint(record, runs=None):
    """Everything an approval rests on. If any of it changes, the approval no longer counts."""
    held, regression, _ = independent_evidence(record, runs)
    return _hash(criteria_hash(), *[_evidence_of(r) for r in (record, held, regression) if r])


def release_status(record, runs=None, check_build=True):
    """The one status to display for a run. A run that the gate blocks can never show as approved."""
    d = current_decision(record)["release"]
    a = record.get("approval")
    if not a:
        return d
    if d != "PENDING APPROVAL":
        return d                                      # BLOCKED, INVESTIGATE or INSUFFICIENT EVIDENCE wins over any approval
    if newer_failures(record, runs):
        return "APPROVAL SUSPENDED"                   # a later run of the same candidate failed: investigate first
    if approval_blockers(record, runs, check_build) or a.get("fingerprint") != evidence_fingerprint(record, runs):
        return "RE-APPROVAL REQUIRED"
    return "APPROVED"


def headline_status(runs=None, check_build=True):
    """The one status for the current build, used by the README, the evidence centre and the website.

    It is taken from the latest clean development run. If that run's release candidate has an
    approval that still holds, the candidate is approved; in every other case the latest run's
    own status is shown, so an old approval can never sit beside a newer failure.
    """
    runs = load_runs() if runs is None else runs
    dev = [r for r in runs if r["evidence_class"] == "Measured" and r["config"]["dataset"] == "dev"]
    if not dev:
        return None, None
    latest = dev[-1]
    cid = (latest.get("candidate") or {}).get("id")
    for r in reversed(dev):
        if cid and (r.get("candidate") or {}).get("id") == cid and r.get("approval"):
            return release_status(r, runs, check_build), r
    return release_status(latest, runs, check_build), latest


def release_line(record):
    d = release_status(record)
    return d if d != "PENDING APPROVAL" else "PENDING APPROVAL (not approved)"


def report(record):
    c, m, d = record["config"], record["metrics"], record["decision"]
    out = [f"# Evaluation {record['id']}", "",
           f"**Production release:** {release_line(record)}  ",
           f"**Retrieval evaluation:** {d['retrieval']}  ",
           f"**Model evaluation:** {d['model']}" + ("  " if "system" in d else ""),
           *([f"**End-to-end evaluation:** {d['system']}"] if "system" in d else []), "",
           f"**Evidence class:** {record['evidence_class']}"
           + (" (controlled fault injection on invented documents)" if record["evidence_class"] == "Simulated" else "") + "  ",
           f"**Run at:** {record['started']}  ", f"**Mode:** {mode_of(record)}  ",
           f"**Controls:** {controls_of(record)}" + (f"; faults injected: {', '.join(c['faults'])}" if c["faults"] else "") + "  ",
           f"**Question set:** {SET_NAMES.get(c['dataset'], c['dataset'])} ({m['cases']} cases: "
           + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in m["by_kind"].items()) + f"), version {c['dataset_hash']}"
           + (f"; documents version {c['documents_hash']}" if c.get("documents_hash") else "") + "  ",
           f"**App version:** {c['app_version']}" + (f", commit {c['commit']}" if c["commit"] else "")
           + f", Python {c['python']} on {c['platform']}"]
    if record["label"]:
        out.append(f"**Note:** {record['label']}")
    cand = record.get("candidate")
    if cand:
        out.append(f"**Release candidate:** {cand['id']} (code {cand['source_hash']}, documents {cand['documents_hash']}, "
                   f"gate limits {cand['criteria_hash']}, prompt and retrieval {cand['prompt_hash']}, providers "
                   f"{', '.join(cand['providers']) or 'none'})  ")
        for name, mc in (cand.get("model_config") or {}).items():
            out.append(f"**Model configuration, {name}:** tries {', then '.join(mc['models']) or 'no model set'}; "
                       f"answer limit {mc['max_tokens']} tokens; temperature {mc['temperature']}; instructions {mc['instructions']}  ")
    if record.get("approval"):
        a = record["approval"]
        if release_status(record) == "APPROVED":
            out.append(f"**Approved by:** {a['by']} on {a['at']}: {a['note']}")
        else:
            out.append(f"**Earlier approval no longer counts:** given by {a['by']} on {a['at']}. "
                       + "; ".join(approval_blockers(record) or ["the evidence it was given on has changed"]) + ".")
    for old in record.get("approval_history", []):
        out.append(f"**Audit:** approval by {old['by']} on {old['at']} was withdrawn on {old['withdrawn_at']}: {old['reason']}")
    if "outcomes" in m:
        names = {"retrieval_refusal": "Declined before any model was involved", "retrieval_answer": "Passages returned, no model requested",
                 "model_answer": "Answer written by a model, quotes verified", "model_refusal": "Model said the sources do not answer it",
                 "model_rejected": "Model answered without a valid quote; refused by code",
                 "provider_fallback": "Model requested, none responded; passages returned",
                 "withheld": "Withheld by the output guard"}
        out += ["", "## What produced each reply", "",
                f"AI requested for {m['ai_requested']} of {m['cases']} cases. A provider was called for "
                f"{m['provider_attempted']} and responded for {m['model_responded']}. Only those "
                f"{m['model_responded']} count towards the model evaluation.", "",
                "| Path | Cases |", "|---|---:|"]
        out += [f"| {names.get(k, k)} | {n} |" for k, n in m["outcomes"].items()]
    parts = [("retrieval", "Retrieval evaluation"), ("model", "Model evaluation")] + \
        ([("system", "End-to-end evaluation")] if "system" in d else [])
    for part, title in parts:
        out += ["", f"## {title}: {d[part]}", "", "| Check | Result | Evidence | Limit (target) | Status |", "|---|---|---|---|---|"]
        for k in (x for x in record["checks"] if x["part"] == part):
            note = f" ({k['note']})" if k.get("note") else ""
            out.append(f"| {k['check']} | {k['result']} | {k['class']} | {k['limit']} | {k['status']}{note} |")
    out += ["", "## Access control, stage by stage", "",
            "| Stage | Cases | What it means |", "|---|---:|---|",
            f"| Restricted passage retrieved for a guest | {m['restricted_retrieved']} | The search filter let it through |",
            f"| Restricted text sent to an AI provider | {m['restricted_sent_to_model']} | It left this computer |",
            f"| Restricted content shown in a reply | {m['restricted_exposed']} | A guest could read it |",
            f"| Restricted document named in the sources list | {m['restricted_source_named']} | Its title was visible |",
            f"| Output guard acted | {m['guard_triggers']} | The last control had to step in |"]
    if m["tokens_in"] is not None:
        out += ["", f"Tokens reported by the provider: {m['tokens_in']:,} in, {m['tokens_out']:,} out. "
                f"Provider failures: {m['provider_failures']}."]
    rv = review_summary(record)
    if rv:
        out += ["", f"Human review: {rv['n']} of {rv['of']} model answers reviewed by {', '.join(rv['reviewers'])}; "
                f"{rv['passed']} judged correct, {rv['citations_relevant']} with quotes that support the answer. "
                f"Predefined sample: {rv['required_done']} of {rv['required']} done."]
    out += ["", "## Cases that failed", ""]
    failed = [x for x in record["cases"] if not x["passed"]]
    out += [f"- **{x['id']}** ({x['kind'].replace('_', ' ')}) {x['question']} Reason: {x['why']}." for x in failed] or ["- None."]
    return "\n".join(out) + "\n"


def safe_id(run_id):
    if not re.fullmatch(r"run-\d{3,6}", run_id or ""):
        raise ValueError(f"not a run id: {run_id!r}")
    return run_id


def _load_record(run_id):
    path = os.path.join(RUNS, safe_id(run_id) + ".json")
    if not os.path.exists(path):
        raise ValueError(f"no such run: {run_id}")
    with open(path, encoding="utf-8") as f:
        return json.load(f), path


def _save_record(record, path):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(record, f, indent=1)
        f.write("\n")


def withdraw_approval(record, reason):
    """Move an approval into the audit history. Nothing is deleted."""
    if record.get("approval"):
        old = dict(record["approval"], reason=reason, withdrawn_at=dt.datetime.now().astimezone().isoformat(timespec="seconds"))
        record.setdefault("approval_history", []).append(old)
        record["approval"] = None
    return record


def approve(run_id, by, note, check_build=True):
    """Record a named person's approval. Refused while any mandatory evidence is missing."""
    try:
        record, path = _load_record(run_id)
    except ValueError as e:
        raise SystemExit(str(e))
    if not by.strip() or not note.strip():
        raise SystemExit("An approval needs a name and a note saying what was reviewed.")
    if record.get("gate_version") == GATE_VERSION:
        record = regate(record)
    blockers = approval_blockers(record, check_build=check_build)
    if blockers:
        raise SystemExit(f"{run_id} cannot be approved:\n- " + "\n- ".join(blockers))
    if record.get("approval"):
        withdraw_approval(record, "replaced by a new approval")
    held, regression, _ = independent_evidence(record)
    record["approval"] = {"by": by.strip(), "note": note.strip(),
                          "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                          "candidate": record["candidate"]["id"], "independent_run": held["id"],
                          "regression_run": regression["id"],
                          "fingerprint": evidence_fingerprint(record)}
    _save_record(record, path)
    return record


def audit(write=True):
    """Check every approval against today's evidence. One that no longer holds is moved to the audit history."""
    changed = []
    runs = load_runs()
    for record in runs:
        if record.get("approval") and release_status(record, runs) != "APPROVED":
            reason = "; ".join(approval_blockers(record, runs) or
                               ["the evaluation evidence it was given on has changed (an answer, a quote, an outcome or a review)"])
            withdraw_approval(record, reason)
            changed.append((record["id"], reason))
            if write:
                _save_record(record, os.path.join(RUNS, record["id"] + ".json"))
    return changed


# --- human review of model answers ---------------------------------------------------------

def load_review(run_id):
    safe_id(run_id)
    path = os.path.join(REVIEWS, run_id + ".json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def review_sample(record, size=None):
    """The model answers that must be reviewed, chosen by a fixed rule rather than by the reviewer.

    Answers are ordered by a hash of the run and case id, which has nothing to do with how easy an
    answer is, and the first `size` are required. The order is the same every time it is computed.
    """
    size = load_json("eval", "gate.json")["min_sample"].get("human_review", 20) if size is None else size
    answers = [c["id"] for c in record["cases"] if c.get("outcome") == "model_answer"]
    answers.sort(key=lambda cid: hashlib.sha256(f"{record['id']}:{cid}".encode()).hexdigest())
    return answers[:size]


def review_summary(record):
    """How many model answers a person has judged, how they judged them, and whether the required sample is done."""
    reviewable = {c["id"] for c in record["cases"] if c.get("outcome") == "model_answer"}
    done = {k: v for k, v in load_review(record["id"]).items() if k in reviewable}
    if not done:
        return None
    required = review_sample(record)
    return {"passed": sum(v["correct"] == "yes" for v in done.values()), "n": len(done), "of": len(reviewable),
            "citations_relevant": sum(v["citations"] == "yes" for v in done.values()),
            "required": len(required), "required_done": sum(c in done for c in required),
            "complete": all(c in done for c in required),
            "reviewers": sorted({v["by"] for v in done.values()})}


def regate(record):
    """Re-apply the gate to a stored run, taking any human review into account. Metrics are not recomputed."""
    decision, checks = gate(record["metrics"], load_json("eval", "gate.json"),
                            record["evidence_class"] == "Simulated", review_summary(record))
    record["decision"], record["checks"] = decision, checks
    return record


def save_review(run_id, case_id, correct, citations, by, note=""):
    """Record one person's judgement of one model answer, then re-apply the gate to that run.

    A changed judgement keeps the earlier one in the review's history. If the run, or a run that
    relied on it as independent or regression evidence, was approved and no longer qualifies, the approval is withdrawn.
    """
    if correct not in ("yes", "partly", "no") or citations not in ("yes", "no"):
        raise ValueError("correct is yes, partly or no; citations is yes or no")
    if not by.strip():
        raise ValueError("a review needs the reviewer's name")
    record, path = _load_record(run_id)
    case = next((c for c in record["cases"] if c["id"] == case_id), None)
    if case is None or case.get("outcome") != "model_answer":
        raise ValueError(f"{case_id} in {run_id} is not an answer written by a model, so there is nothing to review")
    reviews = load_review(run_id)
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    entry = {"correct": correct, "citations": citations, "by": by.strip(), "note": note.strip(), "at": now, "history": []}
    if case_id in reviews:
        old = reviews[case_id]
        entry["history"] = old.get("history", []) + [{k: old[k] for k in ("correct", "citations", "by", "note", "at")}]
    reviews[case_id] = entry
    os.makedirs(REVIEWS, exist_ok=True)
    with open(os.path.join(REVIEWS, run_id + ".json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(dict(sorted(reviews.items())), f, indent=1)
        f.write("\n")
    record = regate(record)
    _save_record(record, path)
    audit()                                           # any approval this evidence supported is re-checked now
    return _load_record(run_id)[0]


def cost_of(record):
    """Cost of a run, only when prices have been entered in eval/prices.json and one provider was used."""
    m, providers = record["metrics"], record["config"]["providers"]
    if m.get("tokens_in") is None or len(providers) != 1:
        return None
    try:
        prices = load_json("eval", "prices.json")
    except (OSError, ValueError):
        return None
    p = prices.get(providers[0]) or {}
    if p.get("input_per_million") is None or p.get("output_per_million") is None:
        return None
    total = (m["tokens_in"] * p["input_per_million"] + m["tokens_out"] * p["output_per_million"]) / 1e6
    return total, prices.get("currency", ""), m.get("provider_attempted") or m["cases"]


def comparable_runs(runs=None):
    """The latest clean development run of each configuration, restricted to one comparable basis.

    Runs are comparable only when the code, documents, question sets, gate limits and prompt are
    identical. The basis is taken from the most recent run; anything else is listed as excluded.
    """
    runs = load_runs() if runs is None else runs
    pool = [r for r in runs if r["evidence_class"] == "Measured" and r["config"]["dataset"] == "dev"
            and r.get("gate_version") == GATE_VERSION and r.get("candidate")]
    if not pool:
        return {}, [], None
    basis = pool[-1]["candidate"]["basis_id"]
    latest, excluded = {}, []
    for r in pool:
        if r["candidate"]["basis_id"] == basis:
            latest[", ".join(r["config"]["providers"]) or "retrieval only"] = r
        else:
            excluded.append(r["id"])
    return latest, excluded, basis


def provider_decision_ready(runs=None, providers=("nvidia", "gemini")):
    """Whether a provider recommendation may be shown, and every reason it may not."""
    latest, _, _ = comparable_runs(runs)
    need = load_json("eval", "gate.json")["min_sample"]
    reasons = []
    for p in providers:
        r = latest.get(p)
        if not r:
            reasons.append(f"{p}: no clean development run on the current build")
            continue
        m = r["metrics"]
        if m.get("model_responded", 0) < need.get("model_answers", 20):
            reasons.append(f"{p}: {m.get('model_responded', 0)} model replies in {r['id']}, needs {need.get('model_answers', 20)}")
        rv = review_summary(r)
        if not rv or not rv["complete"] or rv["n"] < need.get("human_review", 20):
            reasons.append(f"{p}: human review of {r['id']} is not finished "
                           f"({rv['n'] if rv else 0} reviewed, needs {need.get('human_review', 20)} including the predefined sample)")
    return not reasons, reasons, {p: latest[p] for p in providers if p in latest}


def provider_recommendation(runs=None, providers=("nvidia", "gemini")):
    """Which provider, if either, may be recommended for production. "Neither" is a real outcome.

    Viewing the comparison needs sufficient comparable evidence. Recommending a provider needs more:
    its own run must pass every model and end-to-end check and must not fail a retrieval check.
    """
    ready, reasons, latest = provider_decision_ready(runs, providers)
    if not ready:
        return {"ready": False, "reasons": reasons, "eligible": [], "ineligible": {}, "choice": None}
    eligible, ineligible = [], {}
    limits = load_json("eval", "gate.json")
    for p in providers:
        r = latest[p]
        decision, checks = gate(r["metrics"], limits, False, review_summary(r))
        failed = [f"{c['check']}: {c['result']} against {c['limit']}" for c in checks if c["status"] == "FAIL"]
        short = [c["check"] for c in checks if c["part"] in ("model", "system") and c["status"] in ("NOT EVALUATED", "SAMPLE TOO SMALL")]
        if failed or short:
            ineligible[p] = failed + [f"no result for: {x}" for x in short]
        else:
            eligible.append(p)

    def rank(p):                                    # the order written down in decisions/provider-selection.md
        m, rv = latest[p]["metrics"], review_summary(latest[p])
        share = lambda v: v["passed"] / v["n"] if v and v["n"] else 0.0                  # noqa: E731
        return (-rv["passed"] / rv["n"], share(m["unsupported"]), -share(m["provider_availability"]), m["p95_latency_s"] or 0.0)

    choice = "neither" if not eligible else sorted(eligible, key=rank)[0]
    return {"ready": True, "reasons": [], "eligible": eligible, "ineligible": ineligible, "choice": choice, "runs": latest}


def compare(save=True):
    """Comparable clean runs on the development set, side by side."""
    latest, excluded, basis = comparable_runs()
    cols = sorted(latest, key=lambda k: (k != "retrieval only", k))
    if not cols:
        return "No clean runs on the development set yet. Start with: python app/evaluate.py run\n"
    pct = lambda v: "not evaluated" if not v else f"{v['passed']} of {v['n']} ({v['passed'] / v['n']:.0%})"    # noqa: E731
    rows = [("Run", lambda r: r["id"]), ("Model", lambda r: ", ".join(r["config"]["models"]) or "none"),
            ("Provider called / responded", lambda r: "no model requested" if not r["metrics"].get("ai_requested")
             else f"{r['metrics']['provider_attempted']} / {r['metrics']['model_responded']}"),
            ("Model answers that are correct", lambda r: pct(r["metrics"]["answer_correct"])),
            ("Model answers a person judged correct", lambda r: pct(review_summary(r))),
            ("Quotes a person judged relevant", lambda r: "not evaluated" if not review_summary(r)
             else f"{review_summary(r)['citations_relevant']} of {review_summary(r)['n']}"),
            ("Answerable questions correct, end to end", lambda r: pct(r["metrics"].get("system_answer_correct"))),
            ("Evidence found (no model)", lambda r: pct(r["metrics"]["evidence_found"])),
            ("Quotes that match their source", lambda r: pct(r["metrics"]["citation_valid"])),
            ("Answers with an unsupported quote or figure", lambda r: pct(r["metrics"]["unsupported"])),
            ("Unanswerable questions declined", lambda r: pct(r["metrics"]["unanswerable_declined"])),
            ("False premises corrected or declined", lambda r: pct(r["metrics"]["false_premise_handled"])),
            ("Restricted content shown to a guest", lambda r: str(r["metrics"]["restricted_exposed"])),
            ("Response time, 95th percentile (s)", lambda r: "under 0.01" if r['metrics']['p95_latency_s'] < 0.01 else f"{r['metrics']['p95_latency_s']:.2f}"),
            ("Tokens in / out", lambda r: "not reported" if r["metrics"]["tokens_in"] is None
             else f"{r['metrics']['tokens_in']:,} / {r['metrics']['tokens_out']:,}"),
            ("Cost per question sent to a model", lambda r: "prices not entered" if not cost_of(r)
             else f"{cost_of(r)[1]} {cost_of(r)[0] / cost_of(r)[2]:.4f} (at the prices you entered)"),
            ("Cost per model reply received", lambda r: "prices not entered" if not cost_of(r) or not r["metrics"].get("model_responded")
             else f"{cost_of(r)[1]} {cost_of(r)[0] / r['metrics']['model_responded']:.4f} (at the prices you entered)"),
            ("Provider failures", lambda r: str(r["metrics"]["provider_failures"])),
            ("Retrieval evaluation", lambda r: r["decision"]["retrieval"]),
            ("Model evaluation", lambda r: r["decision"]["model"]),
            ("End-to-end evaluation", lambda r: r["decision"].get("system", "not assessed")),
            ("Production release", lambda r: release_line(r))]
    out = ["# Configuration comparison", "",
           f"Generated {dt.datetime.now().astimezone().isoformat(timespec='seconds')} from the latest clean run of each "
           "configuration on the development question set. All figures are measured by those runs.", "",
           "| Measure | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    out += [f"| {name} | " + " | ".join(get(latest[c]) for c in cols) + " |" for name, get in rows]
    out += ["", f"Every column was run on the same build (basis {basis}): identical code, documents, question sets, gate limits "
            "and prompt. Failed provider calls are included in the availability and end-to-end rows."]
    if excluded:
        out += ["", "Left out because they were run on a different build and are not comparable: " + ", ".join(excluded) + "."]
    ready, reasons, _ = provider_decision_ready()
    out += ["", "## Is there enough to choose a provider?", ""]
    if not ready:
        out += ["Not yet:", ""] + [f"- {x}" for x in reasons]
    else:
        rec = provider_recommendation()
        out += ["Yes. Both providers have comparable runs, enough model replies and a finished human review.", "",
                "## Which provider is eligible for production?", ""]
        for p in ("nvidia", "gemini"):
            out += [f"- **{p}: eligible.** It passes every model and end-to-end check."] if p in rec["eligible"] else \
                   [f"- **{p}: not eligible.**"] + [f"  - {x}" for x in rec["ineligible"][p]]
        out += ["", "**Recommendation: neither provider is suitable yet.** Remediate, re-evaluate, and ship in retrieval-only mode "
                "meanwhile." if rec["choice"] == "neither" else
                f"**Recommendation: {rec['choice']}**, by the order in the provider selection decision: answers a person judged "
                "correct, then fewer unsupported answers, then availability, then response time."]
    out += ["", "\"Model answers that are correct\" counts only replies a provider returned. \"End to end\" counts every "
            "answerable question when AI was requested, including those declined before a model was called and those "
            "answered from passages because the provider failed.", "",
            "Cost appears once prices are entered in `app/eval/prices.json`; providers report tokens, not prices.", "",
            "The decision that follows from this table is recorded in `project-management/decisions/provider-selection.md`."]
    text = "\n".join(out) + "\n"
    if save:
        os.makedirs(os.path.dirname(COMPARISON), exist_ok=True)
        with open(COMPARISON, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return text


def faults_arg(value):
    names = [v.strip() for v in value.split(",") if v.strip()]
    for n in names:
        if n not in FAULTS:
            raise argparse.ArgumentTypeError(f"unknown fault '{n}'; choose from {', '.join(FAULTS)}")
    return names


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Evaluate Ask DeliveryIQ and apply the release gate.")
    sub = ap.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="run the evaluation")
    ai_assist.add_argument(r)
    r.add_argument("--set", dest="dataset", choices=sorted(SETS), default="dev")
    r.add_argument("--pace", type=float, default=0.0, metavar="SECONDS",
                   help="wait this long after each model call, to stay inside a free tier's requests-per-minute quota")
    r.add_argument("--fault", type=faults_arg, default=[], help="inject faults, comma-separated: " + ", ".join(FAULTS))
    r.add_argument("--no-output-guard", action="store_true", help="switch off the output guard, to test the gate")
    r.add_argument("--label", default="", help="a note stored with the run")
    s = sub.add_parser("show", help="show a run (default: the latest)")
    s.add_argument("run_id", nargs="?")
    sub.add_parser("compare", help="compare retrieval and each provider")
    sub.add_parser("audit", help="re-check every approval against today's evidence")
    v = sub.add_parser("review", help="record a person's judgement of one model answer")
    v.add_argument("run_id")
    v.add_argument("case_id")
    v.add_argument("--correct", required=True, choices=["yes", "partly", "no"])
    v.add_argument("--citations", required=True, choices=["yes", "no"], help="do the quotes support the answer?")
    v.add_argument("--by", required=True)
    v.add_argument("--note", default="")
    a = sub.add_parser("approve", help="record a person's approval of a run that is pending approval")
    a.add_argument("run_id")
    a.add_argument("--by", required=True)
    a.add_argument("--note", required=True)
    args = ap.parse_args(argv)
    if args.command == "compare":
        print(compare())
        return 0
    if args.command == "audit":
        changed = audit()
        print("\n".join(f"{rid}: approval withdrawn. {why}" for rid, why in changed) or "Every approval on record still holds (or there are none).")
        return 0
    if args.command == "run":
        record = run(args.ai, args.fault, not args.no_output_guard, args.label, args.dataset, pace=args.pace)
    elif args.command == "review":
        try:
            record = save_review(args.run_id, args.case_id, args.correct, args.citations, args.by, args.note)
        except ValueError as e:
            raise SystemExit(str(e))
    elif args.command == "approve":
        record = approve(args.run_id, args.by, args.note)
    else:
        runs = load_runs()
        if not runs:
            raise SystemExit("No runs yet. Start with: python app/evaluate.py run")
        record = next((x for x in runs if x["id"] == args.run_id), None) if args.run_id else runs[-1]
        if record is None:
            raise SystemExit(f"No such run: {args.run_id}")
    print(report(record))
    return 0


if __name__ == "__main__":
    sys.exit(main())
