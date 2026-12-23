#!/usr/bin/env python3
"""Capacity and allocation planner.

Shows, week by week, how much of each person's available time is already
committed across projects. Flags people who are over-allocated or mostly
free, summarises each team, and answers the question every project manager
gets asked: "can we take on this new project, and if not, when?"

Usage:
    python capacity_planner.py sample-data --from 2027-01-18 --weeks 6
    python capacity_planner.py sample-data --from 2027-01-18 --what-if sample-data/new-project.json
    python capacity_planner.py my-data -o capacity.md --ai openai,gemini

With --ai, a model proposes moves of work between people. This tool then
simulates every move against the data and marks it Verified or Rejected,
so a suggestion that does not add up never reaches the report as advice.

The data folder holds:
    people.csv        Person, Team, Days per week
    allocations.csv   Person, Project, Start, End, Days per week
    time-off.csv      Person, Week starting, Days off        (optional)
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ai_assist  # noqa: E402

OVER = 1.0      # load above 100% of capacity is over-allocated
UNDER = 0.5     # load below 50% is flagged as available
SEARCH_WEEKS = 12


def monday(d):
    return d - dt.timedelta(days=d.weekday())


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{k.strip(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def load(folder):
    people = {r["Person"]: {"team": r["Team"], "days": float(r["Days per week"])}
              for r in read(os.path.join(folder, "people.csv"))}
    allocs = []
    for r in read(os.path.join(folder, "allocations.csv")):
        if r["Person"] not in people:
            raise SystemExit(f"allocations.csv: {r['Person']} is not in people.csv")
        allocs.append({"person": r["Person"], "project": r["Project"],
                       "start": dt.date.fromisoformat(r["Start"]), "end": dt.date.fromisoformat(r["End"]),
                       "days": float(r["Days per week"])})
    off = defaultdict(float)
    path = os.path.join(folder, "time-off.csv")
    if os.path.exists(path):
        for r in read(path):
            off[(r["Person"], monday(dt.date.fromisoformat(r["Week starting"])))] += float(r["Days off"])
    return people, allocs, off


def week_load(person, week, allocs):
    """Committed days for one person in the week starting on `week` (a Monday)."""
    friday = week + dt.timedelta(days=4)
    return sum(a["days"] for a in allocs
               if a["person"] == person and a["start"] <= friday and a["end"] >= week)


def grid(people, allocs, off, start, weeks):
    weeks_list = [monday(start) + dt.timedelta(weeks=i) for i in range(weeks)]
    table = {}
    for name, p in people.items():
        row = []
        for w in weeks_list:
            cap = max(0.0, p["days"] - off.get((name, w), 0.0))
            row.append({"week": w, "cap": cap, "load": week_load(name, w, allocs)})
        table[name] = row
    return weeks_list, table


def ratio(cell):
    if cell["cap"] == 0:
        return None if cell["load"] == 0 else float("inf")
    return cell["load"] / cell["cap"]


def analyse(people, allocs, off, start, weeks):
    weeks_list, table = grid(people, allocs, off, start, weeks)
    over, free = [], []
    for name, row in table.items():
        hot = [c for c in row if (ratio(c) or 0) > OVER]
        if hot:
            projects = sorted({a["project"] for a in allocs if a["person"] == name
                               and a["end"] >= weeks_list[0] and a["start"] <= weeks_list[-1] + dt.timedelta(days=4)})
            over.append({"person": name, "weeks": [c["week"] for c in hot],
                         "excess": sum(c["load"] - c["cap"] for c in hot), "projects": projects})
        spare = sum(max(0.0, c["cap"] - c["load"]) for c in row)
        total_cap = sum(c["cap"] for c in row)
        if total_cap and (total_cap - spare) / total_cap < UNDER:
            free.append({"person": name, "spare": spare})
    teams = defaultdict(lambda: [{"cap": 0.0, "load": 0.0, "free": 0.0} for _ in weeks_list])
    for name, row in table.items():
        for i, c in enumerate(row):
            t = teams[people[name]["team"]][i]
            t["cap"] += c["cap"]
            t["load"] += c["load"]
            t["free"] += max(0.0, c["cap"] - c["load"])
    return {"weeks": weeks_list, "table": table, "over": over, "free": free, "teams": dict(teams)}


def team_free(people, allocs, off, team, week):
    total = 0.0
    for name, p in people.items():
        if p["team"] == team:
            cap = max(0.0, p["days"] - off.get((name, week), 0.0))
            total += max(0.0, cap - week_load(name, week, allocs))
    return total


def what_if(people, allocs, off, request):
    """Can the request start as asked? If not, how short, and when is the first start that fits?"""
    start = monday(dt.date.fromisoformat(request["start"]))
    n_weeks = int(request["weeks"])
    known = {p["team"] for p in people.values()}
    for need in request["needs"]:
        if need["team"] not in known:
            raise SystemExit(f"what-if: no team called {need['team']} in people.csv")

    def shortfalls(first):
        rows = []
        for i in range(n_weeks):
            w = first + dt.timedelta(weeks=i)
            for need in request["needs"]:
                gap = need["days_per_week"] - team_free(people, allocs, off, need["team"], w)
                if gap > 1e-9:
                    rows.append({"week": w, "team": need["team"], "short": gap})
        return rows

    asked = shortfalls(start)
    earliest = None
    for shift in range(SEARCH_WEEKS + 1):
        if not shortfalls(start + dt.timedelta(weeks=shift)):
            earliest = start + dt.timedelta(weeks=shift)
            break
    by_team = defaultdict(float)
    for r in asked:
        by_team[r["team"]] += r["short"]
    return {"project": request["project"], "start": start, "weeks": n_weeks, "fits": not asked,
            "shortfalls": asked, "by_team": dict(by_team), "earliest": earliest}


def cell_text(c):
    r = ratio(c)
    if r is None:
        return "off"
    mark = " **OVER**" if r > OVER else ""
    return f"{c['load']:g}/{c['cap']:g}{mark}"


def render(a, people, title, wi=None):
    head = " | ".join(w.strftime("%d %b") for w in a["weeks"])
    out = [f"# {title}", "", f"**Weeks:** {a['weeks'][0].isoformat()} to "
           f"{(a['weeks'][-1] + dt.timedelta(days=4)).isoformat()}  ",
           f"**Over-allocated:** {len(a['over'])} of {len(people)} people", "",
           "## Over-allocated", ""]
    for o in a["over"]:
        out.append(f"- **{o['person']}** ({people[o['person']]['team']}): {o['excess']:g} person-days more than "
                   f"available across {len(o['weeks'])} week(s), starting {o['weeks'][0].strftime('%d %b')}. "
                   f"Projects: {', '.join(o['projects'])}.")
    if not a["over"]:
        out.append("- Nobody is over-allocated in this period.")
    out += ["", "## Available capacity", ""]
    out += [f"- {f['person']} ({people[f['person']]['team']}): {f['spare']:g} person-days free in this period"
            for f in a["free"]] or ["- Nobody is under half-allocated."]
    out += ["", "## Team summary (committed / available person-days)", "",
            f"| Team | {head} | Free in period |", "|---|" + "---|" * (len(a["weeks"]) + 1)]
    for team, cells in sorted(a["teams"].items()):
        row = " | ".join(f"{c['load']:g}/{c['cap']:g}" for c in cells)
        out.append(f"| {team} | {row} | {sum(c['free'] for c in cells):g} |")
    out += ["", "## By person (committed / available days per week)", "",
            f"| Person | Team | {head} |", "|---|---|" + "---|" * len(a["weeks"])]
    for name, row in sorted(a["table"].items(), key=lambda kv: (people[kv[0]]["team"], kv[0])):
        out.append(f"| {name} | {people[name]['team']} | " + " | ".join(cell_text(c) for c in row) + " |")
    if wi:
        out += ["", f"## What if we add: {wi['project']}", "",
                f"Requested start {wi['start'].isoformat()} for {wi['weeks']} weeks.", ""]
        if wi["fits"]:
            out.append("**It fits.** Every team has the free capacity in every week requested.")
        else:
            short = "; ".join(f"{t} short by {d:g} person-days" for t, d in sorted(wi["by_team"].items()))
            out.append(f"**It does not fit as requested:** {short}.")
            out += ["", "| Week | Team | Short by (person-days) |", "|---|---|---:|"]
            out += [f"| {r['week'].isoformat()} | {r['team']} | {r['short']:g} |" for r in wi["shortfalls"]]
            out += [""]
            if wi["earliest"]:
                out.append(f"**Earliest start that fits without moving anyone:** {wi['earliest'].isoformat()}.")
            else:
                out.append(f"**No start in the next {SEARCH_WEEKS} weeks fits** without adding people or "
                           "moving existing work.")
            out += ["", "Other options: reduce the weekly need, move a named person off lower-priority work, or add capacity."]
    return "\n".join(out) + "\n"


PROMPT = """Below is a team capacity report. Propose up to four moves that reduce over-allocation by
handing work from an over-allocated person to someone in the same team who has free time.

