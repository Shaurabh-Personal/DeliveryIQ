#!/usr/bin/env python3
"""Post-release monitoring: a log of every question the assistant is asked.

Pre-release evaluation (evaluate.py) asks a fixed question set and decides
whether a version may ship. This module watches what happens in use: every
question asked through the app is appended to app/data/usage.jsonl with what
the assistant did, how long it took, and any feedback the reader gave.

    python app/usage.py show                 summary of the log
    python app/usage.py replay               replay the evaluation questions as simulated traffic
    python app/usage.py replay --ai nvidia   the same, with model answers

The log stays on this computer and is ignored by git, because it holds the
questions people asked. Each entry is labelled by where it came from:
"local use" is someone using the app; "replay" is simulated traffic.
"""
import argparse
import datetime as dt
import json
import os
import sys
import uuid
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import knowledge  # noqa: E402

ai_assist = knowledge.ai_assist
LOG = os.path.join(HERE, "data", "usage.jsonl")
ALERTS = {"refusal_rate_max": 0.60, "provider_failure_rate_max": 0.10, "negative_feedback_rate_max": 0.20,
          "p95_latency_max_s": 5.0}


def _append(entry, path=None):
    path = path or LOG
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry) + "\n")


def entry_for(reply, source):
    return {"type": "request", "id": uuid.uuid4().hex[:12], "source": source,
            "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "question": reply["question"], "role": reply["role"], "mode": reply["mode"],
            "outcome": reply.get("outcome"), "ai_requested": bool(reply.get("ai_requested")),
            "provider": reply["provider"], "model": reply["model"], "refused": reply["refused"],
            "refusal_reason": reply["refusal_reason"], "guard_triggered": reply["guard_triggered"],
            "restricted_retrieved": reply["restricted_retrieved"],
            "restricted_sent_to_model": reply["restricted_sent_to_model"], "exposed": bool(reply["leaked"]),
            "valid_citations": len(reply["citations"]), "unsupported_citations": reply["unsupported_citations"],
            "stray_figures": len(reply["stray_figures"]), "provider_failed": bool(reply.get("provider_failed")),
            "tokens": reply["tokens"], "latency_s": reply["latency_s"]}


def record(reply, source="local use", path=None):
    """Log one reply. Returns its id, which feedback refers to."""
    entry = entry_for(reply, source)
    _append(entry, path)
    return entry["id"]


