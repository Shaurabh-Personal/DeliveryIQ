#!/usr/bin/env python3
"""Why are relevant passages retrieved and then rejected? An experiment on the evidence rule.

    python app/sufficiency_experiment.py

The assistant declines when the best passages cover less than 60% of the question's key terms
(weighted by rarity). The retrieval experiment showed that for some questions the right passage
is retrieved and the assistant declines anyway. This script measures that rule on its own:

    Incorrect refusal      an answerable question declined although the expected content is in
                           the passages that would have been shown
    Incorrect acceptance   an unanswerable question for which passages would have been shown
    Clarification band     what would happen if, just below the threshold, the assistant asked
                           "did you mean one of these sections?" instead of declining

It changes nothing in the app. No AI provider is called. The independent set is never read.
The report is written to evidence/sufficiency-experiment/report.md.
"""
import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import evaluate     # noqa: E402
import knowledge    # noqa: E402

REPORT = os.path.join(ROOT, "evidence", "sufficiency-experiment", "report.md")
SETS = ("dev", "regression")                    # never "independent"
THRESHOLDS = [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70]
BANDS = [0.30, 0.40, 0.50]


def observe(index, cases):
    """For each question: how well the evidence covers it, and whether the expected content was retrieved."""
    rows = []
    for c in cases:
        if c["kind"] == "restricted":
            continue
        hits = index.search(c["question"])
        unknown = index.unknown_terms(c["question"])
        text = lambda n: " ".join(f"{p['section']}\n{p['text']}" for p, _ in hits[:n])            # noqa: E731
        present = bool(hits) and evaluate.contains_all(text(knowledge.TOP_K), c["must_include"]) if c.get("must_include") else None
        rows.append({"id": c["id"], "kind": c["kind"], "coverage": index.coverage(c["question"], hits, unknown) if hits else 0.0,
                     "unknown": unknown, "present": present,
                     "present_top3": bool(hits) and evaluate.contains_all(text(3), c["must_include"]) if c.get("must_include") else None})
    return rows


def at_threshold(rows, t):
    ans = [r for r in rows if r["kind"] == "answerable"]
    un = [r for r in rows if r["kind"] == "unanswerable"]
    return {"answered": sum(r["present"] and r["coverage"] >= t for r in ans),
            "incorrect_refusals": sum(r["present"] and r["coverage"] < t for r in ans),
            "not_retrieved": sum(not r["present"] for r in ans), "answerable": len(ans),
            "incorrect_acceptances": sum(r["coverage"] >= t for r in un), "unanswerable": len(un)}


def band(rows, low, high=knowledge.MIN_COVERAGE):
    inside = [r for r in rows if low <= r["coverage"] < high]
    ans = [r for r in inside if r["kind"] == "answerable"]
    return {"answerable": len(ans), "helpful": sum(bool(r["present_top3"]) for r in ans),
            "unanswerable": sum(r["kind"] == "unanswerable" for r in inside),
            "false_premise": sum(r["kind"] == "false_premise" for r in inside)}


def run():
    index = knowledge.Index.from_project(evaluate.PROJECT)
    return {name: observe(index, evaluate.load_json("eval", evaluate.SETS[name])) for name in SETS}


def report(data):
    out = ["# Evidence sufficiency experiment", "",
           f"Generated {dt.datetime.now().astimezone().isoformat(timespec='seconds')} by `python app/sufficiency_experiment.py` "
           f"(app version {evaluate.version()}). Measured on the development and regression questions with the retrieval the app uses. "
           "No AI provider was called and the app's behaviour was not changed.", "",
           f"The rule in use: decline when evidence coverage is below {knowledge.MIN_COVERAGE:.0%}.", "",
           "Both sets have now been used to study this rule, so neither is independent evidence for any change that follows. "
           "A change must be confirmed on the sealed independent set."]
    for name in SETS:
        rows = data[name]
        out += ["", f"## {evaluate.SET_NAMES[name].capitalize()} questions", "",
                "| Threshold | Answerable: evidence accepted | Incorrect refusals | Expected content not retrieved | Unanswerable: incorrectly accepted |",
                "|---:|---|---|---|---|"]
        for t in THRESHOLDS:
            r = at_threshold(rows, t)
            mark = " (in use)" if abs(t - knowledge.MIN_COVERAGE) < 1e-9 else ""
            out.append(f"| {t:.2f}{mark} | {r['answered']} of {r['answerable']} | {r['incorrect_refusals']} | {r['not_retrieved']} | "
                       f"{r['incorrect_acceptances']} of {r['unanswerable']} |")
        out += ["", "If the assistant asked a clarifying question in a band just below the threshold, instead of declining:", "",
                "| Band of coverage | Answerable questions in it | Of those, right section among the three offered | Unanswerable questions that would get a "
                "clarification instead of a decline | False-premise questions in it |", "|---|---:|---:|---:|---:|"]
        for low in BANDS:
            b = band(rows, low)
            out.append(f"| {low:.2f} to {knowledge.MIN_COVERAGE:.2f} | {b['answerable']} | {b['helpful']} | {b['unanswerable']} | {b['false_premise']} |")
        refused = [r for r in rows if r["kind"] == "answerable" and r["present"] and r["coverage"] < knowledge.MIN_COVERAGE]
        if refused:
            out += ["", "Incorrect refusals at the threshold in use:", ""]
            out += [f"- {r['id']}: coverage {r['coverage']:.2f}" + (f"; terms the documents never use: {', '.join(r['unknown'])}" if r["unknown"] else "")
                    for r in refused]
    out += ["", "## What is and is not measured", "",
            "- \"Expected content retrieved\" means the patterns a correct reply must contain appear somewhere in the passages shown. "
            "It does not prove that any one passage alone supports a complete answer.",
            "- \"Right section among the three offered\" is the same test on the top three passages. Whether a person would pick the right one "
            "(clarification success) needs people and is not evaluated.",
            "- Citation relevance, answer completeness and end-to-end task success need model answers and a human review. Not evaluated here.",
            "- The regression set has 8 answerable and 6 unanswerable questions. One question moves a rate by more than ten percentage points."]
    return "\n".join(out) + "\n"


def main():
    evaluate.ai_assist.utf8_stdout()
    text = report(run())
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
