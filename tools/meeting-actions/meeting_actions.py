#!/usr/bin/env python3
"""Meeting notes to actions.

Reads plain meeting notes and pulls out what a project manager has to follow
up: decisions, action items with owner and due date, open questions and
risks raised. Flags every action that has no owner or no due date, and
writes a follow-up message plus a CSV you can append to an action tracker.

Usage:
    python meeting_actions.py sample-data/2027-01-14-steering-review.md
    python meeting_actions.py notes.md -o summary.md --csv actions.csv
    python meeting_actions.py notes.md --ai openai,gemini   (AI reads unlabelled notes too)

With --ai, a model also extracts items from the notes, which catches
commitments the rules miss ("I'll send it over tomorrow"). Each AI item
must quote the notes word for word or it is dropped, and due dates are
still worked out by this code.

The notes need no special format, but these help:
    Date: 2027-01-14            (used to resolve "by Friday")
    Attendees: Priya, Arjun     (used to recognise owners)
    Decision: ...   Action: ...   Risk: ...
"""
import argparse
import csv
import datetime as dt
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ai_assist  # noqa: E402

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = {m: n for n, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

DECISION = re.compile(r"^(decision|decided|agreed)\s*[:\-]\s*(.+)$|\b(we decided|we agreed|it was agreed|approved)\b", re.I)
ACTION_LABEL = re.compile(r"^(action|todo|to do|ai)\s*[:\-]\s*(.+)$|^\[\s?\]\s*(.+)$", re.I)
QUESTION_LABEL = re.compile(r"^(open question|question|open)\s*[:\-]\s*(.+)$", re.I)
RISK = re.compile(r"^(risk|concern|blocker)\s*[:\-]\s*(.+)$|\b(risk|concern|blocker)\b", re.I)
OWNER_VERB = re.compile(r"^([A-Z][\w.]*(?: [A-Z][\w.]*)?)\s+(?:to|will|needs to|must)\s+(.+)$")
DUE = re.compile(
    r"\b(?:by|before|due|on)\s+("
    r"\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
    r"|(?:next\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
    r"|tomorrow|today|eod|end of (?:the )?week|next week)\b", re.I)


DUE_BARE = re.compile(r"\b(tomorrow|eod|end of (?:the )?week|next week)\b", re.I)


HEDGE = re.compile(r"\b(probably|maybe|hopefully|possibly|might|should be|aim(?:ing)? (?:for|to)|try(?:ing)? (?:for|to)|"
                   r"if all goes well|not sure|roughly|around|ideally)\b", re.I)


def when(action, in_brackets=False):
    """The due date as shown in the report; a date the speaker hedged is marked tentative."""
    if not action["due"]:
        return None
    if not HEDGE.search(action["line"]):
        return action["due"].isoformat()
    return action["due"].isoformat() + (", tentative" if in_brackets else " (tentative)")


def speaker_free(text, first_names):
    """Drop a leading 'Name:' when the name is an attendee, so a transcript line reads as a statement."""
    m = re.match(r"^([A-Z][\w.]*)\s*:\s*(.+)$", text)
    return m.group(2) if m and m.group(1).lower() in first_names else text


def cap(text):
    return text[:1].upper() + text[1:]


def clean(line):
    return re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s*", "", line).strip()


def resolve_due(text, meeting_date):
    """Turn 'by Friday' or 'by 20 Jan' into a date. Returns (date or None, phrase)."""
    m = DUE.search(text) or DUE_BARE.search(text)
    if not m:
        return None, ""
    phrase = m.group(1).lower()
    d = None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", phrase):
        try:
            d = dt.date.fromisoformat(phrase)
        except ValueError:
            d = None
    elif phrase[0].isdigit():
        day = int(re.match(r"\d+", phrase).group())
        month = MONTHS[re.search(r"[a-z]{3}", re.sub(r"^\d+(st|nd|rd|th)?\s+", "", phrase)).group()]
        try:
            d = dt.date(meeting_date.year, month, day)
            if d < meeting_date:
                d = dt.date(meeting_date.year + 1, month, day)
        except ValueError:
            d = None
    elif phrase in ("today", "eod"):
        d = meeting_date
    elif phrase == "tomorrow":
        d = meeting_date + dt.timedelta(days=1)
    elif phrase.startswith("end of"):
        d = meeting_date + dt.timedelta(days=(4 - meeting_date.weekday()) % 7)
    elif phrase == "next week":
        d = meeting_date + dt.timedelta(days=7 - meeting_date.weekday() + 4)
    else:
        name = phrase.replace("next ", "").strip()
        ahead = (WEEKDAYS.index(name) - meeting_date.weekday()) % 7 or 7
        if phrase.startswith("next ") and ahead < 7 - meeting_date.weekday():
            ahead += 7
        d = meeting_date + dt.timedelta(days=ahead)
    return d, m.group(0)


def parse(text, default_date):
    meeting_date, attendees, title = default_date, [], ""
    lines = [l.rstrip() for l in text.splitlines()]
    for l in lines:
        c = clean(l)
        if l.startswith("# ") and not title:
            title = l[2:].strip()
        m = re.match(r"^date\s*:\s*(\d{4}-\d{2}-\d{2})", c, re.I)
        if m:
            meeting_date = dt.date.fromisoformat(m.group(1))
        m = re.match(r"^attendees?\s*:\s*(.+)$", c, re.I)
        if m:
            attendees = [re.sub(r"\s*\(.*?\)", "", a).strip() for a in re.split(r"[,;]", m.group(1)) if a.strip()]
    first_names = {a.split()[0].lower(): a for a in attendees}
    decisions, actions, questions, risks = [], [], [], []

    def owner_of(body):
        m = OWNER_VERB.match(body)
        if m and (not first_names or m.group(1).split()[0].lower() in first_names):
            return first_names.get(m.group(1).split()[0].lower(), m.group(1)), m.group(2)
        m = re.search(r"\((?:owner\s*:\s*)?([A-Z][\w ]*?)\)\s*$", body)
        if m and m.group(1).split()[0].lower() in first_names:
            return first_names[m.group(1).split()[0].lower()], body[:m.start()].strip()
        m = re.search(r"@(\w+)", body)
        if m:
            return first_names.get(m.group(1).lower(), m.group(1)), body.replace(m.group(0), "").strip()
        return "", body

    for l in lines:
        c = clean(l)
        if not c or l.startswith("#") or re.match(r"^(date|attendees?)\s*:", c, re.I):
            continue
        m = ACTION_LABEL.match(c)
        body = next((g for g in (m.group(2), m.group(3)) if g), None) if m else None
        if body is None:
            om = OWNER_VERB.match(c)
            if om and om.group(1).split()[0].lower() in first_names:
                body = c
        if body is not None:
            owner, task = owner_of(body)
            due, phrase = resolve_due(body, meeting_date)
            task = re.sub(r"\s+", " ", task.replace(phrase, "")).strip(" .,;") if phrase else task.strip(" .")
            actions.append({"task": cap(task), "owner": owner, "due": due, "line": c, "found_by": ["rules"]})
            continue
        m = QUESTION_LABEL.match(c)
        if m or c.endswith("?"):
            text = m.group(2) if m else speaker_free(c, first_names)
            if not m:
                text = re.split(r"(?<=[.!])\s+", text)[-1]      # keep only the question sentence
            questions.append({"text": cap(text), "line": c, "found_by": ["rules"]})
            continue
        m = DECISION.search(c)
        if m:
            decisions.append({"text": cap(m.group(2) if m.group(2) else c), "line": c, "found_by": ["rules"]})
            continue
        m = RISK.search(c)
        if m:
            risks.append({"text": cap(m.group(2) if m.group(2) else c), "line": c, "found_by": ["rules"]})
    return {"title": title or "Meeting", "date": meeting_date, "attendees": attendees,
            "decisions": decisions, "actions": actions, "questions": questions, "risks": risks}


def key_words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}