Return JSON in exactly this shape:
{"moves": [{"from_person": "...", "to_person": "...", "project": "...",
            "days_per_week": 1, "start_week": "YYYY-MM-DD", "weeks": 2, "reason": "..."}]}

Rules:
- Use only people, teams and projects named in the report, spelled exactly as shown.
- "start_week" is the Monday of the first week of the move. "weeks" is how many weeks it lasts.
- Both people must be in the same team. Do not move more days than the person has on that project.
- If no useful move exists, return {"moves": []}.

REPORT:
"""


def total_excess(people, allocs, off, weeks_list):
    total = 0.0
    for name, p in people.items():
        for w in weeks_list:
            cap = max(0.0, p["days"] - off.get((name, w), 0.0))
            total += max(0.0, week_load(name, w, allocs) - cap)
    return total


def check_move(move, people, allocs, off, weeks_list):
    """Simulate one proposed move. Returns (verdict, detail). The model's word is not taken for it."""
    try:
        src, dst, project = move["from_person"], move["to_person"], move["project"]
        days, n = float(move["days_per_week"]), int(move["weeks"])
        start = monday(dt.date.fromisoformat(move["start_week"]))
    except (KeyError, TypeError, ValueError):
        return "Rejected", "the move is missing a field or has a bad date or number"
    if src not in people or dst not in people:
        return "Rejected", "names a person who is not in people.csv"
    if src == dst or people[src]["team"] != people[dst]["team"]:
        return "Rejected", "the two people are not different members of the same team"
    if days <= 0 or n < 1:
        return "Rejected", "days per week and weeks must be above zero"
    move_weeks = [start + dt.timedelta(weeks=i) for i in range(n)]
    for w in move_weeks:
        on_project = sum(a["days"] for a in allocs if a["person"] == src and a["project"] == project
                         and a["start"] <= w + dt.timedelta(days=4) and a["end"] >= w)
        if on_project + 1e-9 < days:
            return "Rejected", (f"{src} has {on_project:g} days a week on {project} in the week of "
                                f"{w.isoformat()}, fewer than the {days:g} to move")
    end = move_weeks[-1] + dt.timedelta(days=4)
    trial = allocs + [{"person": src, "project": project, "start": start, "end": end, "days": -days},
                      {"person": dst, "project": project, "start": start, "end": end, "days": days}]
    for w in move_weeks:
        cap = max(0.0, people[dst]["days"] - off.get((dst, w), 0.0))
        if week_load(dst, w, trial) > cap + 1e-9:
            return "Rejected", f"it would over-allocate {dst} in the week of {w.isoformat()}"
    span = sorted(set(weeks_list) | set(move_weeks))
    before, after = total_excess(people, allocs, off, span), total_excess(people, trial, off, span)
    if after >= before - 1e-9:
        return "Rejected", "it does not reduce over-allocation"
    return "Verified", f"removes {before - after:g} of {before:g} over-allocated person-days"


