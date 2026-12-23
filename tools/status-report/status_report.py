#!/usr/bin/env python3
"""Weekly status report writer.

Turns an issue export (Jira, Linear or any CSV with the same columns) into a
stakeholder-ready Markdown report: overall RAG status, progress by
workstream, blocked and overdue work, what is due next, and team workload.

Usage:
    python status_report.py sample-data/issues.csv --as-of 2027-01-15
    python status_report.py export.csv -o report.md
    python status_report.py export.csv --ai openai      (optional AI summary)

Columns expected (edit COLUMNS to match your export):
    Issue key, Summary, Status, Priority, Assignee, Due Date, Workstream, Flagged
"""
import argparse
import csv
import datetime as dt
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ai_assist  # noqa: E402

COLUMNS = {
    "key": "Issue key", "summary": "Summary", "status": "Status", "priority": "Priority",
    "assignee": "Assignee", "due": "Due Date", "stream": "Workstream", "flagged": "Flagged",
}
DONE = {"done", "closed", "resolved"}
BLOCKED = {"blocked", "on hold"}
HIGH = {"highest", "high", "critical"}
MAX_OPEN_PER_PERSON = 3   # above this, the report flags the person as overloaded
LOOKAHEAD_DAYS = 7


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    missing = [c for c in COLUMNS.values() if rows and c not in rows[0]]
    if missing:
        raise SystemExit(f"Missing column(s) in {path}: {', '.join(missing)}")
    items = []
    for r in rows:
        def g(k):
            return (r.get(COLUMNS[k]) or "").strip()
        due = g("due")
        try:
            due_date = dt.date.fromisoformat(due[:10]) if due else None
        except ValueError:
            raise SystemExit(f"{g('key')}: due date '{due}' is not YYYY-MM-DD")
        status = g("status")
        items.append({
            "key": g("key"), "summary": g("summary"), "status": status,
            "priority": g("priority"), "assignee": g("assignee") or "Unassigned",
            "due": due_date, "stream": g("stream") or "No workstream",
            "done": status.lower() in DONE,
            "blocked": status.lower() in BLOCKED or g("flagged").lower() in {"yes", "true", "impediment"},
        })
    return items


def rag(n_blocked, n_overdue, total_open):
    """Simple, explainable rules. Agree the thresholds with your stakeholders."""
    if total_open == 0:
        return "GREEN", "all work complete"
    if n_blocked >= 3 or (n_overdue >= 2 and n_overdue / total_open > 0.25):
        return "RED", f"{n_overdue} overdue, {n_blocked} blocked"
    if n_blocked or n_overdue:
        return "AMBER", f"{n_overdue} overdue, {n_blocked} blocked"
    return "GREEN", "on track"


def analyse(items, as_of):
    open_items = [i for i in items if not i["done"]]
    overdue = sorted((i for i in open_items if i["due"] and i["due"] < as_of), key=lambda i: i["due"])
    blocked = [i for i in open_items if i["blocked"]]
    horizon = as_of + dt.timedelta(days=LOOKAHEAD_DAYS)
    due_soon = sorted((i for i in open_items if i["due"] and as_of <= i["due"] <= horizon),
                      key=lambda i: i["due"])
    streams = defaultdict(list)
    for i in items:
        streams[i["stream"]].append(i)
    stream_rows = []
    for name, rows in sorted(streams.items()):
        s_open = [i for i in rows if not i["done"]]
        s_block = [i for i in s_open if i["blocked"]]
        s_over = [i for i in s_open if i["due"] and i["due"] < as_of]
        status, _ = rag(len(s_block), len(s_over), len(s_open))
        stream_rows.append({"name": name, "done": len(rows) - len(s_open), "total": len(rows),
                            "blocked": len(s_block), "overdue": len(s_over), "rag": status})
    people = defaultdict(lambda: {"open": 0, "overdue": 0, "blocked": 0})
    for i in open_items:
        p = people[i["assignee"]]
        p["open"] += 1
        p["overdue"] += bool(i["due"] and i["due"] < as_of)
        p["blocked"] += i["blocked"]
    escalations = [i for i in open_items
                   if i["priority"].lower() in HIGH and (i["blocked"] or (i["due"] and i["due"] < as_of))]
    overall, reason = rag(len(blocked), len(overdue), len(open_items))
    return {"as_of": as_of, "total": len(items), "done": len(items) - len(open_items),
            "open": len(open_items), "overall": overall, "reason": reason, "overdue": overdue,
            "blocked": blocked, "due_soon": due_soon, "streams": stream_rows,
            "people": dict(people), "escalations": escalations}


