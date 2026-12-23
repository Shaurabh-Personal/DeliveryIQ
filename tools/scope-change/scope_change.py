#!/usr/bin/env python3
"""Scope change analyzer.

Assesses a change request against the project baseline and tells the
project manager what it does to scope, schedule and budget. It works out
the effort (three-point estimate), compares it with the capacity left
before the deadline, lays out the options (absorb, swap scope, move the
date, defer) and recommends one by rule. It also drafts the reply to the
requester and a line for the change log.

Usage:
    python scope_change.py sample-data/baseline.json sample-data/change-request.json
    python scope_change.py baseline.json cr.json -o impact.md --log change-log.csv
    python scope_change.py baseline.json cr.json --calibration factors.json
    python scope_change.py baseline.json cr.json --ai openai   (optional reworded reply)
"""
import argparse
import csv
import datetime as dt
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ai_assist  # noqa: E402

RANK = {"could": 0, "should": 1, "must": 2}


def working_days(start, end):
    """Working days after `start`, up to and including `end` (Mon-Fri)."""
    n, d = 0, start
    while d < end:
        d += dt.timedelta(days=1)
        n += d.weekday() < 5
    return n


def add_working_days(start, n):
    d = start
    while n > 0:
        d += dt.timedelta(days=1)
        n -= d.weekday() < 5
    return d


def pert(est):
    """Three-point (PERT) estimate: (optimistic + 4 x likely + pessimistic) / 6."""
    return (est["optimistic"] + 4 * est["likely"] + est["pessimistic"]) / 6


def analyse(base, cr, calibration=None):
    as_of = dt.date.fromisoformat(base["as_of"])
    deadline = dt.date.fromisoformat(base["deadline"])
    people = base["team"]["people"]
    focus = base["team"]["focus_factor"]            # share of each day spent on project work
    daily = people * focus                            # person-days of project work per working day
    days_left = working_days(as_of, deadline)
    capacity = days_left * daily
    open_items = [i for i in base["backlog"] if i["status"] != "done"]
    remaining = sum(i["estimate_days"] for i in open_items)
    slack = capacity - remaining
    raw_effort = pert(cr["estimate_days"])
    factor, factor_from = 1.0, None
    if calibration and cr.get("work_type"):
        entry = calibration.get("types", {}).get(cr["work_type"])
        factor_from = entry["based_on"] if entry else "overall"
        factor = (entry or calibration["overall"])["likely"]
    effort = raw_effort * factor
    cost = effort * base["budget"]["day_rate"]
    budget_left = base["budget"]["approved"] - base["budget"]["spent"] - remaining * base["budget"]["day_rate"]
    shortfall = max(0.0, effort + base["contingency_days"] - slack)
    over_before = max(0.0, -slack)

    # Swap: drop the lowest-priority work that has not started until the shortfall is covered.
    swap, freed = [], 0.0
    candidates = sorted((i for i in open_items if i["status"] == "not started"
                         and RANK[i["priority"]] < RANK[cr["priority"]]),
                        key=lambda i: (RANK[i["priority"]], -i["estimate_days"]))
    for i in candidates:
        if freed >= shortfall:
            break
        swap.append(i)
        freed += i["estimate_days"]
    swap_ok = shortfall > 0 and freed >= shortfall

    extra_days = math.ceil(shortfall / daily) if shortfall > 0 else 0
    new_date = add_working_days(deadline, extra_days)
    fits = shortfall == 0

    if fits:
        rec, why = "Absorb", "the remaining capacity covers the change and keeps the contingency intact"
    elif cr["priority"] == "must" and swap_ok:
        rec, why = "Swap scope", "the change is a must-have and enough lower-priority work can be deferred, so the date holds"
    elif cr["priority"] == "must":
        rec, why = "Move the date", "the change is a must-have and there is no lower-priority work left to swap out"
    elif swap_ok and cr["priority"] == "should":
        rec, why = "Swap scope", "enough lower-priority work can be deferred, so the date holds"
    else:
        rec, why = "Defer", "the change does not fit before the deadline and is not a must-have"
    return {"as_of": as_of, "deadline": deadline, "days_left": days_left, "daily": daily,
            "capacity": capacity, "remaining": remaining, "slack": slack, "effort": effort,
            "cost": cost, "budget_left": budget_left, "shortfall": shortfall, "fits": fits,
            "swap": swap, "freed": freed, "swap_ok": swap_ok, "extra_days": extra_days,
            "new_date": new_date, "recommendation": rec, "why": why, "over_before": over_before,
            "raw_effort": raw_effort, "factor": factor, "factor_from": factor_from}


