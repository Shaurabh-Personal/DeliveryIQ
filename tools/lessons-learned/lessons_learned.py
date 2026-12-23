#!/usr/bin/env python3
"""Lessons-learned miner.

Reads the retrospective notes from several releases and finds what keeps
going wrong. Most teams write lessons down and then repeat them, because
nobody reads ten retrospectives side by side. This tool does that reading:
it groups problems into themes, counts in how many retrospectives each
theme appears, shows whether it is getting better or worse, and lists
actions that were agreed more than once, which usually means never done.

Themes are matched by keyword from themes.json, which you can edit. Each
theme shows the sentences it was matched on, so you can check it.

Usage:
    python lessons_learned.py sample-data/retros
    python lessons_learned.py my-retros -o lessons.md
    python lessons_learned.py my-retros --ai openai,gemini   (AI classifies what keywords miss)

With --ai, a model assigns each problem to a theme, which catches wording
the keyword list does not know. With two providers, a match counts only
when both agree. The counting and trends are still done by this code.

Each retrospective is a text or Markdown file with a "Date: YYYY-MM-DD" line
and headings containing "wrong" (or "improve"), "well" and "action".
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import ai_assist  # noqa: E402

RECURRING = 3      # a theme seen in this many retrospectives is recurring
STOP = set("a an the to of for and or in on with at by from we our is are be it that this each every all "
           "before after into up as will should must more less than not no".split())


def read_retro(path):
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    m = re.search(r"^date\s*:\s*(\d{4}-\d{2}-\d{2})", text, re.I | re.M)
    if not m:
        raise SystemExit(f"{path}: no 'Date: YYYY-MM-DD' line")
    title = re.search(r"^#\s+(.+)$", text, re.M)
    sections, current = {"wrong": [], "well": [], "action": []}, None
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            low = line.lower()
            current = ("wrong" if "wrong" in low or "improve" in low or "problem" in low
                       else "well" if "well" in low else "action" if "action" in low else None)
            continue
        item = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip()
        if current and item and not re.match(r"^date\s*:", item, re.I):
            sections[current].append(item)
    return {"file": os.path.basename(path), "date": dt.date.fromisoformat(m.group(1)),
            "title": title.group(1).strip() if title else os.path.basename(path), **sections}


def load(folder):
    paths = sorted(glob.glob(os.path.join(folder, "*.md")) + glob.glob(os.path.join(folder, "*.txt")))
    if not paths:
        raise SystemExit(f"No .md or .txt files in {folder}")
    return sorted((read_retro(p) for p in paths), key=lambda r: r["date"])


def key_words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and len(w) > 2}


def problem_lines(retros):
    """Every recorded problem, numbered, as (number, retro index, line)."""
    out = []
    for i, r in enumerate(retros):
        for line in r["wrong"]:
            out.append((len(out) + 1, i, line))
    return out


PROMPT = """Below are numbered problems recorded in project retrospectives, and a list of themes.
Assign each problem to the theme or themes it belongs to.

Return JSON in exactly this shape:
{"assignments": [{"line": 1, "themes": ["..."]}]}