def days(as_of, due):
    n = (as_of - due).days
    return f"{n} day" if n == 1 else f"{n} days"


def render(a, title):
    as_of = a["as_of"]
    pct = round(100 * a["done"] / a["total"]) if a["total"] else 0
    out = [f"# {title}", "", f"**Week ending:** {as_of.isoformat()}  ",
           f"**Overall status:** {a['overall']} ({a['reason']})  ",
           f"**Progress:** {a['done']} of {a['total']} items complete ({pct}%)", ""]
    out += ["## Progress by workstream", "",
            "| Workstream | Complete | Blocked | Overdue | Status |", "|---|---|---|---|---|"]
    for s in a["streams"]:
        out.append(f"| {s['name']} | {s['done']} of {s['total']} | {s['blocked']} | {s['overdue']} | {s['rag']} |")
    out += ["", "## Needs a decision or escalation", ""]
    if a["escalations"]:
        for i in a["escalations"]:
            why = "blocked" if i["blocked"] else f"{days(as_of, i['due'])} overdue"
            out.append(f"- **{i['key']} {i['summary']}** ({i['priority']}, {i['assignee']}): {why}. "
                       "[Owner to add: decision needed, options, by when]")
    else:
        out.append("- None this week.")
    out += ["", "## Blocked", ""]
    out += [f"- {i['key']} {i['summary']} ({i['assignee']})" for i in a["blocked"]] or ["- None."]
    out += ["", "## Overdue", ""]
    out += [f"- {i['key']} {i['summary']} ({i['assignee']}): due {i['due'].isoformat()}, "
            f"{days(as_of, i['due'])} late" for i in a["overdue"]] or ["- None."]
    out += ["", f"## Due in the next {LOOKAHEAD_DAYS} days", ""]
    out += [f"- {i['due'].isoformat()}: {i['key']} {i['summary']} ({i['assignee']})"
            for i in a["due_soon"]] or ["- Nothing due."]
    out += ["", "## Team workload", "", "| Person | Open items | Overdue | Blocked | Note |", "|---|---|---|---|---|"]
    for name, p in sorted(a["people"].items(), key=lambda kv: -kv[1]["open"]):
        note = ""
        if name == "Unassigned":
            note = "Needs an owner"
        elif p["open"] > MAX_OPEN_PER_PERSON:
            note = f"Over {MAX_OPEN_PER_PERSON} open items: rebalance"
        out.append(f"| {name} | {p['open']} | {p['overdue']} | {p['blocked']} | {note} |")
    return "\n".join(out) + "\n"


def ai_prompt(report):
    return ("Write a four-sentence executive summary of this weekly project status report for a "
            "senior stakeholder: overall status, the main reason for it, the biggest risk to the "
            "schedule, and the one decision needed.\n\n" + report)


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Weekly status report from an issue export.")
    ap.add_argument("csv_path")
    ap.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today(),
                    help="report date, YYYY-MM-DD (default: today)")
    ap.add_argument("--title", default="Weekly project status report")
    ap.add_argument("-o", "--output", help="write the report to this file")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    report = render(analyse(load(args.csv_path), args.as_of), args.title)
    report += ai_assist.section(args.ai, "Executive summary", ai_prompt(report), source=report)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
        print(f"Wrote {args.output}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