def same_item(quote, item):
    """True when an AI item refers to something already in the list."""
    q, line = ai_assist.squash(quote), ai_assist.squash(item["line"])
    if q in line or line in q:
        return True
    a, b = key_words(quote), key_words(item["line"])
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= 0.6


PROMPT = """Extract from the meeting notes below: decisions made, action items, open questions, and risks or concerns.

Return JSON in exactly this shape:
{"decisions": [{"text": "...", "quote": "..."}],
 "actions": [{"task": "...", "owner": "...", "due_phrase": "...", "quote": "..."}],
 "questions": [{"text": "...", "quote": "..."}],
 "risks": [{"text": "...", "quote": "..."}]}

Rules:
- "quote" is the sentence or line of the notes the item comes from, copied word for word.
- "owner" is the person's name exactly as written in the notes, or "" if nobody was named.
- "due_phrase" is the words in the notes that say when, such as "Friday" or "19 Jan", or "". Do not turn it into a date.
- Include items even when they are not labelled, such as "I'll send it over tomorrow".
- "questions" holds only questions still unanswered when the meeting ended. Leave out a question that was answered or decided.
- Leave out anything that is not in the notes.

NOTES:
"""


def ai_merge(result, notes, replies):
    """Add verified AI findings to the rule-based result.

    An AI item is kept only if its quote is word for word in the notes.
    Owners must be attendees or appear in the notes. Due dates are worked
    out by the same code as the rule-based ones, never by the model.
    """
    first_names = {a.split()[0].lower(): a for a in result["attendees"]}
    stats = {"proposed": 0, "rejected": 0, "added": 0, "confirmed": 0, "providers": list(replies)}
    for provider, data in replies.items():
        for kind in ("decisions", "questions", "risks", "actions"):
            proposed = data.get(kind) if isinstance(data.get(kind), list) else []
            for raw in proposed:
                stats["proposed"] += 1
                text = raw.get("task" if kind == "actions" else "text") if isinstance(raw, dict) else None
                quote = raw.get("quote") if isinstance(raw, dict) else None
                if not isinstance(text, str) or not text.strip() or not ai_assist.grounded(quote, notes):
                    stats["rejected"] += 1
                    continue
                owner, due = "", None
                if kind == "actions":
                    name = raw.get("owner") if isinstance(raw.get("owner"), str) else ""
                    if name.strip():
                        first = name.split()[0].lower()
                        if first in first_names:
                            owner = first_names[first]
                        elif ai_assist.squash(name) in ai_assist.squash(notes):
                            owner = name.strip()
                    phrase = raw.get("due_phrase") if isinstance(raw.get("due_phrase"), str) else ""
                    if phrase.strip():
                        due = resolve_due("by " + phrase, result["date"])[0] or resolve_due(phrase, result["date"])[0]
                match = next((i for i in result[kind] if same_item(quote, i)), None)
                if match:
                    if provider not in match["found_by"]:
                        match["found_by"].append(provider)
                        stats["confirmed"] += 1
                    if kind == "actions":
                        match["owner"] = match["owner"] or owner
                        match["due"] = match["due"] or due
                    continue
                item = {"line": quote.strip(), "found_by": [provider]}
                if kind == "actions":
                    item.update(task=cap(text.strip().rstrip(".")), owner=owner, due=due)
                else:
                    item["text"] = cap(text.strip())
                    if item["text"][-1] not in ".?!":
                        item["text"] += "."
                result[kind].append(item)
                stats["added"] += 1
    # One sentence, one heading. If a single provider files a sentence under one heading while more
    # sources file the same sentence under another, the wider agreement wins. Actions are left alone,
    # because an action and an open question can rightly come from the same sentence.
    stats["misfiled"] = 0
    headings = ("decisions", "questions", "risks")
    for kind in headings:
        kept = []
        for item in result[kind]:
            alone = len(item["found_by"]) == 1 and item["found_by"] != ["rules"]
            better = any(len(other["found_by"]) > 1 and same_item(item["line"], other)
                         for k in headings if k != kind for other in result[k])
            if alone and better:
                stats["misfiled"] += 1
                stats["added"] -= 1
            else:
                kept.append(item)
        result[kind] = kept
    result["ai"] = stats
    return result


