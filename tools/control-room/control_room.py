#!/usr/bin/env python3
"""Project control room.

Runs the other tools over one project's files and writes a single-page
weekly brief: the overall position, the decisions the project manager
needs from stakeholders, the top risks, schedule and cost, actions that
are overdue or unowned, people who are over-allocated and dependencies that
are holding up work.

One config file lists where the project's files are. Every section is
optional: leave a file out and that part of the brief is skipped.

Usage:
    python control_room.py sample-data/project.json
    python control_room.py my-project.json -o weekly-brief.md
    python control_room.py my-project.json --ai openai,gemini

With --ai, the meeting notes and the brief are also read by a model (with
the same quote checks as in those tools) and a covering note is drafted,
with every figure in it checked against the brief.
"""
import argparse
import datetime as dt
import importlib.util
import json
import os
import sys

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, TOOLS)
import ai_assist  # noqa: E402


def tool(folder, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(TOOLS, folder, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def gather(cfg, root, ai=None):
    """Run each tool whose input file is listed in the config. Returns their results."""
    as_of = dt.date.fromisoformat(cfg["as_of"]) if cfg.get("as_of") else dt.date.today()
    path = lambda p: os.path.normpath(os.path.join(root, p))   # noqa: E731
    r = {"as_of": as_of}
    if cfg.get("issues"):
        m = tool("status-report", "status_report")
        r["status"] = m.analyse(m.load(path(cfg["issues"])), as_of)
    if cfg.get("plan"):
        m = tool("earned-value", "earned_value")
        r["ev"] = m.analyse(m.load(path(cfg["plan"])), as_of)
        r["ev_reading"] = m.reading(r["ev"])
        r["ev_rag"] = (m.rag(r["ev"]["overall"]["spi"]), m.rag(r["ev"]["overall"]["cpi"]))
    if cfg.get("brief"):
        m = tool("risk-register", "risk_register")
        with open(path(cfg["brief"]), encoding="utf-8-sig") as f:
            text = f.read()
        with open(os.path.join(TOOLS, "risk-register", "risk_library.json"), encoding="utf-8") as f:
            r["risks"] = m.analyse(text, json.load(f))
        if ai:
            found = ", ".join(sorted({x["category"] for x in r["risks"]["risks"]})) or "none"
            m.ai_merge(r["risks"], text, ai_assist.collect(
                ai, f"{m.PROMPT}\nCATEGORIES ALREADY FOUND: {found}\n\nBRIEF:\n{text}"))
    if cfg.get("meeting_notes"):
        m = tool("meeting-actions", "meeting_actions")
        actions = []
        for p in cfg["meeting_notes"]:
            with open(path(p), encoding="utf-8-sig") as f:
                notes = f.read()
            res = m.parse(notes, as_of)
            if ai:
                m.ai_merge(res, notes, ai_assist.collect(ai, m.PROMPT + notes))
            actions += [dict(a, meeting=res["title"]) for a in res["actions"]]
        r["actions"] = actions
    if cfg.get("baseline") and cfg.get("change_requests"):
        m = tool("scope-change", "scope_change")
        with open(path(cfg["baseline"]), encoding="utf-8-sig") as f:
            base = json.load(f)
        changes = []
        for p in cfg["change_requests"]:
            with open(path(p), encoding="utf-8-sig") as f:
                cr = json.load(f)
            changes.append((cr, m.analyse(base, cr)))
        r["changes"] = changes
    if cfg.get("capacity_folder"):
        m = tool("capacity-planner", "capacity_planner")
        people, allocs, off = m.load(path(cfg["capacity_folder"]))
        r["capacity"] = m.analyse(people, allocs, off, as_of, int(cfg.get("capacity_weeks", 4)))
        r["people"] = people
    if cfg.get("dependencies"):
        m = tool("dependency-map", "dependency_map")
        items = m.load(path(cfg["dependencies"]))
        r["deps"] = m.analyse(items, as_of)
        r["dep_items"] = items
    return r


def overall(r):
    """Worst of the signals available. Stated so the reader can check it."""
    signals = []
    if "status" in r:
        signals.append(("work items", r["status"]["overall"]))
    if "ev" in r:
        signals += [("schedule", r["ev_rag"][0]), ("cost", r["ev_rag"][1])]
    signals = [(n, s) for n, s in signals if s in ("RED", "AMBER", "GREEN")]
    if not signals:
        return "n/a", "no status inputs"
    order = {"RED": 0, "AMBER": 1, "GREEN": 2}
    worst = min(signals, key=lambda x: order[x[1]])[1]
    return worst, ", ".join(f"{n} {s}" for n, s in signals)


def render(cfg, r):
    as_of = r["as_of"]
    status, basis = overall(r)
    out = [f"# Weekly project brief: {cfg.get('project', 'Project')}", "",
           f"**As of:** {as_of.isoformat()}  ", f"**Overall:** {status} ({basis})", ""]

    decisions = []
    for i in r.get("status", {}).get("escalations", []):
        why = "blocked" if i["blocked"] else f"overdue since {i['due'].isoformat()}"
        decisions.append(f"{i['key']} {i['summary']} is {why} ({i['assignee']}).")
    for cr, a in r.get("changes", []):
        decisions.append(f"Change {cr['id']} {cr['title']} ({a['effort']:.0f} person-days): "
                         f"recommended option is **{a['recommendation'].lower()}**. Needs approval.")
    for t, waiting in r.get("deps", {}).get("at_risk", {}).items():
        it = r["dep_items"][t]
        decisions.append(f"{t} {it['item']} ({it['team']}) is holding up {len(waiting)} other item(s).")
    out += ["## Needs a decision or escalation", ""]
    out += [f"{n}. {d}" for n, d in enumerate(decisions, 1)] or ["- Nothing this week."]

    if "status" in r:
        s = r["status"]
        pct = round(100 * s["done"] / s["total"]) if s["total"] else 0
        out += ["", "## Progress", "",
                f"- {s['done']} of {s['total']} items complete ({pct}%); {len(s['blocked'])} blocked, "
                f"{len(s['overdue'])} overdue, {len(s['due_soon'])} due in the next 7 days."]
        out += [f"- {x['name']}: {x['done']} of {x['total']} complete, {x['rag']}" for x in s["streams"]]
    if "ev" in r:
        out += ["", "## Schedule and cost", ""] + [f"- {line}" for line in r["ev_reading"]]
    if "risks" in r:
        top = r["risks"]["risks"][:3]
        out += ["", "## Top risks", ""]
        out += [f"- **{x['category']}** ({x['level']}, score {x['score']}): {x['risk']} Response: {x['mitigation']}"
                for x in top] or ["- None identified."]
    if "actions" in r:
        late = [a for a in r["actions"] if a["due"] and a["due"] < as_of]
        loose = [a for a in r["actions"] if not a["owner"] or not a["due"]]
        out += ["", "## Actions from meetings", "",
                f"- {len(r['actions'])} open; {len(late)} past their date; {len(loose)} with no owner or no date."]
        out += [f"- Past date: {a['task']} ({a['owner'] or 'no owner'}, due {a['due'].isoformat()})" for a in late]
        out += [f"- Incomplete: {a['task']} ({a['owner'] or 'no owner'}, {a['due'].isoformat() if a['due'] else 'no date'})"
                for a in loose]
    if "capacity" in r:
        out += ["", "## People", ""]
        out += [f"- {o['person']} ({r['people'][o['person']]['team']}) is over-allocated by {o['excess']:g} person-days "
                f"across {len(o['weeks'])} week(s): {', '.join(o['projects'])}." for o in r["capacity"]["over"]] or \
               ["- Nobody is over-allocated in the coming weeks."]
    if "deps" in r:
        d = r["deps"]
        out += ["", "## Dependencies", "",
                f"- {len(d['cycles'])} circular, {len(d['date_conflicts'])} date conflict(s), "
                f"{len(d['at_risk'])} blocked or late item(s) holding up other work."]
        out += [f"- {i} is due before {dep}, which it depends on." for i, dep in d["date_conflicts"]]
    out += ["", "---", "Built from the project's issue export, plan, brief, meeting notes, change requests, "
            "capacity data and dependency list. Each section comes from one tool in this repository."]
    return "\n".join(out) + "\n"


def ai_prompt(brief):
    return ("Write a covering note of at most 90 words for this weekly project brief, addressed to the "
            "project sponsor. Say the overall position and the decisions needed from them. "
            "Use only what the brief states.\n\n" + brief)


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="One-page weekly project brief from all project files.")
    ap.add_argument("config_path")
    ap.add_argument("-o", "--output")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    with open(args.config_path, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    root = os.path.dirname(os.path.abspath(args.config_path))
    brief = render(cfg, gather(cfg, root, args.ai))
    brief += ai_assist.section(args.ai, "Covering note to the sponsor", ai_prompt(brief), source=brief)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(brief)
        print(f"Wrote {args.output}")
    else:
        print(brief)
    return 0


if __name__ == "__main__":
    sys.exit(main())