Rules:
- Use the theme names exactly as listed wherever one fits.
- If no listed theme fits, you may give a new theme of at most five words. Reuse the same new name for similar problems.
- Give every line number once. Use an empty list for a problem that fits nothing.
"""


def ai_assignments(retros, themes, replies):
    """Turn the providers' classifications into extra theme matches.

    A match is accepted only if every provider that answered proposes it,
    the line number exists, and the theme is either on the list or a new
    theme given to at least two different problems. Counting and trends are
    then done by `analyse`, exactly as for keyword matches.
    """
    lines = {n: (i, line) for n, i, line in problem_lines(retros)}
    known = {t["theme"].lower(): t["theme"] for t in themes}
    votes = defaultdict(set)                      # (line number, theme) -> providers
    for provider, data in replies.items():
        rows = data.get("assignments") if isinstance(data.get("assignments"), list) else []
        for row in rows:
            n = ai_assist.as_int(row.get("line"), 1, len(lines)) if isinstance(row, dict) else None
            if n is None or not isinstance(row.get("themes"), list):
                continue
            for theme in row["themes"]:
                if isinstance(theme, str) and theme.strip() and len(theme.split()) <= 5:
                    name = known.get(theme.strip().lower(), theme.strip().capitalize())
                    votes[(n, name)].add(provider)
    agreed = [(n, theme) for (n, theme), who in votes.items() if len(who) == len(replies)]
    new_counts = defaultdict(int)
    for n, theme in agreed:
        if theme not in known.values():
            new_counts[theme] += 1
    extra = defaultdict(set)
    for n, theme in agreed:
        if theme in known.values() or new_counts[theme] >= 2:
            extra[lines[n]].add(theme)
    return dict(extra)


def analyse(retros, themes, extra=None):
    hits = defaultdict(list)          # theme -> [(retro index, sentence)]
    unmatched = []
    ai_added = 0
    for i, r in enumerate(retros):
        for line in r["wrong"]:
            low = line.lower()
            matched = [t["theme"] for t in themes if any(k in low for k in t["keywords"])]
            for name in sorted((extra or {}).get((i, line), ())):
                if name not in matched:
                    matched.append(name)
                    ai_added += 1
            for name in matched:
                hits[name].append((i, line))
            if not matched:
                unmatched.append((i, line))
    half = len(retros) / 2
    rows = []
    for name, found in hits.items():
        where = sorted({i for i, _ in found})
        early = sum(i < half for i in where)
        late = len(where) - early
        trend = ("Seen once" if len(where) == 1 else
                 "Getting worse" if late > early else "Improving" if late < early else "Steady")
        rows.append({"theme": name, "retros": len(where), "mentions": len(found),
                     "first": retros[where[0]]["date"], "last": retros[where[-1]]["date"],
                     "in_latest": where[-1] == len(retros) - 1, "trend": trend,
                     "recurring": len(where) >= RECURRING, "examples": found})
    rows.sort(key=lambda r: (-r["retros"], -r["mentions"], r["theme"]))

    # Actions agreed in more than one retrospective: same action if most key words match.
    actions = [(i, a, key_words(a)) for i, r in enumerate(retros) for a in r["action"]]
    repeated, used = [], set()
    for x, (i, a, wa) in enumerate(actions):
        if x in used or not wa:
            continue
        group = [(i, a)]
        for y in range(x + 1, len(actions)):
            j, b, wb = actions[y]
            if y not in used and j != i and wb and len(wa & wb) / min(len(wa), len(wb)) >= 0.6:
                group.append((j, b))
                used.add(y)
        if len({g[0] for g in group}) > 1:
            repeated.append(group)
    well, wording = defaultdict(int), {}
    for r in retros:
        for line in r["well"]:
            key = line.lower().rstrip(".")
            well[key] += 1
            wording.setdefault(key, line.rstrip("."))
    return {"themes": rows, "unmatched": unmatched, "repeated": repeated, "ai_added": ai_added,
            "kept_working": sorted(wording[k] for k, v in well.items() if v >= 2)}


def render(retros, a, title, providers=None):
    label = lambda i: retros[i]["date"].isoformat()   # noqa: E731
    recurring = [t for t in a["themes"] if t["recurring"]]
    out = [f"# {title}", "", f"**Retrospectives read:** {len(retros)} "
           f"({retros[0]['date'].isoformat()} to {retros[-1]['date'].isoformat()})  ",
           f"**Recurring problems:** {len(recurring)} (seen in {RECURRING} or more retrospectives)  ",
           f"**Actions agreed more than once:** {len(a['repeated'])}", ""]
    if providers is not None:
        out += [f"**AI classification ({ai_assist.names(providers) or 'no provider answered'}):** added "
                f"{a['ai_added']} theme match(es) the keywords missed. Counts and trends below include them.", ""]
    out += ["## Problems by theme", "",
           "| Theme | Retrospectives | First seen | Last seen | In latest | Trend |", "|---|---:|---|---|---|---|"]
    for t in a["themes"]:
        mark = "**" if t["recurring"] else ""
        out.append(f"| {mark}{t['theme']}{mark} | {t['retros']} of {len(retros)} | {t['first'].isoformat()} | "
                   f"{t['last'].isoformat()} | {'Yes' if t['in_latest'] else 'No'} | {t['trend']} |")
    out += ["", "Trend compares the first half of the retrospectives with the second half.", "",
            "## Recurring problems in the team's words", ""]
    for t in recurring:
        out += [f"**{t['theme']}** ({t['retros']} retrospectives)", ""]
        out += [f"- {label(i)}: {line}" for i, line in t["examples"]]
        out += [""]
    if not recurring:
        out += ["- No theme appears in three or more retrospectives.", ""]
    out += ["## Actions agreed more than once", "",
            "An action that is agreed again was probably not completed the first time."]
    for group in a["repeated"]:
        out += ["", f"- Agreed {len(group)} times:"]
        out += [f"  - {label(i)}: {text}" for i, text in group]
    if not a["repeated"]:
        out += ["", "- None."]
    out += ["", "## What keeps working", ""]
    out += [f"- {k}" for k in a["kept_working"]] or ["- Nothing was listed twice."]
    out += ["", "## Not matched to a theme", "",
            "Problems the keyword list did not recognise. Read these, and add keywords to themes.json if a pattern shows."]
    out += [""] + [f"- {label(i)}: {line}" for i, line in a["unmatched"]] if a["unmatched"] else ["", "- None."]
    return "\n".join(out) + "\n"


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Find recurring problems across retrospectives.")
    ap.add_argument("folder")
    ap.add_argument("--themes", default=os.path.join(HERE, "themes.json"))
    ap.add_argument("--title", default="Lessons learned across releases")
    ap.add_argument("-o", "--output")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    retros = load(args.folder)
    with open(args.themes, encoding="utf-8") as f:
        themes = json.load(f)
    extra, answered = None, None
    if args.ai:
        listing = "\n".join(f"{n}. {line}" for n, _, line in problem_lines(retros))
        names = "\n".join(f"- {t['theme']}" for t in themes)
        replies = ai_assist.collect(args.ai, f"{PROMPT}\nTHEMES:\n{names}\n\nPROBLEMS:\n{listing}")
        extra, answered = ai_assignments(retros, themes, replies), list(replies)
    report = render(retros, analyse(retros, themes, extra), args.title, answered)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
        print(f"Wrote {args.output}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
