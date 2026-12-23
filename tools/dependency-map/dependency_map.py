#!/usr/bin/env python3
"""Cross-team dependency map.

Reads a list of work items and what each depends on, then shows where the
plan is fragile: circular dependencies, dates that cannot work (an item due
before something it depends on), work at risk behind a blocked or late
item, the items most other work waits on, and the hand-offs between teams.
Draws the map as a Mermaid diagram, which GitHub renders.

Usage:
    python dependency_map.py sample-data/dependencies.csv --as-of 2027-01-15
    python dependency_map.py deps.csv -o dependency-map.md
    python dependency_map.py deps.csv --ai openai       (optional commentary)

Columns: ID, Item, Team, Depends on, Status, Due
    "Depends on" holds IDs separated by semicolons. Status: Done, In Progress,
    To Do or Blocked.
"""
import argparse
import csv
import datetime as dt
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ai_assist  # noqa: E402


def load(path):
    items = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            key = r["ID"].strip()
            if key in items:
                raise SystemExit(f"Duplicate ID {key}")
            due = (r.get("Due") or "").strip()
            items[key] = {"id": key, "item": r["Item"].strip(), "team": r["Team"].strip(),
                          "deps": [d.strip() for d in (r.get("Depends on") or "").split(";") if d.strip()],
                          "status": (r.get("Status") or "").strip() or "To Do",
                          "due": dt.date.fromisoformat(due) if due else None}
    for it in items.values():
        for d in it["deps"]:
            if d not in items:
                raise SystemExit(f"{it['id']} depends on {d}, which is not in the file")
    return items


def natural(key):
    """Sort D2 before D10."""
    return [int(p) if p.isdigit() else p for p in re.findall(r"\d+|\D+", key)]


def find_cycles(items):
    """Return each circular chain once, as a list of IDs."""
    cycles, seen_sets, state, stack = [], set(), {}, []

    def visit(n):
        state[n] = 1
        stack.append(n)
        for d in items[n]["deps"]:
            if state.get(d) == 1:
                cyc = stack[stack.index(d):]
                if frozenset(cyc) not in seen_sets:
                    seen_sets.add(frozenset(cyc))
                    cycles.append(cyc + [d])
            elif state.get(d) is None:
                visit(d)
        stack.pop()
        state[n] = 2

    for n in items:
        if state.get(n) is None:
            visit(n)
    return cycles


def downstream(items):
    """For each item, every item that directly or indirectly waits on it."""
    children = defaultdict(set)
    for it in items.values():
        for d in it["deps"]:
            children[d].add(it["id"])
    result = {}
    for n in items:
        seen, todo = set(), list(children[n])
        while todo:
            c = todo.pop()
            if c not in seen and c != n:
                seen.add(c)
                todo.extend(children[c])
        result[n] = seen
    return result


def longest_chain(items, in_cycle):
    """Longest run of items that must happen one after another."""
    memo = {}

    def chain(n):
        if n not in memo:
            memo[n] = [n]                     # guards against cycles
            best = max((chain(d) for d in items[n]["deps"] if d not in in_cycle), key=len, default=[])
            memo[n] = best + [n]
        return memo[n]

    return max((chain(n) for n in items if n not in in_cycle), key=len, default=[])


def analyse(items, as_of):
    cycles = find_cycles(items)
    in_cycle = {n for c in cycles for n in c}
    down = downstream(items)
    done = lambda n: items[n]["status"].lower() == "done"   # noqa: E731
    date_conflicts = [(it["id"], d) for it in items.values() for d in it["deps"]
                      if it["due"] and items[d]["due"] and it["due"] < items[d]["due"]]
    trouble = [it["id"] for it in items.values() if not done(it["id"])
               and (it["status"].lower() == "blocked" or (it["due"] and it["due"] < as_of))]
    at_risk = {}
    for t in trouble:
        waiting = sorted((n for n in down[t] if not done(n)), key=natural)
        if waiting:
            at_risk[t] = waiting
    spof = sorted(((n, len([x for x in down[n] if not done(x)])) for n in items if not done(n)),
                  key=lambda kv: (-kv[1], kv[0]))
    spof = [(n, c) for n, c in spof if c >= 2][:5]
    handoffs = defaultdict(int)
    for it in items.values():
        for d in it["deps"]:
            if items[d]["team"] != it["team"] and not done(it["id"]):
                handoffs[(items[d]["team"], it["team"])] += 1
    return {"as_of": as_of, "cycles": cycles, "date_conflicts": date_conflicts, "at_risk": at_risk,
            "spof": spof, "handoffs": dict(handoffs), "chain": longest_chain(items, in_cycle),
            "trouble": trouble}


