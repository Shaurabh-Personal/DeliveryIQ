#!/usr/bin/env python3
"""Record and summarise manual-against-assisted timings (project-management/benchmark/timing-sheet.csv).

    python app/benchmark.py

Trials are paired: the same person does one task both ways on inputs of similar size, and both
rows carry the same pair number. A time saving is reported only for a task with at least five
complete pairs, as the median of the per-pair differences. Anything less is reported as not
enough to compare. Nothing here is estimated.

A time saving is called a productivity improvement only when quality held up: every complete
pair has a quality score for both attempts, the assisted outputs are at least as good as the
manual ones, at least "would send with minor edits" (4 of 5), and no more errors were found
in them later. Otherwise the report shows the time difference and says why it is not a claim.
"""
import csv
import os
import statistics
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHEET = os.path.join(ROOT, "project-management", "benchmark", "timing-sheet.csv")
MIN_PAIRS = 5
ACCEPTABLE_QUALITY = 4     # 4 of 5: would send with minor edits


FIELDS = ["task", "pair", "method", "order", "person", "input_file", "minutes", "tool_minutes", "review_minutes",
          "correction_minutes", "errors_found", "quality", "ai_cost", "notes"]
TASKS = ["Weekly stakeholder report", "Scope change assessment", "Risk identification",
         "Dependency analysis", "Meeting action extraction"]


def _number(value, name, required=False):
    text = (value or "").strip()
    if not text:
        if required:
            raise ValueError(f"{name} is required")
        return None
    try:
        n = float(text)
    except ValueError:
        raise ValueError(f"{name} must be a number, not '{text}'")
    if n < 0 or n > 1000:
        raise ValueError(f"{name} must be between 0 and 1000")
    return n


def load(path=SHEET):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = []
        for r in csv.DictReader(f):
            if not (r.get("task") or "").strip():
                continue
            method = r["method"].strip().lower()
            if method not in ("manual", "assisted"):
                raise SystemExit(f"method must be 'manual' or 'assisted', not '{r['method']}'")
            rows.append({"task": r["task"].strip(), "method": method, "person": (r.get("person") or "").strip(),
                         "pair": (r.get("pair") or "").strip(), "order": (r.get("order") or "").strip().lower(),
                         "quality": _number(r.get("quality"), "quality"), "ai_cost": _number(r.get("ai_cost"), "ai_cost"),
                         "minutes": float(r["minutes"]), "errors": _number(r.get("errors_found"), "errors_found"),
                         "review": _number(r.get("review_minutes"), "review_minutes"),
                         "correction": _number(r.get("correction_minutes"), "correction_minutes")})
        return rows


def add(row, path=SHEET):
    """Append one timed attempt to the sheet. `minutes` is the whole time, start to an output you would send."""
    task, method, person = (row.get("task") or "").strip(), (row.get("method") or "").strip().lower(), (row.get("person") or "").strip()
    if not task or not person:
        raise ValueError("task and person are required")
    if method not in ("manual", "assisted"):
        raise ValueError("method is manual or assisted")
    pair, order = (row.get("pair") or "").strip(), (row.get("order") or "").strip().lower()
    if not pair.isdigit() or not 1 <= int(pair) <= 999:
        raise ValueError("pair is a number from 1 to 999; use the same number for the manual and the assisted attempt")
    if order not in ("first", "second"):
        raise ValueError("order is first or second: which method you did first in this pair")
    quality = _number(row.get("quality"), "quality")
    if quality is not None and not 1 <= quality <= 5:
        raise ValueError("quality is a score from 1 (unusable) to 5 (would send as it is)")
    existing = [r for r in load(path) if r["task"] == task and r["pair"] == pair and r["person"] == person]
    if any(r["method"] == method for r in existing):
        raise ValueError(f"pair {pair} of this task already has a {method} attempt by {person}")
    if any(r["order"] == order for r in existing):
        raise ValueError(f"the other attempt in pair {pair} is already marked '{order}'")
    clean = {"task": task[:80], "pair": pair, "method": method, "order": order, "quality": quality, "person": person[:60], "input_file": (row.get("input_file") or "").strip()[:120],
             "minutes": _number(row.get("minutes"), "minutes", required=True), "notes": (row.get("notes") or "").strip()[:300]}
    for k in ("tool_minutes", "review_minutes", "correction_minutes", "errors_found", "ai_cost"):
        clean[k] = _number(row.get(k), k)
    parts = sum(clean[k] or 0 for k in ("tool_minutes", "review_minutes", "correction_minutes"))
    if parts > clean["minutes"] + 1e-9:
        raise ValueError("tool, review and correction minutes add up to more than the total minutes")
    with open(path, newline="", encoding="utf-8-sig") as f:
        header = next(csv.reader(f), [])
    if header != FIELDS:
        raise ValueError("the timing sheet's header row has been changed; expected: " + ",".join(FIELDS))
    with open(path, "a", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, FIELDS).writerow({k: ("" if clean[k] is None else f"{clean[k]:g}" if isinstance(clean[k], float) else clean[k])
                                            for k in FIELDS})
    return clean


