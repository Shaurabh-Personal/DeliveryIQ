#!/usr/bin/env python3
"""Risk register assistant.

Reads a project brief or plan and drafts a RAID log: Risks (scored and
ranked, each with a response and an early warning sign), Assumptions,
Issues and Dependencies. It also lists what the brief does not cover.

It works from a library of common project risk patterns
(risk_library.json). Each risk in the draft quotes the sentence of the
brief that triggered it, so the project manager can accept, edit or reject
it. The draft is a starting point for a risk workshop, not a replacement.

Usage:
    python risk_register.py sample-data/project-brief.md
    python risk_register.py brief.md -o raid-log.md --csv risks.csv
    python risk_register.py brief.md --ai openai,gemini   (adds project-specific risks)

With --ai, a model proposes risks specific to this project. Each must quote
the brief word for word or it is dropped; scores are checked and the ranking
is recalculated here. A risk proposed by two providers is marked with both.
"""
import argparse
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import ai_assist  # noqa: E402

ASSUMPTION = re.compile(r"\b(assum\w+|we expect|expected to|presum\w+)\b", re.I)
ISSUE = re.compile(r"\b(currently (blocked|delayed|unavailable)|already (late|delayed|behind)|is (blocked|delayed)|has not (been|yet)|outstanding issue)\b", re.I)
DEPENDENCY = re.compile(r"\b(depends? on|dependent on|dependency|waiting (on|for)|requires? .{0,40}from|provided by|supplied by)\b", re.I)
GAPS = [
    ("Sponsor or decision-maker", r"\b(sponsor|decision[- ]maker|accountable|steering)\b"),
    ("Budget", r"\b(budget|cost|funding)\b"),
    ("Acceptance or success criteria", r"\b(acceptance|success criteria|definition of done|threshold|measur\w+)\b"),
    ("Deadline or milestones", r"\b(deadline|milestone|go[- ]live|by \d|due)\b"),
    ("Out-of-scope statement", r"\b(out of scope|not in scope|excluded|excludes)\b"),
    ("Testing or quality approach", r"\b(test\w*|quality|QA)\b"),
]


def level(score):
    return "High" if score >= 15 else "Medium" if score >= 8 else "Low"


def sentences(text):
    body = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    body = re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", body, flags=re.M)
    parts = re.split(r"(?<=[.!?])\s+|\n+", body)
    return [re.sub(r"\s+", " ", p).strip() for p in parts if len(p.strip()) > 12]


def analyse(text, library):
    sents = sentences(text)
    risks = []
    for entry in library:
        pattern = re.compile("|".join(entry["triggers"]), re.I)
        hits = [s for s in sents if pattern.search(s)]
        if hits:
            score = entry["probability"] * entry["impact"]
            risks.append({**entry, "score": score, "level": level(score),
                          "evidence": hits[0], "mentions": len(hits), "found_by": ["library"]})
    risks.sort(key=lambda r: (-r["score"], -r["mentions"], r["id"]))
    for n, r in enumerate(risks, 1):
        r["ref"] = f"R{n}"
    return {
        "risks": risks,
        "assumptions": [s for s in sents if ASSUMPTION.search(s)],
        "issues": [s for s in sents if ISSUE.search(s)],
        "dependencies": [s for s in sents if DEPENDENCY.search(s)],
        "gaps": [name for name, pat in GAPS if not re.search(pat, text, re.I)],
    }


PROMPT = """Below is a project brief and the risk categories a pattern library already found in it.
List up to six further risks that are specific to this project and that the library would not know about.

Return JSON in exactly this shape:
{"risks": [{"risk": "...", "category": "...", "probability": 3, "impact": 4,
            "quote": "...", "mitigation": "...", "warning": "..."}]}

Rules:
- "risk" is one sentence: what could happen and what it would cause.
- "quote" is the sentence of the brief the risk comes from, copied word for word.
- "probability" and "impact" are whole numbers from 1 (low) to 5 (high).
- "mitigation" is one concrete response. "warning" is an early sign that the risk is starting to happen.
- Do not repeat a risk the library already found. If there is nothing to add, return {"risks": []}.
"""


def ai_merge(a, brief, replies):
    """Add AI-proposed risks that pass the checks, then re-rank the register.

    A proposal is kept only if its quote is word for word in the brief and
    its scores are whole numbers from 1 to 5. The score and level are
    calculated here, the same way as for library risks.
    """
    stats = {"proposed": 0, "rejected": 0, "added": 0, "confirmed": 0, "providers": list(replies)}
    added = []
    for provider, data in replies.items():
        proposed = data.get("risks") if isinstance(data.get("risks"), list) else []
        for raw in proposed:
            stats["proposed"] += 1
            if not isinstance(raw, dict):
                stats["rejected"] += 1
                continue
            p, i = ai_assist.as_int(raw.get("probability"), 1, 5), ai_assist.as_int(raw.get("impact"), 1, 5)
            text = raw.get("risk")
            if p is None or i is None or not isinstance(text, str) or not text.strip() \
                    or not ai_assist.grounded(raw.get("quote"), brief):
                stats["rejected"] += 1
                continue
            quote = raw["quote"].strip()
            twin = next((r for r in added if ai_assist.squash(r["evidence"]) == ai_assist.squash(quote)), None)
            if twin:
                if provider not in twin["found_by"]:
                    twin["found_by"].append(provider)
                    stats["confirmed"] += 1
                continue
            added.append({"id": "ai", "category": str(raw.get("category") or "Project-specific").strip()[:30],
                          "risk": text.strip(), "probability": p, "impact": i, "score": p * i,
                          "level": level(p * i), "response": "Mitigate",
                          "mitigation": str(raw.get("mitigation") or "[add a response]").strip(),
                          "warning": str(raw.get("warning") or "[add an early warning sign]").strip(),
                          "evidence": quote, "mentions": 1, "found_by": [provider]})
            stats["added"] += 1
    a["risks"] = sorted(a["risks"] + added, key=lambda r: (-r["score"], -len(r["found_by"]), r["id"]))
    for n, r in enumerate(a["risks"], 1):
        r["ref"] = f"R{n}"
    a["ai"] = stats
    return a