def tag(item, ai_used):
    """Mark items that the rules did not find."""
    if not ai_used or "rules" in item["found_by"]:
        return ""
    return f" *(found by {ai_assist.names(item['found_by'])})*"


def render(r):
    ai = r.get("ai")
    out = [f"# {r['title']}: decisions and actions", "", f"**Meeting date:** {r['date'].isoformat()}  ",
           f"**Attendees:** {', '.join(r['attendees']) or 'not recorded'}", ""]
    if ai:
        out += [f"**AI check ({ai_assist.names(ai['providers']) or 'no provider answered'}):** {ai['proposed']} items proposed, "
                f"{ai['added']} added, {ai['confirmed']} confirmed an item already found, "
                f"{ai['rejected']} rejected because the quote was not in the notes."
                + (f" {ai['misfiled']} dropped because more sources filed the same sentence under another heading."
                   if ai.get("misfiled") else ""), ""]
    out += ["## Decisions", ""]
    out += [f"{n}. {d['text']}{tag(d, ai)}" for n, d in enumerate(r["decisions"], 1)] or ["- None recorded."]
    head = "| # | Action | Owner | Due | Found by |" if ai else "| # | Action | Owner | Due |"
    out += ["", "## Action items", "", head, "|---|---|---|---|---|" if ai else "|---|---|---|---|"]
    for n, a in enumerate(r["actions"], 1):
        row = f"| {n} | {a['task']} | {a['owner'] or '**NO OWNER**'} | {when(a) or '**NO DATE**'} |"
        out.append(row + (f" {ai_assist.names(a['found_by'])} |" if ai else ""))
    gaps = [n for n, a in enumerate(r["actions"], 1) if not a["owner"] or not a["due"]]
    out += [""]
    if gaps:
        out += [f"**Follow up before sending:** action(s) {', '.join(map(str, gaps))} have no owner or no due date.", ""]
    out += ["## Open questions", ""]
    answered = " *(the AI did not list this as open: check whether it was answered in the meeting)*"
    out += [f"- {q['text']}{tag(q, ai)}{answered if ai and ai['providers'] and q['found_by'] == ['rules'] else ''}"
            for q in r["questions"]] or ["- None."]
    out += ["", "## Risks and concerns raised", ""]
    out += [f"- {x['text']}{tag(x, ai)}" for x in r["risks"]] or ["- None."]
    out += ["", "## Follow-up message", "", "```text", f"Subject: {r['title']} ({r['date'].isoformat()}): decisions and actions", "",
            "Hi all,", "", "Thanks for the time today. Summary below; reply by end of day tomorrow if anything is wrong.", ""]
    if r["decisions"]:
        out += ["Decisions:"] + [f"  {n}. {d['text']}" for n, d in enumerate(r["decisions"], 1)] + [""]
    if r["actions"]:
        out += ["Actions:"]
        for a in r["actions"]:
            out.append(f"  - {a['owner'] or 'Owner to be confirmed'}: {a['task']} ({when(a, in_brackets=True) or 'date to be confirmed'})")
        out += [""]
    still_open = [q for q in r["questions"] if not (ai and ai["providers"] and q["found_by"] == ["rules"])]
    if still_open:
        out += ["Still open:"] + [f"  - {q['text']}" for q in still_open] + [""]
    out += ["Regards", "```"]
    return "\n".join(out) + "\n"


def write_csv(r, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Meeting date", "Meeting", "Action", "Owner", "Due", "Status"])
        for a in r["actions"]:
            w.writerow([r["date"].isoformat(), r["title"], a["task"], a["owner"],
                        a["due"].isoformat() if a["due"] else "", "Open"])


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Decisions and action items from meeting notes.")
    ap.add_argument("notes_path")
    ap.add_argument("--date", type=dt.date.fromisoformat, default=None,
                    help="meeting date if the notes have no 'Date:' line (default: today)")
    ap.add_argument("-o", "--output", help="write the summary to this file")
    ap.add_argument("--csv", help="also write the action items to this CSV file")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    with open(args.notes_path, encoding="utf-8-sig") as f:
        notes = f.read()
    result = parse(notes, args.date or dt.date.today())
    if args.ai:
        ai_merge(result, notes, ai_assist.collect(args.ai, PROMPT + notes))
    summary = render(result)
    if args.csv:
        write_csv(result, args.csv)
        print(f"Wrote {args.csv}")
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(summary)
        print(f"Wrote {args.output}")
    else:
        print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
