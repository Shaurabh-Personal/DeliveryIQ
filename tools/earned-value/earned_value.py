#!/usr/bin/env python3
"""Earned value tracker.

From a task plan with budgets, progress and actual cost, works out whether
the project is ahead or behind on schedule and budget, and forecasts the
final cost and finish date. Uses the standard earned value formulas:

    PV  planned value   budget for the work scheduled to be done by now
    EV  earned value    budget for the work actually done
    AC  actual cost     what has been spent
    SPI = EV / PV       below 1.0 means behind schedule
    CPI = EV / AC       below 1.0 means over budget
    EAC = BAC / CPI     forecast cost at completion
    TCPI = (BAC - EV) / (BAC - AC)   efficiency needed to finish on budget

Usage:
    python earned_value.py sample-data/plan.csv --as-of 2027-01-15
    python earned_value.py plan.csv -o evm.md
    python earned_value.py plan.csv --ai openai        (optional commentary)

Columns: Task, Workstream, Planned start, Planned finish, Budget,
         Percent complete, Actual cost
"""
import argparse
import csv
import datetime as dt
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ai_assist  # noqa: E402

GREEN, AMBER = 0.95, 0.85     # index at or above GREEN is on track; below AMBER is red


def workdays_between(start, end):
    """Working days from start to end, both included (Mon-Fri)."""
    if end < start:
        return 0
    n, d = 0, start
    while d <= end:
        n += d.weekday() < 5
        d += dt.timedelta(days=1)
    return n


def add_workdays(start, n):
    """The date of the n-th working day counting from start (start is day 1)."""
    d = start
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    while n > 1:
        d += dt.timedelta(days=1)
        n -= d.weekday() < 5
    return d


def load(path):
    tasks = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            try:
                tasks.append({
                    "task": r["Task"].strip(), "stream": r["Workstream"].strip() or "No workstream",
                    "start": dt.date.fromisoformat(r["Planned start"].strip()),
                    "finish": dt.date.fromisoformat(r["Planned finish"].strip()),
                    "budget": float(r["Budget"]), "pct": float(r["Percent complete"]),
                    "ac": float(r["Actual cost"] or 0),
                })
            except (KeyError, ValueError) as e:
                raise SystemExit(f"Bad row in {path}: {dict(r)} ({e})")
    for t in tasks:
        if not 0 <= t["pct"] <= 100:
            raise SystemExit(f"{t['task']}: Percent complete must be 0 to 100")
        if t["finish"] < t["start"]:
            raise SystemExit(f"{t['task']}: Planned finish is before Planned start")
    return tasks


def planned_fraction(t, as_of):
    total = workdays_between(t["start"], t["finish"])
    if total == 0 or as_of >= t["finish"]:
        return 1.0 if as_of >= t["start"] else 0.0
    return min(1.0, workdays_between(t["start"], as_of) / total)


def totals(tasks, as_of):
    bac = sum(t["budget"] for t in tasks)
    pv = sum(t["budget"] * planned_fraction(t, as_of) for t in tasks)
    ev = sum(t["budget"] * t["pct"] / 100 for t in tasks)
    ac = sum(t["ac"] for t in tasks)
    spi = ev / pv if pv else None
    cpi = ev / ac if ac else None
    eac = bac / cpi if cpi else None
    left = bac - ac
    return {"bac": bac, "pv": pv, "ev": ev, "ac": ac, "sv": ev - pv, "cv": ev - ac,
            "spi": spi, "cpi": cpi, "eac": eac, "vac": bac - eac if eac else None,
            "tcpi": (bac - ev) / left if left > 0 else None}


def rag(index):
    if index is None:
        return "n/a"
    index = round(index, 2)     # judge the figure the reader sees
    return "GREEN" if index >= GREEN else "AMBER" if index >= AMBER else "RED"


def analyse(tasks, as_of):
    overall = totals(tasks, as_of)
    streams = defaultdict(list)
    for t in tasks:
        streams[t["stream"]].append(t)
    start = min(t["start"] for t in tasks)
    finish = max(t["finish"] for t in tasks)
    duration = workdays_between(start, finish)
    forecast_finish, slip = None, None
    if overall["spi"]:
        forecast_days = round(duration / overall["spi"])
        forecast_finish = add_workdays(start, forecast_days)
        slip = forecast_days - duration
    late = [t for t in tasks if t["pct"] < 100 and t["finish"] < as_of]
    overspent = [t for t in tasks if t["ac"] > t["budget"]]
    return {"as_of": as_of, "overall": overall, "start": start, "finish": finish,
            "streams": {k: totals(v, as_of) for k, v in sorted(streams.items())},
            "forecast_finish": forecast_finish, "slip": slip, "late": late, "overspent": overspent}


