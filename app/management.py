#!/usr/bin/env python3
"""Write the management documents from the recorded evidence.

    python app/management.py        (also run by python app/evidence.py)

Four documents in project-management/ are generated, so their figures cannot drift from the
evidence: the release readiness summary, the provider selection decision, the business impact
report and the steering committee outline. Every figure is labelled measured, simulated,
target or not evaluated. Where there is no evidence the document says so; nothing is filled in.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import benchmark  # noqa: E402
import evaluate   # noqa: E402

PM = os.path.join(ROOT, "project-management")
NOTE = "Generated from the recorded evidence by `python app/management.py`. Do not edit by hand."
PUBLIC_STATUS = ("An experimental application exploring how generative AI can support project planning, stakeholder reporting, "
                 "delivery risk management and evidence-based release decisions. It includes automated evaluations, human review, "
                 "incident analysis and release controls. Production approval remains subject to independent validation.")


def count_tests(folder):
    import unittest
    return unittest.TestLoader().discover(os.path.join(ROOT, folder)).countTestCases()


def open_risks(limit=5):
    """The highest-scoring open risks from the RAID log."""
    rows = []
    with open(os.path.join(PM, "raid.md"), encoding="utf-8") as f:
        for line in f:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 8 and re.fullmatch(r"R\d+", cells[0]) and cells[7].lower() == "open" and cells[4].isdigit():
                rows.append((int(cells[4]), cells[0], cells[1], cells[5]))
    return sorted(rows, reverse=True)[:limit]


def pct(v):
    return "not evaluated" if not v or not v.get("n") else f"{v['passed']} of {v['n']} ({v['passed'] / v['n']:.0%})"


BUILD_PARTS = {"app_version": "application version", "source_hash": "code", "documents_hash": "project documents",
               "datasets": "question sets", "criteria_hash": "gate limits", "prompt_hash": "prompt or retrieval settings"}


def published(runs=None):
    """The release status and what blocks approval, as published documents should state them.

    Published documents must read the same wherever they are generated, so they compare a run with
    the repository (code, documents, question sets, limits, prompt) and not with the model settings
    in one computer's .env. `evaluate.py approve` and `evaluate.py audit` check those as well.
    """
    runs = evaluate.load_runs() if runs is None else runs
    status, run = evaluate.headline_status(runs, check_build=False)
    if not run:
        return None, None, []
    blockers = evaluate.approval_blockers(run, runs, check_build=False) if status != "APPROVED" else []
    was, now = run.get("candidate") or {}, evaluate.candidate([])
    changed = [label for key, label in BUILD_PARTS.items() if was and now.get(key) != was.get(key)]
    if changed:
        blockers.append("the repository has changed since this run: " + ", ".join(changed))
        if status == "APPROVED":
            status = "RE-APPROVAL REQUIRED"
    return status, run, blockers


def p95(values):
    values = sorted(values)
    return values[max(0, -(-95 * len(values) // 100) - 1)] if values else None


def model_summary(runs=None):
    """The latest comparable development run of each configuration, in the figures every page quotes.

    One place computes them, so the README, the website and the evidence centre cannot disagree.
    Runs made under an earlier version of the gate, or on a different build, are not included.
    """
    latest, _, basis = evaluate.comparable_runs(runs)
    out = {}
    for name, r in latest.items():
        if name == "retrieval only":
            continue
        m, rv = r["metrics"], evaluate.review_summary(r)
        times = [c["latency_s"] for c in r["cases"] if c.get("model_responded")]
        models = {}
        for c in r["cases"]:
            if c.get("model_responded"):
                models[c["model"]] = models.get(c["model"], 0) + 1
        out[name] = {"run": r["id"], "models": models, "correct": m["answer_correct"], "review": rv,
                     "unanswerable": m["unanswerable_declined"], "exposed": m["restricted_exposed"],
                     "substituted": m.get("restricted_answered", 0), "availability": m.get("provider_availability"),
                     "p95_all": m["p95_latency_s"], "p95_model": p95(times),
                     "median_model": sorted(times)[len(times) // 2] if times else None,
                     "model_gate": evaluate.current_decision(r)["model"], "system_gate": evaluate.current_decision(r).get("system"),
                     "release": evaluate.release_status(r, runs, check_build=False)}
    return out, basis


def share(v):
    return "not evaluated" if not v or not v.get("n") else f"{v['passed']} of {v['n']}"


def evaluation_sentence(runs=None):
    """One honest paragraph on where the AI evaluation stands, for pages that need a short statement."""
    models, _ = model_summary(runs)
    if not models:
        return ("No AI model's answers have been evaluated on the current build. The evaluation and the release gate are built and tested; "
                "the results will appear here once a provider has been run.")
    parts = []
    for name in sorted(models):
        x = models[name]
        human = f"; a person judged {share(x['review'])} reviewed answers correct" if x["review"] else ""
        parts.append(f"{name.upper() if name == 'nvidia' else name.capitalize()}: {share(x['correct'])} answerable development questions correct "
                     f"by the automatic check{human}")
    slow = [n for n, x in models.items() if x["p95_all"] and x["p95_all"] > evaluate.load_json("eval", "gate.json")["retrieval"]["p95_latency_max_s"]]
    return ("The assistant has been evaluated with " + " and ".join(n.upper() if n == "nvidia" else n.capitalize() for n in sorted(models))
            + " on invented project documents, with automatic checks and human review. " + ". ".join(parts) + ". "
            + ("Production approval is withheld: " + ("response time is over the limit for " + " and ".join("NVIDIA" if n == "nvidia" else n.capitalize() for n in sorted(slow)) + ", and " if slow else "")
               + "an independent question set does not exist yet."))


def facts():
    """Everything the documents report, gathered once."""
    runs = evaluate.load_runs()
    status, run, blockers = published(runs)
    latest = lambda ds: next((r for r in reversed(runs) if r["evidence_class"] == "Measured" and r["config"]["dataset"] == ds   # noqa: E731
                              and r.get("gate_version") == evaluate.GATE_VERSION), None)
    timings = benchmark.load()
    return {"runs": runs, "status": status or "no evaluation recorded", "run": run, "regression": latest("regression"),
            "independent": latest("independent"), "seal": evaluate.manifest(),
            "blockers": blockers,
            "tests": (count_tests("tools/tests"), count_tests("app/tests")),
            "provider": evaluate.provider_recommendation(runs), "benchmark": benchmark.summarise(timings), "timings": len(timings),
            "model_answers": sum(r["metrics"].get("model_responded", 0) for r in runs),
            "questions": {name: len(evaluate.load_json("eval", evaluate.SETS[name])) for name in ("dev", "regression")}}


def recommendation(f):
    s = f["status"]
    if s == "APPROVED":
        a = f["run"]["approval"]
        return f"**Release approved** by {a['by']} on {a['at'][:10]} for release candidate {f['run']['candidate']['id']}."
    return {"BLOCKED": "**Do not release.** The gate blocks the current build.",
            "INVESTIGATE": "**Do not release.** At least one check fails and needs investigating.",
            "APPROVAL SUSPENDED": "**Release suspended.** A newer evaluation of the approved candidate failed.",
            "RE-APPROVAL REQUIRED": "**Do not release until re-approved.** The evidence or the build changed after approval.",
            "PENDING APPROVAL": "**Ready for a named person's decision.** Every mandatory check passes."}.get(
                s, "**Do not release.** Mandatory evidence is missing. Continue as an experimental project.")


def impact_lines(f):
    if not f["timings"]:
        return ["Not evaluated. No manual-against-assisted timing has been recorded."]
    claimed = [r for r in f["benchmark"] if r["claim"]]
    out = [f"{f['timings']} timed attempts recorded across {len(f['benchmark'])} workflows (measured)."]
    out += [f"- {r['task']}: {r['saved'][0]:g} minutes saved per pair ({r['saved'][1]:.0%}), quality held." for r in claimed]
    out += [f"- {r['task']}: no productivity claim ({r['claim_reason']})." for r in f["benchmark"] if not r["claim"]]
    return out


def readiness(f):
    run, d = f["run"], (f["run"] or {}).get("decision", {})
    m = run["metrics"] if run else {}
    tools, app = f["tests"]
    out = ["# Release readiness review", "", NOTE, "", f"**Public status.** {PUBLIC_STATUS}", "",
           f"## Recommendation: {f['status']}", "", recommendation(f), "",
           "| Area | Status | Evidence | Class |", "|---|---|---|---|",
           f"| Scope | Ten tools, the app, evaluation, review, monitoring and the release gate are built | {tools + app} automated tests "
           f"({tools} tools, {app} app) | Measured |",
           f"| Quality: access control | Restricted content shown to a team member in {m.get('restricted_exposed', 'n/a')} of {m.get('cases', 'n/a')} "
           f"questions | {run['id'] if run else 'none'} | {'Measured' if run else 'Not evaluated'} |",
           "| Quality: access control under a fault | 16 of 80 exposed with one control off; 0 of 80 after two more controls | run-002, run-003 | Simulated |",
           f"| Retrieval evaluation | {d.get('retrieval', 'not evaluated')} on the development set, which was used for tuning | "
           f"{run['id'] if run else 'none'} | Measured, not independent |",
           f"| Regression set | Evidence found {pct(f['regression']['metrics']['evidence_found']) if f['regression'] else 'not run'}; unanswerable declined "
           f"{pct(f['regression']['metrics']['unanswerable_declined']) if f['regression'] else 'not run'} | "
           f"{f['regression']['id'] if f['regression'] else 'none'} | {'Measured' if f['regression'] else 'Not evaluated'} |",
           f"| Independent validation | {'Sealed: ' + str(f['seal']['questions']) + ' questions by ' + f['seal']['author'] if f['seal'] else 'No independent set exists yet'}; "
           f"{'run ' + f['independent']['id'] if f['independent'] else 'not run'} | `app/eval/independent.manifest.json` | "
           f"{'Measured' if f['independent'] else 'Not evaluated'} |",
           f"| AI model evaluation | {d.get('model', 'not evaluated')}: {f['model_answers']} model answers evaluated across all runs | "
           f"{run['id'] if run else 'none'} | {'Measured' if f['model_answers'] else 'Not evaluated'} |",
           f"| End-to-end evaluation | {d.get('system', 'not evaluated')} | {run['id'] if run else 'none'} | "
           f"{'Measured' if m.get('ai_requested') else 'Not evaluated'} |",
           f"| Provider | {'Recommendation: ' + f['provider']['choice'] if f['provider']['ready'] else 'Not decided: evidence incomplete'} | "
           "`decisions/provider-selection.md` | " + ("Measured" if f["provider"]["ready"] else "Not evaluated") + " |",
           f"| Business impact | {impact_lines(f)[0]} | `business-impact.md` | {'Measured' if f['timings'] else 'Not evaluated'} |",
           "", "## What stands between this build and an approval", ""]
    out += [f"- {b[0].upper() + b[1:]}." for b in f["blockers"]] or ["- Nothing. A named person can approve."]
    out += ["", "## Top open risks", "", "| Risk | Score | What is being done |", "|---|---:|---|"]
    out += [f"| {rid}: {text} | {score} | {action} |" for score, rid, text, action in open_risks()]
    out += ["", "## Dependencies", "",
            "- The owner's own computer and provider accounts, for every model evaluation.",
            "- A second person, to write or review the independent question set and ideally to repeat the benchmark.",
            "", "## Decisions outstanding", "",
            "- Which provider, if either, to use: after both are evaluated and reviewed.",
            "- Whether to act on the evidence-sufficiency finding (clarifying question, or letting the model judge borderline evidence): "
            "after the independent set exists.",
            "- When to publish: as an experimental case study now, or after the first model evaluation."]
    return "\n".join(out) + "\n"


def provider_decision(f):
    p = f["provider"]
    out = ["# AI provider selection decision", "", NOTE, "",
           "**Status:** " + ("Not decided. The evidence is incomplete." if not p["ready"] else
                             "Neither provider is suitable yet." if p["choice"] == "neither" else f"Recommended: {p['choice']}."), "",
           "## The three possible outcomes", "",
           "1. Select NVIDIA.", "2. Select Gemini.",
           "3. Select neither and remediate. The product then runs in retrieval-only mode, which shows the source passages without a written answer.", "",
           "Seeing the comparison needs both providers evaluated on the same build, with at least 20 model replies each and a finished "
           "human review. Recommending a provider needs more: its own run must pass every model and end-to-end check. If neither does, "
           "the answer is outcome 3, however the two compare with each other.", "",
           "## Evidence", ""]
    if not p["ready"]:
        out += ["Not evaluated. What is missing:", ""] + [f"- {x}" for x in p["reasons"]]
    else:
        out += ["| Criterion | " + " | ".join(sorted(p["runs"])) + " |", "|---|" + "---|" * len(p["runs"])]
        col = lambda fn: " | ".join(fn(p["runs"][k]) for k in sorted(p["runs"]))                     # noqa: E731
        rv = evaluate.review_summary
        out += [f"| Run | {col(lambda r: r['id'])} |", f"| Model that answered | {col(lambda r: ', '.join(r['config']['models']))} |",
                f"| Quality: correct, automatic | {col(lambda r: pct(r['metrics']['answer_correct']))} |",
                f"| Quality: correct, human review | {col(lambda r: pct(rv(r)))} |",
                f"| Quality: quotes judged relevant | {col(lambda r: str(rv(r)['citations_relevant']) + ' of ' + str(rv(r)['n']))} |",
                f"| Quality: unsupported answers | {col(lambda r: pct(r['metrics']['unsupported']))} |",
                f"| Reliability: responded when called | {col(lambda r: pct(r['metrics']['provider_availability']))} |",
                f"| Latency, 95th percentile | {col(lambda r: format(r['metrics']['p95_latency_s'], '.2f') + ' s')} |",
                f"| Cost per model reply | {col(lambda r: 'prices not entered' if not evaluate.cost_of(r) else evaluate.cost_of(r)[1] + ' ' + format(evaluate.cost_of(r)[0] / max(r['metrics']['model_responded'], 1), '.4f'))} |",
                f"| End to end: answerable correct | {col(lambda r: pct(r['metrics']['system_answer_correct']))} |",
                f"| Eligible for production | {col(lambda r: 'yes' if r['config']['providers'][0] in p['eligible'] else 'no')} |", ""]
        for name, why in p["ineligible"].items():
            out += [f"**{name} is not eligible:**", ""] + [f"- {x}" for x in why] + [""]
        out += ["All figures above are measured by the runs named."]
    out += ["", "## Criteria that figures do not settle", "",
            "| Criterion | NVIDIA | Gemini |", "|---|---|---|",
            "| Operational complexity | One model answered at setup; a fallback model is configured | The main model was repeatedly busy at setup; "
            "a fallback model answered |",
            "| Data handling | To be read from the provider's current terms for the tier in use, before any real project data is sent | The same. "
            "Free tiers may use prompts to improve the provider's products |",
            "| Vendor dependency | The app calls providers through one small layer and can switch with a command-line option | The same |", "",
            "Setup observations are from 22 December 2026 on the owner's computer and are not an evaluation.", "",
            "## How the recommendation is made", "",
            "1. A provider that exposes restricted content or fails any model or end-to-end check is not eligible.",
            "2. Among eligible providers: more answers a person judged correct, then fewer unsupported answers, then availability, then response time.",
            "3. Cost and data-handling terms are weighed by the owner before the recommendation is accepted.",
            "4. If none is eligible: neither, and remediation starts."]
    return "\n".join(out) + "\n"


def business_impact(f):
    out = ["# Business impact evaluation", "", NOTE, "",
           "**Question:** for five routine workflows, does DeliveryIQ get a project manager to an output they would send faster than working "
           "by hand, without the output getting worse?", "",
           "**Method:** paired trials, five pairs per workflow, alternating which method goes first, with quality scored for every attempt. "
           "See [benchmark/method.md](./benchmark/method.md).", "", "## Result", ""]
    out += [benchmark.report(benchmark.load()).split("\n", 2)[2].strip() if f["timings"] else
            "**Not evaluated.** No timing has been recorded, so there is no result and no saving is claimed anywhere in this project."]
    out += ["", "## What may be claimed", ""]
    out += [f"- {x.lstrip('- ')}" for x in impact_lines(f)]
    out += ["", "A saving is called a productivity improvement only when quality was scored in every pair and the assisted outputs are at "
            "least as good as the manual ones and at least 4 of 5. A faster output that is worse is reported as a time difference, with the reason."]
    return "\n".join(out) + "\n"


def steering(f):
    run = f["run"]
    m = run["metrics"] if run else {}
    tools, app = f["tests"]
    return "\n".join([
        "# Steering committee presentation: outline", "", NOTE, "",
        "Six slides, about ten minutes. Each slide has one message; the bullets are its evidence.", "",
        "## Slide 1. The problem and the opportunity", "",
        "**Message:** project managers spend hours each week assembling status, impact and risk views by hand, and cannot easily tell whether "
        "an AI assistant's answer about their project can be trusted.", "",
        "- Routine outputs: weekly report, change assessment, risk review, dependency view, meeting actions.",
        "- The opportunity is a first draft in seconds, with every figure traceable.",
        "- Size of the saving: " + ("see slide 4." if f["timings"] else "not measured yet (slide 4)."), "",
        "## Slide 2. What was built", "",
        "**Message:** a working application, not a concept.", "",
        "- Ten tools where code does the arithmetic and AI only reads and writes text.",
        "- A document assistant with three independent access controls.",
        f"- {tools + app} automated tests. Runs on a laptop with Python alone.", "",
        "## Slide 3. Delivery progress", "",
        "**Message:** built in days; successive outside reviews drove the hardening.", "",
        "- Each review's findings and what was done: change log.",
        "- Decisions, including those where the higher-risk option was taken knowingly: decision log.", "",
        "## Slide 4. AI evaluation and business impact", "",
        "**Message:** " + ("the evaluation machinery is complete and no AI model has been evaluated with it yet." if not f["model_answers"]
                           else f"{f['model_answers']} model answers have been evaluated."), "",
        f"- Restricted content shown to a team member: {m.get('restricted_exposed', 'n/a')} of {m.get('cases', 'n/a')} questions (measured).",
        f"- Retrieval on the regression questions: evidence found {pct(f['regression']['metrics']['evidence_found']) if f['regression'] else 'not run'} (measured).",
        f"- Model answer quality: {'see the provider decision' if f['model_answers'] else 'not evaluated'}.",
        "- Business impact: " + impact_lines(f)[0], "",
        "## Slide 5. Risks, the incident and what changed", "",
        "**Message:** a control was switched off on purpose, the gate caught it, and two more controls were added.", "",
        "- Simulated: 16 of 80 replies exposed restricted content with one control off; 0 of 80 after the fix.",
        *[f"- Open risk {rid}: {text}." for _, rid, text, _ in open_risks(3)], "",
        "## Slide 6. Release recommendation and the next decision", "",
        f"**Message:** {recommendation(f).replace('**', '')}", "",
        *([f"- {b[0].upper() + b[1:]}." for b in f["blockers"][:4]] or ["- Every mandatory check passes."]),
        "- Decision asked of the committee: fund the independent question set and a second reviewer, or stop at an experimental case study.", "",
    ]) + "\n"


DOCS = {"release-readiness.md": readiness, os.path.join("decisions", "provider-selection.md"): provider_decision,
        "business-impact.md": business_impact, "steering-committee-outline.md": steering}


def build(write=True):
    f = facts()
    out = {}
    for rel, make in DOCS.items():
        out[rel] = make(f)
        if write:
            with open(os.path.join(PM, rel), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(out[rel])
    return out


if __name__ == "__main__":
    build()
    print("Wrote: " + ", ".join(DOCS))
