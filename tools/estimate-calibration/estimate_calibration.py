#!/usr/bin/env python3
"""Estimate calibration.

Compares what the team estimated with what the work actually took, by type
of work, and turns the difference into a correction factor. Answers three
questions: how far off are our estimates, in which kind of work, and what
should we multiply the next estimate by?

For each work type it reports the typical overrun (median of actual /
estimate), a cautious factor that covered 80% of past items, and the share
of items that landed within 25% of the estimate.

Usage:
    python estimate_calibration.py sample-data/history.csv
    python estimate_calibration.py history.csv --estimate 9 --type Integration
    python estimate_calibration.py history.csv --factors factors.json -o calibration.md

Columns: Item, Type, Estimate days, Actual days

The factors file can be passed to the scope change analyzer with
--calibration, so that change requests are sized from the team's record.
"""
import argparse
import csv
import json
import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ai_assist  # noqa: E402

MIN_SAMPLE = 5        # fewer items than this: fall back to the overall factor
TOLERANCE = 0.25      # "accurate" means actual within 25% of the estimate


def percentile(values, p):
    """Linear-interpolated percentile, p from 0 to 100."""
    v = sorted(values)
    if len(v) == 1:
        return v[0]
    k = (len(v) - 1) * p / 100
    lo, hi = math.floor(k), math.ceil(k)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def load(path):
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            est, act = float(r["Estimate days"]), float(r["Actual days"])
            if est <= 0 or act <= 0:
                raise SystemExit(f"{r['Item']}: estimate and actual must be above zero")
            rows.append({"item": r["Item"].strip(), "type": r["Type"].strip(), "est": est, "act": act})
    if not rows:
        raise SystemExit("The history file has no rows.")
    return rows


def stats(rows):
    ratios = [r["act"] / r["est"] for r in rows]
    return {"n": len(rows), "median": percentile(ratios, 50), "p80": percentile(ratios, 80),
            "accurate": sum(abs(x - 1) <= TOLERANCE for x in ratios) / len(ratios),
            "over": sum(x > 1 for x in ratios) / len(ratios),
            "est": sum(r["est"] for r in rows), "act": sum(r["act"] for r in rows)}


def analyse(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["type"]].append(r)
    overall = stats(rows)
    types = {}
    for name, items in sorted(groups.items()):
        s = stats(items)
        s["reliable"] = s["n"] >= MIN_SAMPLE
        types[name] = s
    worst = sorted(rows, key=lambda r: -(r["act"] / r["est"]))[:3]
    return {"overall": overall, "types": types, "worst": worst}


def factors(a):
    """Factors to apply to new estimates. Types with too little history use the overall figures."""
    out = {"overall": {"likely": round(a["overall"]["median"], 2), "cautious": round(a["overall"]["p80"], 2)},
           "types": {}}
    for name, s in a["types"].items():
        src = s if s["reliable"] else a["overall"]
        out["types"][name] = {"likely": round(src["median"], 2), "cautious": round(src["p80"], 2),
                              "based_on": name if s["reliable"] else "overall", "sample": s["n"]}
    return out


def calibrate(f, estimate, work_type):
    entry = f["types"].get(work_type)
    used = entry["based_on"] if entry else "overall"
    entry = entry or f["overall"]
    return {"type": work_type, "estimate": estimate, "likely": estimate * entry["likely"],
            "cautious": estimate * entry["cautious"], "based_on": used}


def render(a, title, cal=None):
    o = a["overall"]
    out = [f"# {title}", "", f"**Items analysed:** {o['n']}  ",
           f"**Overall:** work took {o['median']:.2f} times the estimate at the median; "
           f"{o['accurate'] * 100:.0f}% of items landed within {TOLERANCE * 100:.0f}% of the estimate; "
           f"{o['over'] * 100:.0f}% ran over", "", "## By type of work", "",
           "| Type | Items | Estimated | Actual | Typical factor | Cautious factor (80%) | Within 25% | Note |",
           "|---|---:|---:|---:|---:|---:|---:|---|"]
    for name, s in sorted(a["types"].items(), key=lambda kv: -kv[1]["median"]):
        note = "" if s["reliable"] else f"Fewer than {MIN_SAMPLE} items: use the overall factor"
        out.append(f"| {name} | {s['n']} | {s['est']:g} | {s['act']:g} | {s['median']:.2f} | {s['p80']:.2f} | "
                   f"{s['accurate'] * 100:.0f}% | {note} |")
    out += ["", "How to read it: a typical factor of 1.40 means this kind of work usually takes 40% longer than "
            "estimated. Multiply a new estimate by the typical factor for a realistic figure, and by the cautious "
            "factor for a commitment you can keep four times out of five.", "", "## Findings", ""]
    reliable = {k: v for k, v in a["types"].items() if v["reliable"]}
    if reliable:
        hi = max(reliable.items(), key=lambda kv: kv[1]["median"])
        lo = min(reliable.items(), key=lambda kv: abs(kv[1]["median"] - 1))
        out.append(f"- **{hi[0]}** is the least reliable to estimate: typically {hi[1]['median']:.2f} times the estimate.")
        if lo[0] != hi[0]:
            out.append(f"- **{lo[0]}** is estimated best: typically {lo[1]['median']:.2f} times the estimate.")
    out.append(f"- Across all work, {o['est']:g} days were estimated and {o['act']:g} were spent "
               f"({(o['act'] / o['est'] - 1) * 100:+.0f}%).")
    out += ["", "## Largest overruns", ""]
    out += [f"- {r['item']} ({r['type']}): estimated {r['est']:g} days, took {r['act']:g} "
            f"({r['act'] / r['est']:.1f} times)" for r in a["worst"]]
    if cal:
        out += ["", "## Calibrated estimate", "",
                f"A new **{cal['type']}** item estimated at **{cal['estimate']:g} days** "
                f"(factors based on {cal['based_on']} history):", "",
                f"- Realistic: {cal['likely']:.1f} days", f"- Commit to: {cal['cautious']:.1f} days"]
    return "\n".join(out) + "\n"


def ai_prompt(report):
    return ("From this estimate calibration report, suggest three questions the project manager should ask "
            "the team in the next retrospective to find out why the worst type overruns. Base them only on "
            "the report.\n\n" + report)


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Calibrate estimates against actuals.")
    ap.add_argument("history_path")
    ap.add_argument("--estimate", type=float, help="a new estimate in days to calibrate")
    ap.add_argument("--type", dest="work_type", help="work type of the new estimate")
    ap.add_argument("--factors", help="write the correction factors to this JSON file")
    ap.add_argument("--title", default="Estimate calibration")
    ap.add_argument("-o", "--output")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    if (args.estimate is None) != (args.work_type is None):
        raise SystemExit("Use --estimate and --type together.")
    a = analyse(load(args.history_path))
    f = factors(a)
    cal = calibrate(f, args.estimate, args.work_type) if args.estimate is not None else None
    report = render(a, args.title, cal)
    report += ai_assist.section(args.ai, "Questions for the next retrospective", ai_prompt(report), source=report)
    if args.factors:
        with open(args.factors, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(f, fh, indent=2)
            fh.write("\n")
        print(f"Wrote {args.factors}")
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(report)
        print(f"Wrote {args.output}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