def fmt(x, money=False):
    if x is None:
        return "n/a"
    return f"{x:,.0f}" if money else f"{x:.2f}"


def reading(a):
    o, out = a["overall"], []
    if o["spi"] is not None:
        gap = abs(1 - o["spi"]) * 100
        out.append(f"Schedule: the project has earned {o['spi'] * 100:.0f}% of the work planned to date, "
                   + ("so it is on plan." if gap < 0.5 else
                      f"so it is {gap:.0f}% {'behind' if o['spi'] < 1 else 'ahead of'} plan."))
    if o["cpi"] is not None:
        out.append(f"Cost: every 1.00 spent has produced {o['cpi']:.2f} of planned value.")
    if o["vac"] is not None:
        word = "over" if o["vac"] < 0 else "under"
        out.append(f"Forecast: at this cost efficiency the project finishes {abs(o['vac']):,.0f} {word} budget.")
    if o["tcpi"] is not None and o["cpi"] is not None and o["tcpi"] > o["cpi"] + 0.1:
        out.append(f"To finish on budget the team must work at {o['tcpi']:.2f} from now on, against "
                   f"{o['cpi']:.2f} so far. Plan for a budget or scope decision.")
    if a["slip"]:
        out.append(f"At the current pace the finish moves from {a['finish'].isoformat()} to about "
                   f"{a['forecast_finish'].isoformat()} ({abs(a['slip'])} working days "
                   f"{'later' if a['slip'] > 0 else 'earlier'}). This assumes the pace does not change.")
    return out


def render(a, title, currency):
    o = a["overall"]
    out = [f"# {title}", "", f"**As of:** {a['as_of'].isoformat()}  ",
           f"**Schedule:** {rag(o['spi'])} (SPI {fmt(o['spi'])})  ",
           f"**Cost:** {rag(o['cpi'])} (CPI {fmt(o['cpi'])})", "", "## What the numbers say", ""]
    out += [f"- {line}" for line in reading(a)]
    out += ["", f"## Project totals ({currency})", "", "| Measure | Value |", "|---|---:|",
            f"| Budget at completion (BAC) | {fmt(o['bac'], True)} |",
            f"| Planned value (PV) | {fmt(o['pv'], True)} |",
            f"| Earned value (EV) | {fmt(o['ev'], True)} |",
            f"| Actual cost (AC) | {fmt(o['ac'], True)} |",
            f"| Schedule variance (EV - PV) | {fmt(o['sv'], True)} |",
            f"| Cost variance (EV - AC) | {fmt(o['cv'], True)} |",
            f"| Estimate at completion (EAC) | {fmt(o['eac'], True)} |",
            f"| Variance at completion (BAC - EAC) | {fmt(o['vac'], True)} |",
            f"| To-complete performance index (TCPI) | {fmt(o['tcpi'])} |",
            "", "## By workstream", "",
            "| Workstream | Budget | PV | EV | AC | SPI | CPI | Schedule | Cost |",
            "|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for name, s in a["streams"].items():
        out.append(f"| {name} | {fmt(s['bac'], True)} | {fmt(s['pv'], True)} | {fmt(s['ev'], True)} | "
                   f"{fmt(s['ac'], True)} | {fmt(s['spi'])} | {fmt(s['cpi'])} | {rag(s['spi'])} | {rag(s['cpi'])} |")
    out += ["", "## Tasks to look at", ""]
    rows = [f"- {t['task']}: planned finish {t['finish'].isoformat()}, {t['pct']:.0f}% complete" for t in a["late"]]
    rows += [f"- {t['task']}: spent {t['ac']:,.0f} against a budget of {t['budget']:,.0f}" for t in a["overspent"]]
    out += rows or ["- None past their planned finish or over budget."]
    return "\n".join(out) + "\n"


def ai_prompt(report):
    return ("Explain this earned value report to a sponsor who does not know the terms, in at most "
            "five sentences: where the project stands on schedule and cost, what the forecast is, "
            "and the one decision to prepare for. Keep every figure exactly as given.\n\n" + report)


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Earned value report from a task plan.")
    ap.add_argument("plan_path")
    ap.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today())
    ap.add_argument("--title", default="Earned value report")
    ap.add_argument("--currency", default="USD")
    ap.add_argument("-o", "--output")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    tasks = load(args.plan_path)
    if not tasks:
        raise SystemExit("The plan has no tasks.")
    report = render(analyse(tasks, args.as_of), args.title, args.currency)
    report += ai_assist.section(args.ai, "Plain-language summary", ai_prompt(report), source=report)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
        print(f"Wrote {args.output}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