def mermaid(items, a):
    hot = set(a["trouble"])
    risky = {n for v in a["at_risk"].values() for n in v} - hot
    lines = ["```mermaid", "flowchart LR"]
    teams = defaultdict(list)
    for it in items.values():
        teams[it["team"]].append(it)
    for i, (team, members) in enumerate(sorted(teams.items())):
        lines.append(f'  subgraph T{i}["{team}"]')
        for it in members:
            label = it["item"].replace('"', "'")
            lines.append(f'    {node(it["id"])}["{it["id"]}: {label}"]')
        lines.append("  end")
    for it in items.values():
        for d in it["deps"]:
            lines.append(f"  {node(d)} --> {node(it['id'])}")
    lines += ["  classDef trouble fill:#f8d7da,stroke:#b02a37,color:#000;",
              "  classDef risk fill:#fff3cd,stroke:#997404,color:#000;",
              "  classDef done fill:#d1e7dd,stroke:#0f5132,color:#000;"]
    for name, group in (("trouble", hot), ("risk", risky),
                        ("done", {n for n, it in items.items() if it["status"].lower() == "done"})):
        if group:
            lines.append(f"  class {','.join(node(n) for n in sorted(group, key=natural))} {name};")
    lines.append("```")
    return lines


def node(key):
    return "n_" + "".join(ch if ch.isalnum() else "_" for ch in key)


def render(items, a, title):
    name = lambda n: f"{n} {items[n]['item']} ({items[n]['team']})"   # noqa: E731
    out = [f"# {title}", "", f"**As of:** {a['as_of'].isoformat()}  ",
           f"**Items:** {len(items)} across {len({i['team'] for i in items.values()})} teams  ",
           f"**Circular dependencies:** {len(a['cycles'])} · **Date conflicts:** {len(a['date_conflicts'])} · "
           f"**Blocked or late items holding up other work:** {len(a['at_risk'])}", "",
           "## Blocked or late items and what waits on them", ""]
    for t, waiting in a["at_risk"].items():
        it = items[t]
        why = "blocked" if it["status"].lower() == "blocked" else f"due {it['due'].isoformat()}, not done"
        out.append(f"- **{name(t)}**: {why}. {len(waiting)} item(s) wait on it: {', '.join(waiting)}.")
    if not a["at_risk"]:
        out.append("- None.")
    out += ["", "## Dates that cannot work", ""]
    out += [f"- {name(i)} is due {items[i]['due'].isoformat()}, before {name(d)} which it depends on "
            f"(due {items[d]['due'].isoformat()})." for i, d in a["date_conflicts"]] or ["- None."]
    out += ["", "## Circular dependencies", ""]
    out += [f"- {' -> '.join(c)}" for c in a["cycles"]] or ["- None."]
    out += ["", "## Items most other work waits on", ""]
    out += [f"- {name(n)}: {c} unfinished items depend on it, directly or indirectly."
            for n, c in a["spof"]] or ["- No item has two or more unfinished items waiting on it."]
    out += ["", "## Longest dependency chain", ""]
    out.append(f"{len(a['chain'])} items in sequence: " + " -> ".join(a["chain"]) if a["chain"] else "None.")
    out += ["", "## Hand-offs between teams (open work only)", "", "| From | To | Hand-offs |", "|---|---|---:|"]
    out += [f"| {f} | {t} | {n} |" for (f, t), n in sorted(a["handoffs"].items(), key=lambda kv: -kv[1])] or \
           ["| None | | |"]
    out += ["", "## Map", "", "Red: blocked or late. Yellow: waiting on a red item. Green: done.", ""]
    out += mermaid(items, a)
    return "\n".join(out) + "\n"


def ai_prompt(report):
    text = report.split("## Map")[0]
    return ("From this dependency analysis, name the two actions a project manager should take first "
            "and why, in under 120 words. Refer to items by their IDs exactly as given and add no new facts.\n\n" + text)


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Find fragile points in cross-team dependencies.")
    ap.add_argument("csv_path")
    ap.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today())
    ap.add_argument("--title", default="Cross-team dependency map")
    ap.add_argument("-o", "--output")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    items = load(args.csv_path)
    report = render(items, analyse(items, args.as_of), args.title)
    report += ai_assist.section(args.ai, "Where to act first", ai_prompt(report), source=report)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
        print(f"Wrote {args.output}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
