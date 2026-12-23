#!/usr/bin/env python3
"""Write ten invented issue exports for the weekly-status-report benchmark.

    python project-management/benchmark/make_inputs.py

The benchmark needs a different input for every attempt, of similar size, or the second attempt
is faster just because the file is familiar. This writes week-01.csv to week-10.csv in
project-management/benchmark/inputs/. They are generated from a fixed seed, so running it again
gives the same files. Every project, person and issue in them is invented.
"""
import csv
import datetime as dt
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "inputs")
PROJECTS = [
    ("Customer portal refresh", "PORT", ["Sign-in", "Account pages", "Testing and rollout"],
     ["Redesign sign-in page", "Add single sign-on", "Password reset by email", "Session timeout warning", "Profile page", "Order history page",
      "Invoice download", "Address book", "Accessibility audit fixes", "Browser compatibility tests", "Load test at peak volume",
      "Pilot with ten customers", "Help content update", "Analytics events", "Error page redesign", "Go-live checklist review"]),
    ("Warehouse scanning app", "SCAN", ["Mobile app", "Back office", "Field rollout"],
     ["Barcode scan screen", "Offline queue for scans", "Sync conflicts handling", "Stock count workflow", "Returns workflow", "Label printing",
      "Supervisor dashboard", "Daily exception report", "Role permissions", "Device enrolment", "Battery usage tests", "Site survey for Wi-Fi",
      "Training material", "Pilot at first warehouse", "Second warehouse rollout", "Support handover"]),
    ("Billing system migration", "BILL", ["Data migration", "Integration", "Cutover"],
     ["Map legacy customer fields", "Migrate open invoices", "Migrate payment history", "Reconciliation report", "Tax rules configuration",
      "Payment gateway integration", "Ledger export", "Dunning letters", "Credit note workflow", "Parallel run month one", "Parallel run month two",
      "Cutover rehearsal", "Rollback plan", "Finance team training", "Archive legacy data", "Decommission old servers"]),
    ("Field service scheduling", "FSS", ["Scheduling engine", "Engineer app", "Operations"],
     ["Skills matrix import", "Travel time estimates", "Automatic assignment rules", "Manual override screen", "Engineer day view",
      "Job completion form", "Parts request", "Customer arrival notice", "Overtime rules", "Regional calendars", "Dispatcher training",
      "Pilot in one region", "Capacity report", "Missed visit alerts", "Audit log", "Service level report"]),
    ("Data platform upgrade", "DATA", ["Ingestion", "Warehouse", "Reporting"],
     ["Upgrade ingestion service", "Schema registry", "Late data handling", "Partitioning strategy", "Cost monitoring", "Access roles review",
      "Rebuild sales model", "Rebuild finance model", "Data quality checks", "Backfill two years", "Dashboard migration", "Report certification",
      "Query performance tests", "Retire old cluster", "Runbook update", "Analyst training"]),
]
PEOPLE = ["Dev A", "Dev B", "Dev C", "QA A", "QA B", "Analyst A", "Designer A", ""]
PRIORITIES = ["Highest", "High", "High", "Medium", "Medium", "Medium", "Low"]


def export(week, rng):
    name, key, streams, titles = PROJECTS[(week - 1) % len(PROJECTS)]
    as_of = dt.date(2027, 3, 1) + dt.timedelta(weeks=week - 1)          # a Monday
    titles = titles[:]
    rng.shuffle(titles)
    rows = []
    for n, title in enumerate(titles[:rng.randint(14, 16)], 1):
        offset = rng.randint(-12, 21)
        due = as_of + dt.timedelta(days=offset)
        if offset < -6:
            status = rng.choice(["Done", "Done", "Done", "In Progress"])
        elif offset < 0:
            status = rng.choice(["Done", "In Progress", "In Progress", "Blocked"])
        elif offset < 7:
            status = rng.choice(["In Progress", "In Progress", "To Do", "Blocked"])
        else:
            status = rng.choice(["To Do", "To Do", "To Do", "In Progress"])
        flagged = "Impediment" if status == "Blocked" or (status == "In Progress" and rng.random() < 0.08) else ""
        rows.append([f"{key}-{100 + n}", title, status, rng.choice(PRIORITIES), rng.choice(PEOPLE), due.isoformat(),
                     streams[(n - 1) % len(streams)], flagged])
    return name, as_of, rows


def main():
    os.makedirs(OUT, exist_ok=True)
    rng = random.Random(20270301)
    lines = ["# Inputs for the weekly-status-report benchmark", "",
             "Ten invented issue exports of similar size, written by `make_inputs.py` from a fixed seed. Use each file for one attempt only.", "",
             "Suggested pairing, alternating which method goes first:", "",
             "| Pair | Do first | File | Then | File | Report date (`--as-of`) |", "|---:|---|---|---|---|---|"]
    exports = []
    for week in range(1, 11):
        name, as_of, rows = export(week, rng)
        path = os.path.join(OUT, f"week-{week:02d}.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["Issue key", "Summary", "Status", "Priority", "Assignee", "Due Date", "Workstream", "Flagged"])
            w.writerows(rows)
        exports.append((week, name, as_of, len(rows)))
    for pair in range(1, 6):
        a, b = exports[2 * pair - 2], exports[2 * pair - 1]
        first, second = ("manual", "assisted") if pair % 2 else ("assisted", "manual")
        lines.append(f"| {pair} | {first} | `week-{a[0]:02d}.csv` | {second} | `week-{b[0]:02d}.csv` | {a[2].isoformat()} and {b[2].isoformat()} |")
    lines += ["", "| File | Invented project | Issues | Report date |", "|---|---|---:|---|"]
    lines += [f"| `week-{w:02d}.csv` | {name} | {n} | {as_of.isoformat()} |" for w, name, as_of, n in exports]
    lines += ["", "## The assisted attempt", "", "```",
              "python tools/status-report/status_report.py project-management/benchmark/inputs/week-02.csv --as-of 2027-03-08", "```", "",
              "Start the timer before you run it. Read the report, correct anything you would not send, and stop the timer when you would send it.", "",
              "## The manual attempt", "",
              "Open the CSV in a spreadsheet and write the weekly status report as you would at work: overall status, what was done, "
              "what is overdue, what is blocked, what is due next, and anything that needs a decision. Stop the timer when you would send it.", "",
              "Record both attempts on the app's Benchmark page, under the task \"Weekly stakeholder report\", with the same pair number."]
    with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Wrote {len(exports)} files to {OUT}")


if __name__ == "__main__":
    main()
