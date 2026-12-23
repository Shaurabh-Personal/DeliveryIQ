#!/usr/bin/env python3
"""Run all ten tools on their sample data and refresh ../sample-outputs.

    python tools/run_demo.py

Makes no AI calls and needs nothing installed beyond Python 3.9 or later.
"""
import os
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(TOOLS), "sample-outputs")


def t(*parts):
    return os.path.join(TOOLS, *parts)


def o(name):
    return os.path.join(OUT, name)


RUNS = [
    [t("status-report", "status_report.py"), t("status-report", "sample-data", "issues.csv"),
     "--as-of", "2027-01-15", "--title", "Weekly status report: predictive maintenance pilot",
     "-o", o("weekly-status-report.md")],
    [t("meeting-actions", "meeting_actions.py"),
     t("meeting-actions", "sample-data", "2027-01-14-steering-review.md"),
     "-o", o("meeting-decisions-and-actions.md"), "--csv", o("action-tracker.csv")],
    [t("risk-register", "risk_register.py"), t("risk-register", "sample-data", "project-brief.md"),
     "-o", o("raid-log.md"), "--csv", o("risk-register.csv")],
    [t("estimate-calibration", "estimate_calibration.py"),
     t("estimate-calibration", "sample-data", "history.csv"), "--estimate", "9", "--type", "Integration",
     "--factors", o("estimate-factors.json"), "-o", o("estimate-calibration.md")],
    # The change request is sized with the factors written by the step above.
    [t("scope-change", "scope_change.py"), t("scope-change", "sample-data", "baseline.json"),
     t("scope-change", "sample-data", "change-request.json"), "--calibration", o("estimate-factors.json"),
     "-o", o("change-impact-assessment.md"), "--log", o("change-log.csv")],
    [t("earned-value", "earned_value.py"), t("earned-value", "sample-data", "plan.csv"),
     "--as-of", "2027-01-15", "--title", "Earned value report: predictive maintenance pilot",
     "-o", o("earned-value-report.md")],
    [t("capacity-planner", "capacity_planner.py"), t("capacity-planner", "sample-data"),
     "--from", "2027-01-18", "--weeks", "6",
     "--what-if", t("capacity-planner", "sample-data", "new-project.json"), "-o", o("capacity-plan.md")],
    [t("dependency-map", "dependency_map.py"), t("dependency-map", "sample-data", "dependencies.csv"),
     "--as-of", "2027-01-15", "-o", o("dependency-map.md")],
    [t("lessons-learned", "lessons_learned.py"), t("lessons-learned", "sample-data", "retros"),
     "-o", o("lessons-learned.md")],
    [t("control-room", "control_room.py"), t("control-room", "sample-data", "project.json"),
     "-o", o("weekly-project-brief.md")],
]


def main():
    os.makedirs(OUT, exist_ok=True)
    log = o("change-log.csv")
    if os.path.exists(log):
        os.remove(log)   # the tool appends, so start the sample log fresh
    for run in RUNS:
        subprocess.run([sys.executable] + run, check=True)
    print("Done. See the sample-outputs folder.")


if __name__ == "__main__":
    main()
