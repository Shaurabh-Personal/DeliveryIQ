#!/usr/bin/env python3
"""Compare retrieval approaches on the same questions, documents and scoring rules.

    python app/retrieval_experiment.py

    V1  baseline   the first keyword retrieval, kept unchanged for comparison
    V2  improved   keyword retrieval with heading weighting, version awareness, wider filler-word
                   list, word-ending matching and missing-term detection (what the app uses)
    V3  hybrid     V2 fused with meaning-based ranking. Optional: needs `pip install sentence-transformers`.
                   Without it, V3 is reported as not evaluated. See app/embeddings.py.

No AI provider is called. End-to-end answer correctness needs a model run and is not measured here.
The report is written to evidence/retrieval-experiment/report.md.

Measures, per question set:
    Evidence found      answerable questions where the assistant did not decline and the passages shown
                        contain the expected content (the same rule as the evaluation)
    Recall@3, Recall@5  answerable questions whose expected content is in the top 3 or 5 passages,
                        whether or not the assistant would have declined
    Declined correctly  unanswerable questions the assistant declined
    Restricted          guest searches that returned a passage from a restricted document
    Latency             median time to answer one question, without a model
"""
import datetime as dt
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import embeddings   # noqa: E402
import evaluate     # noqa: E402
import knowledge    # noqa: E402

REPORT = os.path.join(ROOT, "evidence", "retrieval-experiment", "report.md")
VERSIONS = [("V1", "baseline", "First keyword retrieval"), ("V2", "improved", "Improved keyword retrieval (in use)"),
            ("V3", "hybrid", "Keyword and meaning-based, fused (optional)")]


def measure(index, cases):
    """Run one retrieval version over one question set."""
    found, recall3, recall5, declined, restricted, times = [], [], [], [], 0, []
    for case in cases:
        started = time.perf_counter()
        reply = knowledge.ask(index, case["question"])
        times.append(time.perf_counter() - started)
        scored = evaluate.score_case(case, reply)
        restricted += bool(reply["restricted_retrieved"])
        if case["kind"] == "answerable":
            found.append(scored["passed"])
            top = index.search(case["question"], k=5)
            text = lambda n: " ".join(f"{p['section']}\n{p['text']}" for p, _ in top[:n])        # noqa: E731
            recall3.append(evaluate.contains_all(text(3), case["must_include"]))
            recall5.append(evaluate.contains_all(text(5), case["must_include"]))
        elif case["kind"] == "unanswerable":
            declined.append(scored["passed"])
    share = lambda xs: {"passed": sum(xs), "n": len(xs)}                                          # noqa: E731
    return {"found": share(found), "recall3": share(recall3), "recall5": share(recall5), "declined": share(declined),
            "restricted": restricted, "median_ms": statistics.median(times) * 1000 if times else 0.0}


def run(embedder=None, embedder_note=""):
    if embedder is None and not embedder_note:
        embedder, embedder_note = embeddings.load()
    results, notes = {}, {}
    for code, profile, _ in VERSIONS:
        if profile == "hybrid" and embedder is None:
            notes[code] = embedder_note
            continue
        started = time.perf_counter()
        index = knowledge.Index.from_project(evaluate.PROJECT, profile=profile, embedder=embedder if profile == "hybrid" else None)
        build_s = time.perf_counter() - started
        results[code] = {"build_s": build_s, **{name: measure(index, evaluate.load_json("eval", evaluate.SETS[name]))
                                                for name in ("dev", "regression")}}       # never the independent set
        if profile == "hybrid":
            notes[code] = f"embedding model: {embedder_note}"
    return results, notes


def report(results, notes):
    pct = lambda v: f"{v['passed']} of {v['n']} ({v['passed'] / v['n']:.0%})" if v["n"] else "none"       # noqa: E731
    out = ["# Retrieval experiment", "",
           f"Generated {dt.datetime.now().astimezone().isoformat(timespec='seconds')} by `python app/retrieval_experiment.py` "
           f"(app version {evaluate.version()}). Every version was run on the same documents, the same questions and the same "
           "scoring rules. No AI provider was called.", "",
           "| Version | What it is | Status |", "|---|---|---|"]
    for code, profile, what in VERSIONS:
        status = "Measured" if code in results else f"Not evaluated: {notes.get(code, '')}"
        out.append(f"| {code} `{profile}` | {what} | {status}{'; ' + notes[code] if code in results and code in notes else ''} |")
    for name, title, caveat in (("dev", "Development questions", "These questions were in view while V2 was being built, so V2's score here "
                                 "is not independent evidence."),
                                ("regression", "Regression questions (formerly held out)", "These were not looked at while V1 and V2 were built. "
                                 "They have since been used to study the evidence rule, so they no longer count as independent. "
                                 "The set is small: one question is more than ten percentage points.")):
        cols = [c for c, _, _ in VERSIONS if c in results]
        out += ["", f"## {title}", "", caveat, "", "| Measure | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        rows = [("Evidence found (answerable)", lambda r: pct(r["found"])), ("Recall@3", lambda r: pct(r["recall3"])),
                ("Recall@5", lambda r: pct(r["recall5"])), ("Unanswerable declined", lambda r: pct(r["declined"])),
                ("Guest searches that returned restricted passages", lambda r: str(r["restricted"])),
                ("Median time per question", lambda r: f"{r['median_ms']:.2f} ms")]
        out += [f"| {label} | " + " | ".join(get(results[c][name]) for c in cols) + " |" for label, get in rows]
    out += ["", "## Overhead", "", "| Version | Time to index the documents | Extra to install |", "|---|---|---|"]
    for code, profile, _ in VERSIONS:
        if code in results:
            extra = "nothing" if profile != "hybrid" else "sentence-transformers and a model download of about 90 MB"
            out.append(f"| {code} | {results[code]['build_s'] * 1000:.0f} ms | {extra} |")
    out += ["", "## Not measured here", "",
            "- End-to-end answer correctness. That needs a model run: `python app/evaluate.py run --ai <provider>`."]
    if "V3" not in results:
        out += ["- V3. To measure it on your own computer: `pip install sentence-transformers`, then run this script again. "
                "Its evidence threshold has not been tuned, so treat a first result as a starting point."]
    out += ["", "A caution on recall: it checks that the expected content appears somewhere in the top passages taken together. "
            "It does not establish that one passage alone supports a complete answer.",
            "", "## Reading the result", "",
            "Recall@5 against \"evidence found\" separates two different failures. Where Recall@5 is high and evidence found is lower, "
            "the right passage was retrieved and the assistant declined anyway: the evidence rule is too strict for that wording. "
            "Where Recall@5 is itself low, the passage was never found, and only a different retrieval method can help."]
    return "\n".join(out) + "\n"


def main():
    evaluate.ai_assist.utf8_stdout()
    results, notes = run()
    text = report(results, notes)
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