def ai_moves(providers, report, people, allocs, off, weeks_list):
    replies = ai_assist.collect(providers, PROMPT + report)
    if not replies:
        return ""
    fields = ("from_person", "to_person", "project", "days_per_week", "start_week", "weeks")
    moves = {}                                   # identical proposals from two providers are merged
    for provider, data in replies.items():
        for m in data.get("moves") if isinstance(data.get("moves"), list) else []:
            if isinstance(m, dict):
                key = json.dumps([m.get(k) for k in fields], default=str)
                moves.setdefault(key, {"move": m, "by": []})["by"].append(provider)
    out = ["", "## Rebalancing moves (proposed by AI, checked by this tool)", "",
           "Each move was simulated against the allocation data. Only verified moves are worth discussing; "
           "a verified move still costs the receiving person's other work, so agree it with them.", "",
           "| Move | Proposed by | Check | Result |", "|---|---|---|---|"]
    for entry in moves.values():
        m = entry["move"]
        verdict, detail = check_move(m, people, allocs, off, weeks_list)
        text = (f"{m.get('days_per_week')} day(s) a week of {m.get('project')} from {m.get('from_person')} "
                f"to {m.get('to_person')}, {m.get('weeks')} week(s) from {m.get('start_week')}")
        out.append(f"| {text} | {ai_assist.names(entry['by'])} | **{verdict}** | {detail} |")
    if not moves:
        out.append("| No moves proposed | | | |")
    return "\n".join(out) + "\n"


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Team capacity and allocation by week.")
    ap.add_argument("data_folder")
    ap.add_argument("--from", dest="start", type=dt.date.fromisoformat, default=dt.date.today(),
                    help="first week to show, any date in that week (default: this week)")
    ap.add_argument("--weeks", type=int, default=6)
    ap.add_argument("--what-if", help="JSON file describing a new project to test")
    ap.add_argument("--title", default="Team capacity plan")
    ap.add_argument("-o", "--output")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    if args.weeks < 1:
        raise SystemExit("--weeks must be 1 or more")
    people, allocs, off = load(args.data_folder)
    wi = None
    if args.what_if:
        with open(args.what_if, encoding="utf-8-sig") as f:
            wi = what_if(people, allocs, off, json.load(f))
    a = analyse(people, allocs, off, args.start, args.weeks)
    report = render(a, people, args.title, wi)
    if args.ai:
        report += ai_moves(args.ai, report, people, allocs, off, a["weeks"])
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
        print(f"Wrote {args.output}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