def reply(base, cr, a):
    lines = [f"Subject: {cr['id']} {cr['title']}: impact and recommendation", "",
             f"Hi {cr['requested_by']},", "",
             f"I have assessed {cr['id']} against the current plan for {base['project']}.", "",
             f"- Effort: about {a['effort']:.0f} person-days ({base['budget']['currency']} {a['cost']:,.0f}).",
             f"- Unplanned capacity before {a['deadline'].isoformat()}: {max(a['slack'], 0):.0f} person-days. "
             f"The plan holds {base['contingency_days']} person-days as contingency."]
    if a["recommendation"] == "Absorb":
        lines.append("- Recommendation: accept the change. The date and the rest of the scope are unaffected.")
    elif a["recommendation"] == "Swap scope":
        names = "; ".join(f"{i['id']} {i['title']}" for i in a["swap"])
        lines.append(f"- Recommendation: accept the change and move this work to the next release: {names}. The date holds.")
    elif a["recommendation"] == "Move the date":
        lines.append(f"- Recommendation: accept the change and move the date to {a['new_date'].isoformat()} "
                     f"({a['extra_days']} working days later).")
    else:
        lines.append("- Recommendation: plan the change for the next release. The current date and scope hold.")
    lines += ["", "Please confirm which option you want by replying to this message. "
              "Nothing changes in the plan until the change is approved.", "", "Regards"]
    return "\n".join(lines)


def render(base, cr, a):
    cur = base["budget"]["currency"]
    e = cr["estimate_days"]
    if a["fits"]:
        fit, absorb, move = "Fits with the contingency intact", "Workable", "| Move the date | None | None | Not needed |"
    else:
        fit = (f"Short by {a['shortfall']:.0f} person-days once the "
               f"{base['contingency_days']}-day contingency is protected")
        absorb = "Not workable: it would use the contingency or overrun"
        move = (f"| Move the date | {a['new_date'].isoformat()} (+{a['extra_days']} working days) | None | "
                "Workable if the date can move |")
    calibrated = ""
    if a["factor_from"]:
        calibrated = (f" = {a['raw_effort']:.1f}, times {a['factor']:.2f} from the team's "
                      f"{a['factor_from']} estimate history")
    out = [f"# Change impact assessment: {cr['id']} {cr['title']}", "",
           f"**Project:** {base['project']}  ", f"**Requested by:** {cr['requested_by']}  ",
           f"**Priority claimed:** {cr['priority']}  ", f"**Assessed on:** {a['as_of'].isoformat()}", "",
           f"> {cr['description']}", "",
           f"**Recommendation: {a['recommendation']}**, because {a['why']}.", "",
           "## Impact", "", "| Area | Finding |", "|---|---|",
           f"| Effort | {a['effort']:.1f} person-days (three-point estimate from {e['optimistic']} / {e['likely']} / {e['pessimistic']}{calibrated}) |",
           f"| Cost | {cur} {a['cost']:,.0f} at {cur} {base['budget']['day_rate']:,} a person-day |",
           f"| Budget | {cur} {a['budget_left']:,.0f} unallocated before the change; {cur} {a['budget_left'] - a['cost']:,.0f} after |",
           f"| Schedule | {a['days_left']} working days to {a['deadline'].isoformat()}; capacity {a['capacity']:.0f} person-days, "
           f"remaining work {a['remaining']:.0f}, slack {a['slack']:.0f} |",
           f"| Fit | {fit} |",
           "", "## Options", "", "| Option | Effect on date | Effect on scope | Verdict |", "|---|---|---|---|"]
    out.append(f"| Absorb | None | None | {absorb} |")
    if a["swap_ok"]:
        names = ", ".join(i["id"] for i in a["swap"])
        out.append(f"| Swap scope | None | {names} move to the next release ({a['freed']:.0f} person-days) | Workable |")
    else:
        out.append(f"| Swap scope | None | Not enough lower-priority work that has not started | {'Not needed' if a['fits'] else 'Not workable'} |")
    out.append(move)
    out.append("| Defer | None | Change goes to the next release | Always workable |")
    if a["over_before"]:
        out += ["", f"**Warning:** the plan was already over capacity by {a['over_before']:.0f} person-days before this change."]
    if a["budget_left"] - a["cost"] < 0:
        out += ["", f"**Warning:** accepting the change exceeds the approved budget by {cur} {a['cost'] - a['budget_left']:,.0f}."]
    out += ["", "## Draft reply to the requester", "", "```text", reply(base, cr, a), "```"]
    return "\n".join(out) + "\n"