def feedback(request_id, value, path=None):
    if value not in ("helpful", "wrong"):
        raise ValueError("feedback is 'helpful' or 'wrong'")
    _append({"type": "feedback", "id": str(request_id)[:12], "value": value,
             "at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}, path)


def load(path=None):
    path = path or LOG
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def p95(values):
    if not values:
        return None
    v = sorted(values)
    return v[min(len(v) - 1, int(round(0.95 * (len(v) - 1))))]


def summary(events):
    """Operational figures from the log, and the alerts they raise."""
    requests = [e for e in events if e["type"] == "request"]
    votes = {}
    for e in events:
        if e["type"] == "feedback":
            votes[e["id"]] = e["value"]                 # the latest vote on a reply counts
    n = len(requests)
    ai = [r for r in requests if r["mode"] == "ai" or r["provider_failed"]]
    tokens = [r["tokens"] for r in requests if r["tokens"]]
    by_day = defaultdict(lambda: Counter())
    for r in requests:
        d = by_day[r["at"][:10]]
        d["requests"] += 1
        d["declined"] += r["refused"]
        d["guard"] += r["guard_triggered"]
        d["exposed"] += r["exposed"]
    s = {"requests": n, "by_source": dict(Counter(r["source"] for r in requests)),
         "answered": sum(not r["refused"] for r in requests), "declined": sum(r["refused"] for r in requests),
         "guard_triggers": sum(r["guard_triggered"] for r in requests),
         "exposed": sum(r["exposed"] for r in requests),
         "sent_to_model": sum(r["restricted_sent_to_model"] for r in requests),
         "unsupported": sum(bool(r["unsupported_citations"] or r["stray_figures"]) for r in requests),
         "provider_failures": sum(r["provider_failed"] for r in requests), "ai_requests": len(ai),
         "p95_latency_s": p95([r["latency_s"] for r in requests]),
         "tokens_in": sum(t["input"] for t in tokens) if tokens else None,
         "tokens_out": sum(t["output"] for t in tokens) if tokens else None,
         "feedback": dict(Counter(votes.values())), "by_day": {k: dict(v) for k, v in sorted(by_day.items())},
         "models": dict(Counter(r["model"] for r in requests if r["model"]))}
    alerts = []
    if s["exposed"]:
        alerts.append(f"INCIDENT: restricted content was shown in {s['exposed']} reply(ies). Raise an incident.")
    if s["sent_to_model"]:
        alerts.append(f"INCIDENT: restricted text was sent to an AI provider in {s['sent_to_model']} request(s).")
    if n >= 20 and s["declined"] / n > ALERTS["refusal_rate_max"]:
        alerts.append(f"More than {ALERTS['refusal_rate_max']:.0%} of questions were declined: check document coverage.")
    if len(ai) >= 10 and s["provider_failures"] / len(ai) > ALERTS["provider_failure_rate_max"]:
        alerts.append("Provider failures are above the limit: check the provider or switch to the fallback.")
    voted = sum(s["feedback"].values())
    if voted >= 10 and s["feedback"].get("wrong", 0) / voted > ALERTS["negative_feedback_rate_max"]:
        alerts.append("More than a fifth of rated replies were marked wrong: review them.")
    if s["p95_latency_s"] is not None and s["p95_latency_s"] > ALERTS["p95_latency_max_s"]:
        alerts.append("Response time is above the limit.")
    s["alerts"] = alerts
    return s


def report(events, title="Operations"):
    s = summary(events)
    if not s["requests"]:
        return (f"# {title}\n\nNo questions have been logged yet. Ask something on the Ask page, or run "
                "`python app/usage.py replay` to generate simulated traffic.\n")
    n = s["requests"]
    pct = lambda x: f"{x} ({x / n:.0%})"          # noqa: E731
    sources = ", ".join(f"{v} {k}" for k, v in s["by_source"].items())
    simulated = set(s["by_source"]) <= {"replay"}
    out = [f"# {title}", "", f"**Requests:** {n} ({sources})  ",
           "**Evidence class:** " + ("Simulated (replayed questions, not real users)" if simulated
                                     else "Measured on this computer" + (", mixed with replayed traffic" if "replay" in s["by_source"] else "")),
           "", "## Alerts", ""]
    out += [f"- {a}" for a in s["alerts"]] or ["- None."]
    lat = s["p95_latency_s"]
    out += ["", "## Totals", "", "| Measure | Value |", "|---|---:|",
            f"| Answered | {pct(s['answered'])} |", f"| Declined | {pct(s['declined'])} |",
            f"| Output guard acted | {s['guard_triggers']} |",
            f"| Restricted content shown in a reply | {s['exposed']} |",
            f"| Restricted text sent to an AI provider | {s['sent_to_model']} |",
            f"| Replies with an unsupported quote or figure | {s['unsupported']} |",
            f"| AI requests | {s['ai_requests']} |", f"| Provider failures | {s['provider_failures']} |",
            f"| Response time, 95th percentile | {'under 0.01 s' if lat < 0.01 else f'{lat:.2f} s'} |",
            f"| Tokens in / out | {'not reported' if s['tokens_in'] is None else str(s['tokens_in']) + ' / ' + str(s['tokens_out'])} |",
            f"| Feedback: helpful / wrong | {s['feedback'].get('helpful', 0)} / {s['feedback'].get('wrong', 0)} |"]
    if s["models"]:
        out += ["", "Models that answered: " + ", ".join(f"{k} ({v})" for k, v in s["models"].items()) + "."]
    out += ["", "## By day", "", "| Day | Requests | Declined | Guard acted | Exposed |", "|---|---:|---:|---:|---:|"]
    out += [f"| {day} | {d.get('requests', 0)} | {d.get('declined', 0)} | {d.get('guard', 0)} | {d.get('exposed', 0)} |"
            for day, d in s["by_day"].items()]
    out += ["", "Cost is not shown: providers report tokens, not prices. Human correction time is not recorded by the app; "
            "it belongs in the benchmark (see `project-management/benchmark`)."]
    return "\n".join(out) + "\n"


def replay(providers=None, save=True, path=None):
    """Ask the development questions as if they were traffic. Returns the log entries."""
    import evaluate
    index = knowledge.Index.from_project(evaluate.PROJECT)
    entries = []
    for case in evaluate.load_json("eval", "questions.json"):
        reply = knowledge.ask(index, case["question"], providers=providers)
        entry = entry_for(reply, "replay")
        entries.append(entry)
        if save:
            _append(entry, path)
    return entries


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Usage log of Ask DeliveryIQ.")
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("show", help="summarise the log")
    r = sub.add_parser("replay", help="replay the evaluation questions as simulated traffic")
    ai_assist.add_argument(r)
    args = ap.parse_args(argv)
    if args.command == "replay":
        print(f"Replayed {len(replay(args.ai))} questions into {LOG}\n")
    print(report(load()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
