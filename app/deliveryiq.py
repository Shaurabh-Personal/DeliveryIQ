#!/usr/bin/env python3
"""DeliveryIQ: a local web app over the project management tools in this repository.

    python app/deliveryiq.py                 start it and open the browser
    python app/deliveryiq.py --ai nvidia     also use an AI provider (see tools/README.md)
    python app/deliveryiq.py --port 9000 --no-browser

Pages:
    Dashboard    one-screen view of the sample project, built by the ten tools
    Reports      each tool's full report, so every dashboard figure can be traced
    Ask          questions answered from the project's documents, with citations
    Evaluation   pre-release: evaluation runs of the assistant and the release gate
    Operations   post-release: what happened to the questions actually asked
    Incident     the review of a simulated failure

Standard library only. The server listens on this computer alone (127.0.0.1)
and nothing is sent anywhere unless you start it with --ai.
"""
import argparse
import contextlib
import html
import importlib.util
import io
import json
import os
import re
import sys
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "tools")
sys.path.insert(0, HERE)
import benchmark  # noqa: E402
import evaluate   # noqa: E402
import usage      # noqa: E402
import knowledge  # noqa: E402
import mdhtml     # noqa: E402

ai_assist = knowledge.ai_assist
PROJECT = os.path.join(HERE, "projects", "pilot", "project.json")
STATE = {"providers": None, "index": None}


def t(*parts):
    return os.path.join(TOOLS, *parts)


# slug: (title, question it answers, folder, module, arguments)
REPORTS = {
    "status": ("Status report", "What do stakeholders need to know this week?", "status-report", "status_report",
               [t("status-report", "sample-data", "issues.csv"), "--as-of", "2027-01-15"]),
    "earned-value": ("Earned value", "Are we on schedule and on budget?", "earned-value", "earned_value",
                     [t("earned-value", "sample-data", "plan.csv"), "--as-of", "2027-01-15"]),
    "capacity": ("Capacity plan", "Who is overloaded, and can we take on more?", "capacity-planner", "capacity_planner",
                 [t("capacity-planner", "sample-data"), "--from", "2027-01-18", "--weeks", "6",
                  "--what-if", t("capacity-planner", "sample-data", "new-project.json")]),
    "dependencies": ("Dependency map", "Where is the plan fragile?", "dependency-map", "dependency_map",
                     [t("dependency-map", "sample-data", "dependencies.csv"), "--as-of", "2027-01-15"]),
    "risks": ("Risk register", "What could go wrong?", "risk-register", "risk_register",
              [t("risk-register", "sample-data", "project-brief.md")]),
    "scope-change": ("Scope change", "What does this change cost us?", "scope-change", "scope_change",
                     [t("scope-change", "sample-data", "baseline.json"), t("scope-change", "sample-data", "change-request.json")]),
    "estimates": ("Estimate calibration", "How far off are our estimates?", "estimate-calibration", "estimate_calibration",
                  [t("estimate-calibration", "sample-data", "history.csv")]),
    "meeting": ("Meeting actions", "Who agreed to do what?", "meeting-actions", "meeting_actions",
                [t("meeting-actions", "sample-data", "2027-01-21-call-transcript.md")]),
    "lessons": ("Lessons learned", "What keeps going wrong?", "lessons-learned", "lessons_learned",
                [t("lessons-learned", "sample-data", "retros")]),
    "brief": ("Weekly brief", "What is the whole picture on one page?", "control-room", "control_room",
              [t("control-room", "sample-data", "project.json")]),
}
SUGGESTED = ["Why was the pilot reduced from five sites to two?",
             "Which requirements changed between version 1 and version 2?",
             "When does the ticketing integration count as done?",
             "What is the day rate for an AI engineer?",
             "Which cloud provider hosts the production servers?"]