def append_log(base, cr, a, path):
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["Change", "Title", "Requested by", "Assessed on", "Effort (person-days)",
                        "Cost", "Recommendation", "Decision", "Decided by", "Decided on"])
        w.writerow([cr["id"], cr["title"], cr["requested_by"], a["as_of"].isoformat(),
                    f"{a['effort']:.1f}", f"{a['cost']:.0f}", a["recommendation"], "Pending", "", ""])


def ai_prompt(assessment):
    return ("Rewrite the draft reply at the end of this change impact assessment for a non-technical "
            "business stakeholder. Keep every number, date and item reference exactly as given, keep "
            "the recommendation, and stay under 150 words.\n\n" + assessment)


def ai_work_type(providers, cr, calibration):
    """Ask which of the team's work types the change is. Accepted only if every provider agrees."""
    types = sorted(calibration.get("types", {}))
    if not types:
        return None
    prompt = ("Classify this change request as exactly one of these work types: " + ", ".join(types) + ".\n"
              'Return JSON: {"work_type": "...", "quote": "..."} where "quote" is the phrase of the '
              "description that decided it.\n\nDESCRIPTION:\n" + f"{cr['title']}. {cr['description']}")
    replies = ai_assist.collect(providers, prompt)
    source = f"{cr['title']}. {cr['description']}"
    valid = [d["work_type"] for d in replies.values()
             if d.get("work_type") in types and ai_assist.grounded(d.get("quote"), source, min_chars=3)]
    return valid[0] if replies and len(valid) == len(replies) and len(set(valid)) == 1 else None


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Assess a change request against the project baseline.")
    ap.add_argument("baseline_path")
    ap.add_argument("change_path")
    ap.add_argument("-o", "--output", help="write the assessment to this file")
    ap.add_argument("--log", help="append a line to this change log CSV")
    ap.add_argument("--calibration", help="factors JSON from the estimate calibration tool; "
                    "applied when the change request has a work_type")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    with open(args.baseline_path, encoding="utf-8-sig") as f:
        base = json.load(f)
    with open(args.change_path, encoding="utf-8-sig") as f:
        cr = json.load(f)
    if cr["priority"] not in RANK:
        raise SystemExit("change request priority must be must, should or could")
    calibration = None
    if args.calibration:
        with open(args.calibration, encoding="utf-8-sig") as f:
            calibration = json.load(f)
    typed_by_ai = False
    if args.ai and calibration and not cr.get("work_type"):
        guess = ai_work_type(args.ai, cr, calibration)
        if guess:
            cr["work_type"], typed_by_ai = guess, True
    a = analyse(base, cr, calibration)
    text = render(base, cr, a)
    if typed_by_ai:
        text += (f"\nWork type **{cr['work_type']}** was assigned by AI from the description. "
                 "Confirm it, because it sets the calibration factor.\n")
    text += ai_assist.section(args.ai, "Reply reworded for a business stakeholder", ai_prompt(text), source=text)
    if args.log:
        append_log(base, cr, a, args.log)
        print(f"Updated {args.log}")
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"Wrote {args.output}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