def summarise(rows):
    tasks = defaultdict(list)
    for r in rows:
        tasks[r["task"]].append(r)
    out = []
    for task in sorted(tasks):
        mine = tasks[task]
        by = lambda m: [r for r in mine if r["method"] == m]                                        # noqa: E731
        stat = lambda rs: (statistics.median(x["minutes"] for x in rs), min(x["minutes"] for x in rs),    # noqa: E731
                           max(x["minutes"] for x in rs), len(rs)) if rs else None
        pairs = defaultdict(dict)
        for r in mine:
            if r.get("pair"):
                pairs[(r["person"], r["pair"])][r["method"]] = r
        complete = [p for p in pairs.values() if len(p) == 2]
        diffs = [p["manual"]["minutes"] - p["assisted"]["minutes"] for p in complete]
        checking = [(r.get("review") or 0) + (r.get("correction") or 0) for r in by("assisted")
                    if r.get("review") is not None or r.get("correction") is not None]
        errors = {m: (sum(r["errors"] for r in by(m) if r.get("errors") is not None),
                      sum(r.get("errors") is not None for r in by(m))) for m in ("manual", "assisted")}
        quality = {m: statistics.median(q) if (q := [r["quality"] for r in by(m) if r.get("quality") is not None]) else None
                   for m in ("manual", "assisted")}
        row = {"task": task, "people": len({r["person"] for r in mine} - {""}), "manual": stat(by("manual")),
               "assisted": stat(by("assisted")), "pairs": len(complete), "saved": None,
               "manual_first": sum(p["manual"].get("order") == "first" for p in complete),
               "errors": {m: v for m, v in errors.items() if v[1]}, "quality": quality,
               "checking": statistics.median(checking) if checking else None}
        costs = [r["ai_cost"] for r in by("assisted") if r.get("ai_cost") is not None]
        row["ai_cost"] = statistics.median(costs) if costs else None
        row["claim"], row["claim_reason"] = False, f"fewer than {MIN_PAIRS} complete pairs"
        if len(complete) >= MIN_PAIRS:
            d, m = statistics.median(diffs), statistics.median(p["manual"]["minutes"] for p in complete)
            row["saved"] = (d, d / m if m else 0.0, min(diffs), max(diffs))
            # Quality is judged on the same complete pairs as the time.
            scored = [p for p in complete if p["manual"].get("quality") is not None and p["assisted"].get("quality") is not None]
            qm = statistics.median(p["manual"]["quality"] for p in scored) if scored else None
            qa = statistics.median(p["assisted"]["quality"] for p in scored) if scored else None
            counted = [p for p in complete if p["manual"].get("errors") is not None and p["assisted"].get("errors") is not None]
            if len(scored) < len(complete):
                row["claim_reason"] = f"quality was scored in only {len(scored)} of {len(complete)} pairs"
            elif qa < ACCEPTABLE_QUALITY:
                row["claim_reason"] = f"assisted quality is {qa:g} of 5, below the acceptable level of {ACCEPTABLE_QUALITY}"
            elif qa < qm:
                row["claim_reason"] = f"assisted quality ({qa:g}) is lower than manual quality ({qm:g})"
            elif counted and sum(p["assisted"]["errors"] for p in counted) > sum(p["manual"]["errors"] for p in counted):
                row["claim_reason"] = "more errors were found later in the assisted outputs than in the manual ones"
            elif d <= 0:
                row["claim_reason"] = "the assisted method was not faster"
            else:
                row["claim"], row["claim_reason"] = True, "faster, with quality at least equal and acceptable"
        out.append(row)
    return out


def report(rows):
    if not rows:
        return ("# Benchmark\n\nNot evaluated: the timing sheet is empty. See project-management/benchmark/method.md.\n")
    cell = lambda v: "none" if not v else f"{v[0]:g} min (range {v[1]:g} to {v[2]:g}, {v[3]} attempts)"     # noqa: E731
    err = lambda r, k: "not recorded" if k not in r["errors"] else f"{r['errors'][k][0]:g} in {r['errors'][k][1]} attempts"   # noqa: E731
    q = lambda v: "not recorded" if v is None else f"{v:g}"                                                               # noqa: E731
    summary = summarise(rows)
    out = ["# Benchmark: manual against assisted", "",
           "Measured from the timing sheet. Medians, with the range and number of attempts. Assisted time is the whole "
           "time to an output you would send: running the tool, reading its output and correcting it.",
           "", "| Task | Manual | Assisted, including review | Of which review and correction | Complete pairs | Time saved per pair | "
           "Quality 1 to 5 (manual / assisted) | Errors found later (manual / assisted) | AI cost per assisted attempt | "
           "Productivity improvement? | People |",
           "|---|---|---|---|---:|---|---|---|---|---|---:|"]
    for r in summary:
        saved = (f"{r['saved'][0]:g} min ({r['saved'][1]:.0%}), range {r['saved'][2]:g} to {r['saved'][3]:g}" if r["saved"]
                 else f"not enough pairs (need {MIN_PAIRS})")
        claim = ("Yes: " if r["claim"] else "Not claimed: ") + r["claim_reason"]
        cost = "not recorded" if r["ai_cost"] is None else f"{r['ai_cost']:g}"
        checking = "not recorded" if r["checking"] is None else f"{r['checking']:g} min"
        out.append(f"| {r['task']} | {cell(r['manual'])} | {cell(r['assisted'])} | {checking} | {r['pairs']} | {saved} | "
                   f"{q(r['quality']['manual'])} / {q(r['quality']['assisted'])} | {err(r, 'manual')} / {err(r, 'assisted')} | {cost} | {claim} | {r['people']} |")
    lopsided = [r["task"] for r in summary if r["pairs"] >= 2 and abs(2 * r["manual_first"] - r["pairs"]) > 1]
    if lopsided:
        out += ["", "Caution: in these tasks one method was usually done first, which favours the other: " + ", ".join(lopsided)
                + ". Alternate which method goes first."]
    if any(r["people"] < 2 for r in summary):
        out += ["", "Caution: one person timing their own tool is biased. Treat these figures as indicative until a second person repeats them."]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    for stream in (sys.stdout,):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    print(report(load()))