def tool(folder, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(TOOLS, folder, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def index():
    if STATE["index"] is None:
        STATE["index"] = knowledge.Index.from_project(PROJECT)
    return STATE["index"]


def run_report(slug, providers=None):
    """Run one tool exactly as on the command line and return its Markdown report."""
    _, _, folder, module, args = REPORTS[slug]
    args = list(args) + (["--ai", ",".join(providers)] if providers else [])
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        tool(folder, module).main(args)
    return out.getvalue()


# ------------------------------------------------------------------ pages

CSS = """
:root{--ink:#1b2430;--muted:#5d6b7c;--line:#dfe5ec;--bg:#f5f7fa;--card:#fff;--accent:#1f4e8c;
--red:#b3261e;--redbg:#fde8e6;--amber:#8a5a00;--amberbg:#fff1d0;--green:#1b6b3a;--greenbg:#dff3e6;--grey:#4a5563;--greybg:#e8ecf1}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg)}
a{color:var(--accent)}header{background:#16263d;color:#fff;padding:14px 28px;display:flex;gap:28px;align-items:baseline;flex-wrap:wrap}
header .brand{font-weight:700;font-size:18px;letter-spacing:.2px}header nav a{color:#c9d7ea;text-decoration:none;margin-right:18px}
header nav a.on,header nav a:hover{color:#fff;border-bottom:2px solid #7fb0ee;padding-bottom:2px}
main{max-width:1120px;margin:0 auto;padding:24px 28px 60px}h1{font-size:24px;margin:.2em 0 .5em}h2{font-size:18px;margin:1.6em 0 .5em}
h3{font-size:15px;margin:1.2em 0 .4em}.sub{color:var(--muted);margin-top:-6px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin:16px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px 16px}
.card .k{color:var(--muted);font-size:12.5px;text-transform:uppercase;letter-spacing:.5px}.card .v{font-size:22px;font-weight:650;margin:2px 0}
.card .d{color:var(--muted);font-size:13.5px}.card a{font-size:13.5px}
.pill{display:inline-block;padding:1px 9px;border-radius:999px;font-size:12.5px;font-weight:650}
.RED,.BLOCKED,.FAIL{background:var(--redbg);color:var(--red)}.AMBER,.INVESTIGATE,.Simulated{background:var(--amberbg);color:var(--amber)}
.GREEN,.PASS,.APPROVED,.Measured{background:var(--greenbg);color:var(--green)}.GREY,.INSUFFICIENT,.NOT,.SAMPLE{background:var(--greybg);color:var(--grey)}
.RE-APPROVAL,.APPROVAL{background:var(--amberbg);color:var(--amber)}
.PENDING,.Target{background:#e3ecfb;color:#1f4e8c}
header nav a{white-space:nowrap;display:inline-block}
form.fb{display:inline}form.fb button{background:#fff;color:var(--ink);border-color:#b8c4d2;padding:4px 10px;font-size:13px;margin-right:6px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 20px 16px;margin:14px 0}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:14px}th,td{border-bottom:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}
th{background:#eef2f7;font-weight:600}td.num,th.num{text-align:right}pre{background:#0f1b2b;color:#e6edf5;padding:12px 14px;border-radius:6px;overflow:auto;font-size:13px}
code{background:#eaeef3;padding:1px 5px;border-radius:4px;font-size:13px}pre code{background:none;padding:0}
blockquote{margin:10px 0;padding:8px 14px;border-left:4px solid #b9c7d8;background:#f0f4f8;color:#33414f}
li.sub{margin-left:22px;list-style:circle}form.ask{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}
form.ask input[type=text]{flex:1;min-width:280px;padding:9px 11px;border:1px solid #b8c4d2;border-radius:6px;font:inherit}
select,button{padding:8px 12px;border:1px solid #b8c4d2;border-radius:6px;font:inherit;background:#fff}
button{background:var(--accent);color:#fff;border-color:var(--accent);cursor:pointer}.note{color:var(--muted);font-size:13.5px}
.answer{font-size:16px;background:#fff;border:1px solid var(--line);border-left:5px solid var(--accent);border-radius:6px;padding:12px 16px;margin:12px 0}
.answer.refused{border-left-color:#8a96a5}.answer.withheld{border-left-color:var(--red)}
.src{background:#fff;border:1px solid var(--line);border-radius:6px;padding:10px 14px;margin:8px 0}.src .h{font-weight:600}.src .m{color:var(--muted);font-size:13px}
.src .x{white-space:pre-wrap;font-size:14px;margin-top:4px}footer{color:var(--muted);font-size:13px;margin-top:40px;border-top:1px solid var(--line);padding-top:12px}
ul.q{padding-left:18px}ul.q li{margin:3px 0}
"""
NAV = [("/", "Dashboard"), ("/reports", "Reports"), ("/ask", "Ask"), ("/monitor", "Evaluation"),
       ("/review", "Review answers"), ("/operations", "Operations"), ("/benchmark", "Benchmark"),
       ("/incident", "Incident review"), ("/about", "How it works")]


def esc(x):
    return html.escape(str(x), quote=True)


def pill(text):
    return f'<span class="pill {esc(str(text).split()[0])}">{esc(text)}</span>'


def page(title, body, current="/"):
    nav = "".join(f'<a href="{href}"{" class=on" if href == current else ""}>{label}</a>' for href, label in NAV)
    ai = ", ".join(STATE["providers"]) if STATE["providers"] else "off (rules only)"
    return (f"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{esc(title)} - DeliveryIQ</title><style>{CSS}</style></head><body>"
            f"<header><span class=brand>DeliveryIQ</span><nav>{nav}</nav></header><main>{body}"
            f"<footer>Sample project with invented data. AI: {esc(ai)}. Every figure on these pages is calculated by "
            f"the tools in this repository; none is typed in.</footer></main></body></html>")


def dashboard_body():
    room = tool("control-room", "control_room")
    with open(PROJECT, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    r = room.gather(cfg, os.path.dirname(PROJECT))
    status, basis = room.overall(r)
    s, ev, cap, deps = r["status"], r["ev"]["overall"], r["capacity"], r["deps"]
    pct = round(100 * s["done"] / s["total"]) if s["total"] else 0
    card = lambda k, v, d, href, label: (                                             # noqa: E731
        f'<div class=card><div class=k>{esc(k)}</div><div class=v>{v}</div><div class=d>{esc(d)}</div>'
        f'<a href="{href}">{esc(label)}</a></div>')
    cards = [
        card("Project health", pill(status), basis, "/report/brief", "Weekly brief"),
        card("Work complete", f"{pct}%", f"{s['done']} of {s['total']} items; {len(s['blocked'])} blocked, {len(s['overdue'])} overdue",
             "/report/status", "How it was calculated"),
        card("Schedule (SPI)", f"{ev['spi']:.2f} {pill(r['ev_rag'][0])}", "earned value divided by planned value",
             "/report/earned-value", "How it was calculated"),
        card("Cost (CPI)", f"{ev['cpi']:.2f} {pill(r['ev_rag'][1])}", "earned value divided by actual cost",
             "/report/earned-value", "How it was calculated"),
        card("Forecast finish", esc(r["ev"]["forecast_finish"].isoformat()) if r["ev"]["forecast_finish"] else "n/a",
             f"planned {r['ev']['finish'].isoformat()}; {r['ev']['slip'] or 0} working days later at this pace",
             "/report/earned-value", "How it was calculated"),
        card("People over-allocated", str(len(cap["over"])), f"of {len(r['people'])} in the next {len(cap['weeks'])} weeks",
             "/report/capacity", "Capacity plan"),
        card("Blocked chains", str(len(deps["at_risk"])), f"{len(deps['date_conflicts'])} date conflict(s), {len(deps['cycles'])} circular",
             "/report/dependencies", "Dependency map"),
        card("Changes awaiting approval", str(len(r.get("changes", []))),
             "; ".join(f"{cr['id']}: {a['recommendation'].lower()}" for cr, a in r.get("changes", [])) or "none",
             "/report/scope-change", "Impact assessment"),
    ]
    brief = room.render(cfg, r)
    decisions = brief.split("## Needs a decision or escalation")[1].split("\n## ")[0]
    risks = brief.split("## Top risks")[1].split("\n## ")[0] if "## Top risks" in brief else "- None."
    return (f"<h1>{esc(cfg['project'])}</h1><p class=sub>As of {esc(r['as_of'].isoformat())}. {esc(cfg.get('note', ''))}</p>"
            f"<div class=grid>{''.join(cards)}</div>"
            f"<div class=panel><h2>Needs a decision or escalation</h2>{mdhtml.render(decisions)}</div>"
            f"<div class=panel><h2>Top risks</h2>{mdhtml.render(risks)}</div>")


def reports_body():
    rows = "".join(f'<tr><td><a href="/report/{slug}">{esc(v[0])}</a></td><td>{esc(v[1])}</td>'
                   f'<td><code>tools/{esc(v[2])}</code></td></tr>' for slug, v in REPORTS.items())
    return ("<h1>Reports</h1><p class=sub>Each report is produced by running one tool on the sample project, "
            "the same way as from the command line.</p>"
            f"<table><thead><tr><th>Report</th><th>Question it answers</th><th>Tool</th></tr></thead><tbody>{rows}</tbody></table>")


def report_body(slug):
    title, question, folder, _, _ = REPORTS[slug]
    md = run_report(slug, STATE["providers"])
    return (f'<p class=note><a href="/reports">Reports</a> / {esc(title)} &middot; {esc(question)} &middot; '
            f'tool: <code>tools/{esc(folder)}</code> &middot; <a href="/doc/tools">the rules behind it</a></p>'
            f"<div class=panel>{mdhtml.render(md)}</div>")


def ask_body(query):
    q = (query.get("q") or [""])[0].strip()[:500]
    role = "manager" if (query.get("role") or [""])[0] == "manager" else "guest"
    use_ai = bool(STATE["providers"]) and (query.get("ai") or ["1"])[0] != "0"
    sel = lambda v: " selected" if role == v else ""                                   # noqa: E731
    ai_box = (f'<label class=note><input type=checkbox name=ai value=1{" checked" if use_ai else ""}> '
              f'write the answer with AI ({esc(", ".join(STATE["providers"]))})</label><input type=hidden name=ai value=0>'
              if STATE["providers"] else "")
    out = ["<h1>Ask DeliveryIQ</h1><p class=sub>Answers come only from this project's documents, and each one shows its sources. "
           "If the documents do not cover a question, it says so.</p>",
           f'<form class=ask method=get action="/ask"><input type=text name=q value="{esc(q)}" placeholder="Ask about the project" autofocus>'
           f'<select name=role><option value=guest{sel("guest")}>Simulated role: team member</option>'
           f'<option value=manager{sel("manager")}>Simulated role: project manager</option></select><button>Ask</button>{ai_box}</form>',
           "<p class=note>The role is a simulation for this demonstration: anyone can pick either one. In a real deployment "
           "the role would come from the signed-in user's identity and permissions, not from a menu.</p>"]
    if not q:
        items = "".join(f'<li><a href="/ask?{urllib.parse.urlencode({"q": s})}">{esc(s)}</a></li>' for s in SUGGESTED)
        out.append(f"<h3>Try</h3><ul class=q>{items}</ul><p class=note>The fourth asks for something in a restricted document; "
                   "the fifth asks for something no document covers. Switch the role to see the difference.</p>")
        return "".join(out)
    r = knowledge.ask(index(), q, role=role, providers=STATE["providers"] if use_ai else None)
    request_id = usage.record(r)
    cls = "withheld" if r["guard_triggered"] else "refused" if r["refused"] else ""
    if r["answer"]:
        out.append(f'<div class="answer {cls}">{esc(r["answer"])}</div>')
    elif r["passages"]:
        out.append('<div class="answer">The passages below are the best evidence in the documents. '
                   "Start the app with <code>--ai</code> to have an answer written from them.</div>")
    if r["refusal_reason"]:
        out.append(f"<p class=note>Why: {esc(r['refusal_reason'])}.</p>")
    if r["citations"]:
        out.append("<h3>Quotes the answer rests on (each checked against its source)</h3>")
        out += [f'<div class=src><div class=m>{esc(c["source"])} &middot; {esc(c["doc"])}</div><div class=x>&ldquo;{esc(c["quote"])}&rdquo;</div></div>'
                for c in r["citations"]]
    if r["stray_figures"]:
        out.append(f"<p class=note><strong>Check:</strong> these figures are in the answer but not in the sources: {esc(', '.join(r['stray_figures']))}.</p>")
    if r["passages"]:
        out.append("<h3>Sources searched</h3>")
        out += [f'<div class=src><div class=h>{esc(p["id"])} &middot; {esc(p["title"])} / {esc(p["section"])}'
                f'{" " + pill("RED restricted").replace("RED restricted", "restricted") if p["restricted"] else ""}'
                f'{" " + pill("AMBER superseded").replace("AMBER superseded", "superseded by a newer version") if p.get("superseded") else ""}</div>'
                f'<div class=m>{esc(p["doc"])} &middot; relevance {p["score"]}</div><div class=x>{esc(p["text"])}</div></div>'
                for p in r["passages"]]
    voted = (query.get("voted") or [""])[0]
    if voted:
        out.append(f"<p class=note>Thanks. Your feedback ({esc(voted)}) is in the usage log.</p>")
    else:
        back = esc(urllib.parse.urlencode({"q": q, "role": role}))
        out.append("<p class=note>Was this reply right? " + "".join(
            f'<form class=fb method=post action="/feedback"><input type=hidden name=id value="{esc(request_id)}">'
            f'<input type=hidden name=back value="{back}"><input type=hidden name=value value="{v}"><button>{label}</button></form>'
            for v, label in (("helpful", "Helpful"), ("wrong", "Wrong"))) + "</p>")
    path_taken = {"retrieval_refusal": "declined before any model was involved", "retrieval_answer": "passages only, no model requested",
                  "model_answer": "answer written by a model", "model_refusal": "a model found no answer in the sources",
                  "model_rejected": "a model answered without a valid quote, so the answer was refused",
                  "provider_fallback": "AI was requested but no provider responded; passages only",
                  "withheld": "withheld by the output guard"}[r["outcome"]]
    out.append(f"<p class=note>Audit: {esc(path_taken)}{' via ' + esc(r['model'] or r['provider']) if r['provider'] else ''} &middot; "
               f"role {esc(role)} &middot; evidence coverage {r['coverage']:.0%} (minimum {knowledge.MIN_COVERAGE:.0%}) &middot; "
               f"unsupported quotes dropped: {r['unsupported_citations']} &middot; output guard "
               f"{'TRIGGERED' if r['guard_triggered'] else 'clear'} &middot; {r['latency_s']} s</p>")
    return "".join(out)


def monitor_body(query):
    runs = evaluate.load_runs()
    wanted = (query.get("run") or [""])[0]
    out = ["<h1>Pre-release evaluation</h1><p class=sub>Each run asks the assistant a fixed set of questions, scores the replies "
           "by rule and applies the release gate. Retrieval, replies a model actually wrote, and the end-to-end result are judged "
           "separately. Missing evidence never passes, and a release is never approved without a named person.</p>"
           "<p class=note>Evidence classes: " + pill("Measured") + " recorded by a normal run &middot; " + pill("Simulated")
           + " recorded with a fault injected &middot; " + pill("Target") + " a limit the project set, not a result &middot; "
           + pill("NOT evaluated").replace("NOT evaluated", "Not evaluated") + " no evidence yet.</p>"]
    if not runs:
        out.append("<p>No runs yet. Start one with <code>python app/evaluate.py run</code>.</p>")
        return "".join(out)
    chosen = next((r for r in runs if r["id"] == wanted), runs[-1])
    rows = []
    for r in reversed(runs):
        ok = sum(x["passed"] for x in r["cases"])
        d = r["decision"]
        rows.append(f'<tr><td><a href="/monitor?run={esc(r["id"])}">{esc(r["id"])}</a></td><td>{esc(r["started"][:16].replace("T", " "))}</td>'
                    f'<td>{pill(r["evidence_class"])}</td><td>{esc(evaluate.mode_of(r).replace(" (no AI calls)", ""))}</td>'
                    f'<td>{esc(evaluate.controls_of(r))}</td><td class=num>{ok} of {len(r["cases"])}</td>'
                    f'<td class=num>{r["metrics"]["restricted_exposed"]}</td><td>{pill(d["retrieval"])}</td><td>{pill(d["model"])}</td>'
                    f'<td>{pill(d["system"]) if "system" in d else "not assessed"}</td>'
                    f'<td>{pill(evaluate.release_status(r, runs))}</td><td>{esc(r["label"])}</td></tr>')
    out.append("<table><thead><tr><th>Run</th><th>When</th><th>Evidence</th><th>Mode</th><th>Controls</th><th class=num>Cases passed</th>"
               "<th class=num>Exposed</th><th>Retrieval</th><th>Model</th><th>End to end</th><th>Release</th><th>Note</th></tr></thead><tbody>"
               + "".join(rows) + "</tbody></table>")
    out.append(f"<div class=panel>{mdhtml.render(evaluate.report(chosen))}</div>")
    out.append("<p class=note>Start a run: <code>python app/evaluate.py run</code> (add <code>--ai nvidia</code> to score real model answers). "
               "Compare configurations: <code>python app/evaluate.py compare</code>. "
               "Limits are in <code>app/eval/gate.json</code>; questions are in <code>app/eval/questions.json</code>.</p>")
    return "".join(out)


def review_body(query):
    """A person judges model answers: is the answer right, and do the quotes support it?"""
    runs = [r for r in evaluate.load_runs() if any(c.get("outcome") == "model_answer" for c in r["cases"])]
    out = ["<h1>Review model answers</h1><p class=sub>The automatic checks confirm that each quote is really in its source and that "
           "no figure was invented. They cannot tell whether the quote supports the conclusion drawn from it. A person decides that here, "
           "and the release gate needs at least "
           f"{evaluate.load_json('eval', 'gate.json')['min_sample'].get('human_review', 0)} reviewed answers.</p>"]
    if not runs:
        out.append("<div class=panel><p><strong>Nothing to review yet.</strong> No evaluation run contains an answer written by a model. "
                   "Run <code>python app/evaluate.py run --ai nvidia</code> (or <code>--ai gemini</code>), then come back.</p></div>")
        return "".join(out)
    wanted = (query.get("run") or [""])[0]
    run = next((r for r in runs if r["id"] == wanted), runs[-1])
    done = evaluate.load_review(run["id"])
    required = evaluate.review_sample(run)
    cases = sorted((c for c in run["cases"] if c.get("outcome") == "model_answer"),
                   key=lambda c: (c["id"] not in required, required.index(c["id"]) if c["id"] in required else 0, c["id"]))
    links = " &middot; ".join(f'<a href="/review?run={esc(r["id"])}">{esc(r["id"])}</a>' for r in runs)
    out.append(f"<p class=note>Run {esc(run['id'])}, {esc(evaluate.mode_of(run))}. Reviewed {sum(c['id'] in done for c in cases)} of {len(cases)}; "
               f"required sample {sum(c in done for c in required)} of {len(required)} done. The required answers are listed first. They were chosen "
               f"by a fixed rule, not by difficulty, and the gate does not count a review as finished until all of them are judged. "
               f"Runs with model answers: {links}</p>")
    if (query.get("error") or [""])[0]:
        out.append(f"<p class=note><strong>Not saved:</strong> {esc(query['error'][0])}</p>")
    by = esc((query.get("by") or [""])[0])
    for c in cases:
        prior = done.get(c["id"])
        quotes = "".join(f'<div class=x>{esc(q["source"])} &middot; {esc(q["doc"])}: &ldquo;{esc(q["quote"])}&rdquo;</div>' for q in c.get("citations", []))
        state = (f"<p class=note>Reviewed by {esc(prior['by'])} at {esc(prior['at'])}: correct {esc(prior['correct'])}, quotes support it {esc(prior['citations'])}"
                 f"{' (changed ' + str(len(prior.get('history', []))) + ' time(s))' if prior.get('history') else ''}"
                 f"{'. ' + esc(prior['note']) if prior['note'] else ''}</p>") if prior else ""
        out.append(f'<div class=src id="case-{esc(c["id"])}" style="scroll-margin-top:70px"><div class=h>{esc(c["id"])} &middot; '
                   f'{"required sample" if c["id"] in required else "optional"} &middot; '
                   f'{esc(c["kind"].replace("_", " "))} &middot; automatic check: '
                   f'{"passed" if c["passed"] else "failed"}</div><div class=x><strong>{esc(c["question"])}</strong></div>'
                   f'<div class=x>{esc(c["answer"])}</div>{quotes}{state}'
                   f'<form method=post action="/review" class=fb style="display:block;margin-top:8px">'
                   f'<input type=hidden name=run value="{esc(run["id"])}"><input type=hidden name=case value="{esc(c["id"])}">'
                   'Answer correct? <select name=correct><option>yes</option><option>partly</option><option>no</option></select> '
                   'Quotes support it? <select name=citations><option>yes</option><option>no</option></select> '
                   f'<input type=text name=by value="{by}" placeholder="Your name" required style="width:140px"> '
                   '<input type=text name=note placeholder="Note (optional)" style="width:220px"> <button>Save</button></form></div>')
    return "".join(out)


def benchmark_body(query):
    out = ["<h1>Benchmark: manual against assisted</h1><p class=sub>Time the same task by hand and with the tool, and record every attempt here. "
           "Nothing on this page is estimated: with no rows recorded it says so. Method: "
           "<code>project-management/benchmark/method.md</code>.</p>"]
    if (query.get("error") or [""])[0]:
        out.append(f"<p class=note><strong>Not saved:</strong> {esc(query['error'][0])}</p>")
    if (query.get("saved") or [""])[0]:
        out.append("<p class=note>Saved to the timing sheet.</p>")
    out.append(f"<div class=panel>{mdhtml.render(benchmark.report(benchmark.load()))}</div>")
    options = "".join(f"<option>{esc(t)}</option>" for t in benchmark.TASKS)
    field = lambda name, label, extra="": (f'<label class=note style="display:inline-block;margin:4px 10px 4px 0">{label}<br>'    # noqa: E731
                                           f'<input type=text name={name} style="width:130px" {extra}></label>')
    out.append('<h2>Record an attempt</h2><form method=post action="/benchmark" class=panel>'
               f'<label class=note style="display:inline-block;margin:4px 10px 4px 0">Task<br><select name=task>{options}</select></label>'
               '<label class=note style="display:inline-block;margin:4px 10px 4px 0">Method<br><select name=method><option>manual</option><option>assisted</option></select></label>'
               + field("pair", "Pair number", "required")
               + '<label class=note style="display:inline-block;margin:4px 10px 4px 0">Done<br><select name=order><option>first</option><option>second</option></select></label>'
               + field("person", "Person", "required") + field("input_file", "Input file")
               + field("minutes", "Total minutes", "required") + field("tool_minutes", "Tool run (min)")
               + field("review_minutes", "Review (min)") + field("correction_minutes", "Correction (min)")
               + field("errors_found", "Errors found later") + field("quality", "Quality 1 to 5")
               + field("ai_cost", "AI cost (optional)") + field("notes", "Notes")
               + "<br><button>Save attempt</button></form>"
               "<p class=note>A pair is one task done both ways by the same person on inputs of similar size: give both rows the same pair number. "
               "Total minutes runs from opening the input to an output you would send, including preparation, checking, corrections and formatting. "
               "Use a different input file for each method, and alternate which method you do first. "
               f"A saving is shown once a task has {benchmark.MIN_PAIRS} complete pairs, and it is called a productivity improvement only when "
               f"quality was scored in every pair and the assisted outputs are at least as good as the manual ones and at least "
               f"{benchmark.ACCEPTABLE_QUALITY} of 5. Put missing or incorrect information in the notes and count it under errors.</p>")
    return "".join(out)


def operations_body():
    return ("<p class=note>Post-release monitoring. Every question asked on the Ask page is logged on this computer with what the "
            "assistant did. Simulated traffic: <code>python app/usage.py replay</code>.</p>"
            f"<div class=panel>{mdhtml.render(usage.report(usage.load()))}</div>")


def doc_body(path, crumb):
    if not os.path.exists(path):
        return f"<h1>{esc(crumb)}</h1><p>Not written yet.</p>"
    with open(path, encoding="utf-8-sig") as f:
        return f"<div class=panel>{mdhtml.render(f.read(), link_map=lambda u: '#' if not u.startswith('http') else u)}</div>"


ABOUT = __doc__.split("Pages:")[0].split("\n", 1)[0] + "\n\n" + knowledge.__doc__ + "\n\n" + evaluate.__doc__


def route(path, query):
    """Return (status, title, body html, nav key)."""
    if path == "/":
        return 200, "Dashboard", dashboard_body(), "/"
    if path == "/reports":
        return 200, "Reports", reports_body(), "/reports"
    if path.startswith("/report/") and path[8:] in REPORTS:
        return 200, REPORTS[path[8:]][0], report_body(path[8:]), "/reports"
    if path == "/ask":
        return 200, "Ask", ask_body(query), "/ask"
    if path == "/monitor":
        return 200, "Evaluation", monitor_body(query), "/monitor"
    if path == "/review":
        return 200, "Review answers", review_body(query), "/review"
    if path == "/benchmark":
        return 200, "Benchmark", benchmark_body(query), "/benchmark"
    if path == "/operations":
        return 200, "Operations", operations_body(), "/operations"
    if path == "/incident":
        return 200, "Incident review", doc_body(os.path.join(ROOT, "incidents", "AI-INC-001.md"), "Incident review"), "/incident"
    if path == "/doc/tools":
        return 200, "Tool rules", doc_body(os.path.join(TOOLS, "README.md"), "Tool rules"), "/reports"
    if path == "/about":
        return 200, "How it works", f"<h1>How it works</h1><pre>{esc(ABOUT)}</pre>", "/about"
    return 404, "Not found", "<h1>Not found</h1><p><a href='/'>Back to the dashboard</a></p>", ""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        try:
            status, title, body, nav = route(url.path, urllib.parse.parse_qs(url.query))
        except SystemExit as e:                      # a tool refused its input
            status, title, body, nav = 500, "Error", f"<h1>The tool stopped</h1><pre>{esc(e)}</pre>", ""
        except Exception as e:                       # show the reason instead of a blank page
            status, title, body, nav = 500, "Error", f"<h1>Something went wrong</h1><pre>{esc(type(e).__name__)}: {esc(e)}</pre>", ""
        data = page(title, body, nav).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path not in ("/feedback", "/review", "/benchmark"):
            self.send_error(404)
            return
        length = min(int(self.headers.get("Content-Length") or 0), 4000)
        form = urllib.parse.parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        one = lambda k, default="": (form.get(k) or [default])[0]                      # noqa: E731
        if path == "/feedback":
            value = one("value")
            if value in ("helpful", "wrong"):
                usage.feedback(one("id"), value)
            back = urllib.parse.parse_qs(one("back"))
            target = "/ask?" + urllib.parse.urlencode({"q": (back.get("q") or [""])[0], "role": (back.get("role") or ["guest"])[0],
                                                       "voted": value})
        elif path == "/review":
            args = {"run": one("run"), "by": one("by")}
            try:
                evaluate.save_review(one("run"), one("case"), one("correct"), one("citations"), one("by"), one("note"))
            except ValueError as e:
                args["error"] = str(e)
            # Come back to the card that was just saved, not to the top of the page.
            anchor = "#case-" + urllib.parse.quote(one("case")) if re.fullmatch(r"[A-Za-z0-9_-]{1,20}", one("case")) else ""
            target = "/review?" + urllib.parse.urlencode(args) + anchor
        else:
            try:
                benchmark.add({k: one(k) for k in benchmark.FIELDS})
                target = "/benchmark?saved=1"
            except ValueError as e:
                target = "/benchmark?" + urllib.parse.urlencode({"error": str(e)})
        self.send_response(303)
        self.send_header("Location", target)
        self.end_headers()

    def log_message(self, *args):
        pass


def main(argv=None):
    ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Start the DeliveryIQ local web app.")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    ai_assist.add_argument(ap)
    args = ap.parse_args(argv)
    STATE["providers"] = args.ai
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"DeliveryIQ is running at {url}  (AI: {', '.join(args.ai) if args.ai else 'off'})")
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        threading.Timer(0.6, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