def source_of(r):
    return "Library" if r["found_by"] == ["library"] else "AI: " + ai_assist.names(r["found_by"])


def title_of(text, fallback):
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return m.group(1).strip() if m else fallback


def render(a, title):
    out = [f"# RAID log (draft): {title}", "",
           "Drafted from the project brief by pattern matching. Review each line with the team; "
           "owners and dates are for the project manager to assign.", "",
           f"**Risks found:** {len(a['risks'])} "
           f"({sum(r['level'] == 'High' for r in a['risks'])} high, "
           f"{sum(r['level'] == 'Medium' for r in a['risks'])} medium, "
           f"{sum(r['level'] == 'Low' for r in a['risks'])} low)", "",
           "## Risks", "", "Score = probability x impact, each on a 1 to 5 scale.", ""]
    ai = a.get("ai")
    if ai:
        out += [f"**AI check ({ai_assist.names(ai['providers']) or 'no provider answered'}):** {ai['proposed']} risks proposed, "
                f"{ai['added']} added, {ai['rejected']} rejected because the quote was not in the brief or a score "
                "was out of range. Scores on AI rows are the model's judgment; review them.", ""]
    out += ["| Ref | Category | Risk | P | I | Score | Level | Response | Owner |" + (" Source |" if ai else ""),
            "|---|---|---|---|---|---|---|---|---|" + ("---|" if ai else "")]
    for r in a["risks"]:
        out.append(f"| {r['ref']} | {r['category']} | {r['risk']} | {r['probability']} | {r['impact']} | "
                   f"{r['score']} | {r['level']} | {r['response']} | [assign] |" + (f" {source_of(r)} |" if ai else ""))
    out += ["", "### Risk detail", ""]
    for r in a["risks"]:
        out += [f"**{r['ref']} {r['category']} ({r['level']}, score {r['score']})**", "",
                f"- From the brief: \"{r['evidence']}\"",
                f"- Response: {r['mitigation']}",
                f"- Early warning sign: {r['warning']}", ""]
    for heading, key, empty in (("Assumptions", "assumptions", "None stated in the brief."),
                                ("Issues", "issues", "None stated in the brief."),
                                ("Dependencies", "dependencies", "None stated in the brief.")):
        out += [f"## {heading}", ""]
        out += [f"- {s}" for s in a[key]] or [f"- {empty}"]
        out += [""]
    out += ["## Not covered in the brief", ""]
    out += [f"- {g}: not mentioned. Confirm before baselining the plan." for g in a["gaps"]] or \
           ["- The brief covers sponsor, budget, acceptance criteria, dates, scope limits and testing."]
    return "\n".join(out) + "\n"


def write_csv(a, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Ref", "Category", "Risk", "Probability", "Impact", "Score", "Level",
                    "Response", "Mitigation", "Early warning sign", "Owner", "Status", "Source"])
        for r in a["risks"]:
            w.writerow([r["ref"], r["category"], r["risk"], r["probability"], r["impact"], r["score"],
                        r["level"], r["response"], r["mitigation"], r["warning"], "", "Open", source_of(r)])


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Draft a RAID log from a project brief.")
    ap.add_argument("brief_path")
    ap.add_argument("--library", default=os.path.join(HERE, "risk_library.json"))
    ap.add_argument("-o", "--output", help="write the RAID log to this file")
    ap.add_argument("--csv", help="also write the risks to this CSV file")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    with open(args.brief_path, encoding="utf-8-sig") as f:
        brief = f.read()
    with open(args.library, encoding="utf-8") as f:
        library = json.load(f)
    result = analyse(brief, library)
    if args.ai:
        found = ", ".join(sorted({r["category"] for r in result["risks"]})) or "none"
        prompt = f"{PROMPT}\nCATEGORIES ALREADY FOUND: {found}\n\nBRIEF:\n{brief}"
        ai_merge(result, brief, ai_assist.collect(args.ai, prompt))
    log = render(result, title_of(brief, os.path.basename(args.brief_path)))
    if args.csv:
        write_csv(result, args.csv)
        print(f"Wrote {args.csv}")
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(log)
        print(f"Wrote {args.output}")
    else:
        print(log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
