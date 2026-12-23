#!/usr/bin/env python3
"""Build the portfolio website into the docs/ folder.

    python website/build.py

The site is plain HTML with no external files, so it opens straight from
disk (docs/index.html) and can be served by GitHub Pages from the docs
folder. Two pages use a few lines of inline JavaScript to reveal recorded
results when the visitor makes a choice; nothing is sent anywhere.

Apart from the profile text below, nothing on the site is typed in by hand.
The dashboard, the ten reports, the assistant's replies, the evaluation
tables, the decision pages, the incident review and the project documents
are produced from the repository at build time, so the site shows what the
code actually does. No AI provider is called during a build.
"""
import html
import json
import os
import re
import sys

WEB = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WEB)
OUT = os.path.join(ROOT, "docs")
sys.path.insert(0, os.path.join(ROOT, "app"))
import deliveryiq   # noqa: E402
import evaluate     # noqa: E402
import knowledge    # noqa: E402
import mdhtml       # noqa: E402
import usage        # noqa: E402
import management   # noqa: E402

NAME = "Shaurabh Kumar Singh"
EMAIL = "shaurabh.0805@gmail.com"
REPO = "https://github.com/Shaurabh-Personal/DeliveryIQ"
# While this is False, every source link goes to a page saying the repository is private.
# The repository was made public on 24 December 2026.
SOURCE_PUBLIC = True
# Address of the recorded demonstration. While it is None, no "watch the demo" link is shown.
DEMO_VIDEO = None
NAV = [("index.html", "Home"), ("deliveryiq.html", "DeliveryIQ"), ("decide.html", "Make the call"),
       ("evaluation.html", "AI evaluation"), ("incident.html", "Incident"), ("case-studies.html", "Case studies"),
       ("tools.html", "Toolkit"), ("project.html", "Project management"), ("evidence.html", "Evidence")]
EXTRA_CSS = """
.hero{background:linear-gradient(135deg,#13233a 0%,#1f3f6b 100%);color:#fff;padding:52px 28px 44px}.hero .in{max-width:1120px;margin:0 auto}
.hero h1{font-size:38px;margin:0 0 4px;letter-spacing:-.3px}.hero .role{font-size:19px;color:#c9d7ea;margin:0 0 16px}.hero p{max-width:780px;color:#e3ebf5;font-size:17px}
.hero a.btn{display:inline-block;margin:12px 10px 0 0;padding:10px 18px;border-radius:6px;background:#fff;color:#16263d;text-decoration:none;font-weight:650}
.hero a.btn.alt{background:transparent;color:#fff;border:1px solid #8ea3bf}
.stat .v{font-size:26px}.tag{display:inline-block;background:#e8eef6;color:#2a3f5c;border-radius:999px;padding:1px 10px;font-size:12.5px;margin:2px 4px 2px 0}
.card h3{margin:.1em 0 .3em;font-size:16px}.card p{margin:.3em 0;color:#33414f;font-size:14.5px}
.feat{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px;margin:16px 0}
.feat .card{border-top:4px solid var(--accent);padding:16px 18px 14px}.feat .n{font-size:13px;color:var(--muted);letter-spacing:1px}
.feat h3{font-size:18px;margin:2px 0 6px}.feat .act{margin-top:10px;font-size:14px}.feat .act a{display:block;margin-top:3px}
.banner{background:#fff7e0;border:1px solid #ead9a0;border-radius:6px;padding:8px 14px;font-size:13.5px;color:#5c4a12;margin:10px 0 18px}
.flow{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:14px 0}.flow span{background:#fff;border:1px solid var(--line);border-radius:6px;padding:8px 12px;font-size:14px}
.flow i{color:var(--muted);font-style:normal}.depth{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.depth .card .t{font-weight:650}.depth .card .m{color:var(--muted);font-size:13px}
.choice{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0}.choice button{background:#fff;color:var(--ink);border:2px solid #b8c4d2;font-weight:600;padding:10px 16px}
.choice button.on{border-color:var(--accent);background:#eaf1fb}.reveal{display:none}.reveal.on{display:block}
.verdict{border-left:5px solid var(--accent);background:#fff;border-radius:6px;padding:10px 16px;margin:12px 0;border-top:1px solid var(--line);border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.verdict.bad{border-left-color:var(--red)}.verdict.good{border-left-color:var(--green)}.verdict.warn{border-left-color:#c98a00}
"""
SAMPLE = "<div class=banner>Recorded output from an invented sample project. Produced by running the code in this repository, not typed in.</div>"


def source_href(path="", depth=0):
    """Where a link to a file or folder in the repository should go."""
    if not SOURCE_PUBLIC:
        return "../" * depth + "source.html"
    if not path:
        return REPO
    return f"{REPO}/blob/main/{path}" if os.path.splitext(path)[1] else f"{REPO}/tree/main/{path}"


def esc(x):
    return html.escape(str(x), quote=True)


def pill(text):
    return deliveryiq.pill(text)


def layout(title, body, current, depth=0, hero=""):
    up = "../" * depth
    nav = "".join(f'<a href="{up}{href}"{" class=on" if href == current else ""}>{label}</a>' for href, label in NAV)
    return (f"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{esc(title)} | {NAME}</title><meta name=description content='{NAME}, PMP. Project Manager for enterprise software and AI/ML projects.'>"
            f"<style>{deliveryiq.CSS}{EXTRA_CSS}</style></head><body>"
            f"<header><span class=brand>{NAME}, PMP</span><nav>{nav}</nav></header>{hero}<main>{body}"
            f"<footer>{NAME} &middot; <a href='mailto:{EMAIL}'>{EMAIL}</a> &middot; "
            f"<a href='{source_href(depth=depth)}'>Source code</a><br>Tool and evaluation results on this site come from an invented sample project. "
            f"Career figures are from my own work. Every result is labelled measured, simulated, target or not evaluated.</footer></main></body></html>")


def write(rel, text):
    path = os.path.join(TARGET[0], rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return rel


TARGET = [OUT]


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8-sig") as f:
        return f.read()


def static_links(body, depth=0):
    """Point the app's links at the static copies."""
    up = "../" * depth
    body = re.sub(r'href="/report/([\w-]+)"', lambda m: f'href="{up}reports/{m.group(1)}.html"', body)
    body = re.sub(r'href="/monitor\?run=([\w-]+)"', lambda m: f'href="{up}runs/{m.group(1)}.html"', body)
    for app, page in (("/reports", "tools.html"), ("/doc/tools", "tool-rules.html"), ("/monitor", "evaluation.html"),
                      ("/incident", "incident.html"), ("/ask", "deliveryiq.html"), ("/", "deliveryiq.html")):
        body = body.replace(f'href="{app}"', f'href="{up}{page}"')
    return body


def repo_link(folder, depth=0):
    """Rewrite a Markdown link so it works on the site: project documents to their page, other files to the source."""
    def fix(url):
        if url.startswith(("http", "mailto:", "#")):
            return url
        path = os.path.normpath(os.path.join(folder, url)).replace("\\", "/")
        if path.startswith("project-management/") and path.endswith(".md"):
            rel = path[len("project-management/"):-3]
            here = "../" * depth
            if rel == "README":
                return here + "project.html"
            return (here + "project/" if depth == 0 else "") + rel.replace("/", "-") + ".html"
        if path in ("incidents/AI-INC-001.md", "incidents/AI-FND-002.md"):
            return "../" * depth + ("incident.html" if "INC" in path else "finding.html")
        m = re.fullmatch(r"app/eval/runs/(run-\d+)\.json", path)
        if m:
            return "../" * depth + f"runs/{m.group(1)}.html"
        return source_href(path, depth)
    return fix


def scenario(key, number, title, situation, evidence, options, recommendation, changes, question="What do you do?"):
    """One decision: the situation, the evidence, the options and what each leads to, then my call and what would change it."""
    buttons = "".join(f'<button type=button data-group="{key}" data-show="{key}-{k}">{esc(label)}</button>' for k, label, _, _ in options)
    reveals = "".join(f'<div class="reveal" id="{key}-{k}"><div class="verdict {cls}"><strong>What follows.</strong> {text}</div></div>'
                      for k, _, cls, text in options)
    return (f"<h2>{number}. {esc(title)}</h2><div class=panel><p><strong>The situation.</strong> {situation}</p>"
            f"<p><strong>The evidence.</strong></p><ul>{''.join(f'<li>{x}</li>' for x in evidence)}</ul>"
            f"<p><strong>{esc(question)}</strong></p><div class=choice>{buttons}</div>{reveals}"
            f'<div class="reveal" id="{key}-rec"><div class=verdict><strong>My call.</strong> {recommendation}</div>'
            f"<p class=note><strong>What would change it:</strong> {changes}</p></div></div>")


def decision_page():
    """Five decisions for the visitor to make. Every figure comes from running the tools or from a recorded evaluation run."""
    out = []

    # 1. late scope change
    scope = deliveryiq.tool("scope-change", "scope_change")
    with open(deliveryiq.t("scope-change", "sample-data", "baseline.json"), encoding="utf-8") as f:
        base = json.load(f)
    with open(deliveryiq.t("scope-change", "sample-data", "change-request.json"), encoding="utf-8") as f:
        cr = json.load(f)
    a = scope.analyse(base, cr)
    cur = base["budget"]["currency"]
    swap = ", ".join(f"{i['id']} {i['title']}" for i in a["swap"])
    slack, cont = max(a["slack"], 0), base["contingency_days"]
    out.append(scenario(
        "s", 1, f"A change request {a['days_left']} working days before go-live",
        f"{esc(cr['requested_by'])}, the sponsor, asks for: &ldquo;{esc(cr['description'])}&rdquo; She rates it a must-have.",
        [f"Engineering estimates {cr['estimate_days']['optimistic']} to {cr['estimate_days']['pessimistic']} person-days, most likely "
         f"{cr['estimate_days']['likely']}; the weighted estimate is {a['effort']:.0f}.",
         f"Go-live is {a['deadline'].isoformat()}. {a['remaining']:.0f} person-days of planned work are still open and the team has capacity for {a['capacity']:.0f}.",
         f"That leaves {slack:.0f} person-days of slack, plus {cont} held as contingency."],
        [("absorb", "Absorb it: add the work, keep the date and the scope", "warn",
          f"It takes all the slack and {a['effort'] - slack:.0f} of the {cont} contingency days, with testing still to come. "
          "The date holds only if nothing else goes wrong, and nobody was asked to accept that risk."),
         ("swap", "Swap scope: accept it and move lower-priority work out", "good",
          f"Moving {esc(swap)} to the next release frees {a['freed']:.0f} person-days. That covers the change and keeps the contingency. "
          f"The date holds. Cost of the change: {cur} {a['cost']:,.0f}." if a["swap_ok"] else "There is not enough unstarted lower-priority work to swap."),
         ("move", "Move the date: accept it and deliver later", "warn",
          f"Go-live moves to {a['new_date'].isoformat()}, {a['extra_days']} working days later. Scope is untouched. "
          "The date was already protected once, by cutting the pilot from five sites to two."),
         ("defer", "Defer it to the next release", "warn",
          "Date and scope hold. But the sponsor called it a must-have, so this needs her agreement, not just a reply.")],
        f"{esc(a['recommendation'])}, because {esc(a['why'])}. The tool applies one rule: absorb if it fits with the contingency intact; otherwise a must-have "
        "swaps out lower-priority work that has not started, or moves the date when there is nothing to swap. "
        f"<a href='reports/scope-change.html'>Full assessment</a>. The sponsor decides; I bring the options and what each costs.",
        "If the items to be swapped had already started, or the sponsor valued them above the new request, I would take a date move to her instead. "
        "Deferring is right if she accepts that the pilot can be judged without the dashboard."))

    # 2. behind schedule
    ev_tool = deliveryiq.tool("control-room", "control_room")
    with open(deliveryiq.PROJECT, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    r = ev_tool.gather(cfg, os.path.dirname(deliveryiq.PROJECT))
    ev, o = r["ev"], r["ev"]["overall"]
    late = ", ".join(f"{esc(t['task'])} ({t['pct']:.0f}% done, due {t['finish'].isoformat()})" for t in ev["late"][:3])
    over = r["capacity"]["over"]
    out.append(scenario(
        "p", 2, "The project is behind schedule",
        f"It is {ev['as_of'].isoformat()}. The plan says go-live on {ev['finish'].isoformat()}. The sponsor has not been told of any slip.",
        [f"Schedule performance (SPI) is {o['spi']:.2f}: for every 100 of work planned by now, {o['spi'] * 100:.0f} is done.",
         f"Cost performance (CPI) is {o['cpi']:.2f}. At this rate the project finishes at {o['eac']:,.0f} against a budget of {o['bac']:,.0f}.",
         f"At the current pace the forecast finish is {ev['forecast_finish'].isoformat()}, {ev['slip']} working days late.",
         f"Late now: {late}.",
         f"{len(over)} of {len(r['people'])} people are already over-allocated in the next {len(r['capacity']['weeks'])} weeks."],
        [("push", "Hold the date and ask the team to catch up", "bad",
          f"To finish on budget the remaining work must be done at an efficiency of {o['tcpi']:.2f}, against {o['cpi']:.2f} achieved so far. "
          f"With {len(over)} people already over-allocated, that is a hope, not a plan, and the slip surfaces later with less room to act."),
         ("cut", "Hold the date and cut scope", "good",
          f"Possible only if about {ev['slip']} working days of unstarted work can be moved out. The pilot was already cut from five sites to two, "
          "so the sponsor must choose what else the first release can do without."),
         ("rebase", "Tell the sponsor now and agree a new date", "good",
          f"The forecast, {ev['forecast_finish'].isoformat()}, becomes the proposal. It costs credibility today and protects it later. "
          f"The budget conversation comes with it: the forecast overrun is {-o['vac']:,.0f}."),
         ("add", "Add people", "warn",
          f"Capacity shows no spare people on the teams involved, and new joiners slow a team before they speed it up. "
          f"With {ev['slip']} working days to recover, the help arrives too late.")],
        "Tell the sponsor now, and bring two options to that conversation: the forecast date, or the original date with a named cut in scope. "
        "Both are defensible; which is right depends on what the date is protecting. Asking the team to catch up is the only option I would rule out, "
        "because the figures say it will not happen. <a href='reports/earned-value.html'>Earned value report</a>.",
        "A fixed external date (a regulatory deadline, a customer event) makes the scope cut the answer. "
        "If the late tasks were waiting on one blocker that has just cleared, I would hold for one more week of data before re-baselining."))

    # 3. two projects, the same people
    cp = deliveryiq.tool("capacity-planner", "capacity_planner")
    folder = os.path.normpath(os.path.join(os.path.dirname(deliveryiq.PROJECT), cfg["capacity_folder"]))
    people, allocs, off = cp.load(folder)
    with open(os.path.join(folder, "new-project.json"), encoding="utf-8") as f:
        request = json.load(f)
    wi = cp.what_if(people, allocs, off, request)
    short = ", ".join(f"{esc(t)} {d:g} person-days" for t, d in sorted(wi["by_team"].items()))
    needs = ", ".join(f"{n['days_per_week']} days a week from {esc(n['team'])}" for n in request["needs"])
    worst = over[0] if over else None
    out.append(scenario(
        "c", 3, "Two projects need the same people",
        f"A new project, &ldquo;{esc(wi['project'])}&rdquo;, is asked to start on {wi['start'].isoformat()} for {wi['weeks']} weeks. "
        f"It needs {needs}. The pilot's go-live falls inside the same weeks.",
        [f"Started as asked, it is short by: {short}." if not wi["fits"] else "Started as asked, it fits.",
         f"The first start date at which every team has the capacity is {wi['earliest'].isoformat()}." if wi["earliest"]
         else "No start date in the next weeks has the capacity.",
         (f"{esc(worst['person'])} is already over-allocated by {worst['excess']:g} days across {esc(' and '.join(worst['projects']))}."
          if worst else "Nobody is over-allocated today.")],
        [("start", "Start as asked; people will stretch", "bad",
          f"The shortfall of {sum(wi['by_team'].values()):g} person-days lands on people who are already over-allocated, in the weeks of the pilot's go-live. "
          "Both projects slip, and neither sponsor was told to expect it."),
         ("delay", "Start the new project at the first date that fits", "good",
          f"It starts on {wi['earliest'].isoformat()}, {(wi['earliest'] - wi['start']).days // 7} weeks later, with the people it needs. The pilot's go-live is untouched."
          if wi["earliest"] else "There is no date that fits; the request has to change."),
         ("small", "Start on time with a smaller team", "warn",
          "It starts as asked with whatever each team has free, and reaches full strength later. Workable if the first weeks are discovery and planning, "
          "which need fewer people. The new sponsor must agree to the slower start."),
         ("pause", "Pause the pilot to free the team", "bad",
          "The pilot is days from go-live. Pausing it throws away a date that scope was already cut to protect.")],
        (f"Start on {wi['earliest'].isoformat()}. " if wi["earliest"] else "")
        + "That is my default because it is the only option where neither project runs on hope. A smaller team from day one is also defensible when the early "
        "work is light. The decision is not mine alone: it sits with whoever ranks the two projects, and my job is to put this page in front of them. "
        "<a href='reports/capacity.html'>Capacity plan</a>.",
        "If the new project carries a contractual start date, I would take the smaller-team start and say plainly which weeks are under strength. "
        "If the organisation ranks the new customer above the pilot, the pilot's date is what moves, and that is a sponsor decision."))

    # 4. release decision, from recorded runs
    runs = {x["id"]: x for x in evaluate.load_runs()}
    latest = next((x for x in reversed(list(runs.values())) if x["evidence_class"] == "Measured" and x["config"]["dataset"] == "dev"), None)
    cases = []
    for record, heading in ((latest, "Release candidate A: the current build"), (runs.get("run-002"), "Release candidate B: from the incident")):
        if not record:
            continue
        rid, m, d = record["id"], record["metrics"], record["decision"]
        un = m["unanswerable_declined"]
        facts = [f"{m['cases']} test questions on an invented project, {evaluate.mode_of(record)}",
                 f"Restricted content shown to a guest: {m['restricted_exposed']} cases",
                 f"Unanswerable questions declined: {un['passed']} of {un['n']} (target: at least 95%)",
                 f"Answers written by a model and evaluated: {m.get('model_responded', m.get('ai_cases', 0))}",
                 f"Controls: {evaluate.controls_of(record)}"]
        failed = [c for c in record["checks"] if c["status"] == "FAIL"]
        missing = [c for c in record["checks"] if c["status"] in ("NOT EVALUATED", "SAMPLE TOO SMALL")]
        why = ("<ul>" + "".join(f"<li><strong>Failed:</strong> {esc(c['check'])}: {esc(c['result'])} against {esc(c['limit'])}.</li>" for c in failed)
               + (f"<li><strong>Missing evidence:</strong> {len(missing)} checks have no result yet, most of them on model answers.</li>" if missing else "")
               + "</ul>")
        right = {"BLOCKED": "block", "INVESTIGATE": "investigate", "INSUFFICIENT EVIDENCE": "investigate",
                 "RE-APPROVAL REQUIRED": "investigate"}.get(evaluate.release_status(record, check_build=False), "approve")
        parts = f"retrieval {esc(d['retrieval'])}, model {esc(d['model'])}" + (f", end to end {esc(d['system'])}" if "system" in d else "")
        outcome = "".join(
            f'<div class="reveal" id="g{rid}-{choice}"><div class="verdict {"good" if choice == right else "bad"}">'
            f'<strong>{"That matches the gate." if choice == right else "The gate disagrees."}</strong> '
            f'Gate result: {parts}, production release <strong>{esc(d["release"])}</strong>.{why}'
            f'Evidence class: {esc(record["evidence_class"])}. <a href="runs/{rid}.html">The full run</a>.</div></div>'
            for choice in ("approve", "investigate", "block"))
        btns = "".join(f'<button type=button data-group="g{rid}" data-show="g{rid}-{c}">{label}</button>'
                       for c, label in (("approve", "Approve the release"), ("investigate", "Hold and investigate"), ("block", "Block the release")))
        cases.append(f"<div class=panel><h3>{heading}</h3><ul>{''.join(f'<li>{esc(x)}</li>' for x in facts)}</ul>"
                     f"<div class=choice>{btns}</div>{outcome}</div>")
    out.append("<h2>4. Would you release this AI assistant?</h2><p class=note>Each panel is a recorded evaluation run of the document assistant. "
               "Decide before you look at the gate. Unlike the others, this one has a rule: missing evidence is never a pass.</p>" + "".join(cases))

    # 5. provider choice: viewable once both providers have comparable, sufficient, human-reviewed evidence.
    #    A recommendation needs more: the provider's own run must pass the mandatory checks. "Neither" is a real answer.
    rec = evaluate.provider_recommendation(list(runs.values()))
    if rec["ready"]:
        pct = lambda v: "not evaluated" if not v else f"{v['passed']} of {v['n']}"                    # noqa: E731
        facts = []
        for name, x in sorted(rec["runs"].items()):
            rv = evaluate.review_summary(x)
            facts.append(f"{esc(name)} ({esc(', '.join(x['config']['models']))}): correct by automatic check {pct(x['metrics']['answer_correct'])}; "
                         f"judged correct by a person {pct(rv)}; quotes judged relevant {rv['citations_relevant']} of {rv['n']}; responded when called "
                         f"{pct(x['metrics']['provider_availability'])}; response time (95th percentile) {x['metrics']['p95_latency_s']:.2f} s. "
                         f"<a href='runs/{x['id']}.html'>{x['id']}</a>")
        facts.append("Mandatory limits: at least 90% correct, at least 95% of quotes relevant, at most 3% unsupported answers, no restricted content exposed.")

        def outcome(name):
            if name == "neither":
                return ("good" if rec["choice"] == "neither" else "warn",
                        "Neither provider meets every mandatory check, so this is the only defensible answer. The product runs in retrieval-only mode "
                        "while the failures are investigated." if rec["choice"] == "neither" else
                        "Safe, but it leaves a provider that passes every mandatory check unused.")
            if name in rec["eligible"]:
                return ("good" if rec["choice"] == name else "warn",
                        f"{esc(name)} passes every mandatory check." + ("" if rec["choice"] == name else " The other provider ranks higher by the written rule."))
            return "bad", f"{esc(name)} is not eligible for production: " + "; ".join(esc(x) for x in rec["ineligible"][name]) + "."
        options = [(n, label, *outcome(n)) for n, label in (("nvidia", "Select NVIDIA"), ("gemini", "Select Gemini"),
                                                            ("neither", "Select neither and remediate"))]
        call = ("Neither. A comparison only says which is better; the gate says whether either is good enough, and neither is yet."
                if rec["choice"] == "neither" else
                f"{esc(rec['choice'])}, by the order written down before the results were known: answers a person judged correct, then fewer "
                "unsupported answers, then availability, then response time.")
        out.append(scenario("v", 5, "Two AI providers, different quality and cost",
                            "Both providers were evaluated on the same build, documents and questions, and a person reviewed the answers.",
                            facts, options, call + " <a href='project/decisions-provider-selection.html'>The decision record</a>.",
                            "Cost at real volumes, or a provider's terms for prompt data, can outweigh a small quality difference between two eligible providers.",
                            question="Which provider do you put into production?"))
    else:
        out.append("<h2>5. Two AI providers, different quality and cost</h2><div class=panel><p><strong>Not available yet.</strong> "
                   "This decision has three possible answers: one provider, the other, or neither. It needs both providers evaluated on the same build, "
                   "documents and questions, enough model replies from each, and a finished human review. What is missing:</p><ul>"
                   + "".join(f"<li>{esc(x)}</li>" for x in rec["reasons"])
                   + "</ul><p>I will not stage it with invented figures. How the decision will be made is written down already: "
                   "<a href='project/decisions-provider-selection.html'>provider selection</a>.</p></div>")

    script = """<script>
document.querySelectorAll('button[data-show]').forEach(function (b) {
  b.addEventListener('click', function () {
    var g = b.getAttribute('data-group');
    document.querySelectorAll('button[data-group="' + g + '"]').forEach(function (x) { x.classList.remove('on'); });
    b.classList.add('on');
    document.querySelectorAll('.reveal').forEach(function (r) { if (r.id.indexOf(g + '-') === 0 && r.id !== g + '-rec') { r.classList.remove('on'); } });
    document.getElementById(b.getAttribute('data-show')).classList.add('on');
    var rec = document.getElementById(g + '-rec');
    if (rec) { rec.classList.add('on'); }
  });
});
</script>"""
    return ("<h1>Make the call</h1><p class=sub>Decisions a project manager actually faces. Choose, then see what follows and what I would do. "
            "In the first three, more than one answer is defensible; what matters is knowing what each one costs. "
            "Every figure is calculated by the tools in this project from an invented sample project, or read from a recorded evaluation run.</p>"
            + "".join(out) + script)


def build(out=None):
    TARGET[0] = out or OUT
    made = []

    # ---- home: what a recruiter needs in under a minute
    stats = [("18", "people led across development, QA and AI"), ("10", "releases managed end to end"),
             ("About 70%", "fewer customer-reported defects per release"), ("11 hours", "saved per regression cycle (16 h to 5 h)")]
    hero = (f"<section class=hero><div class=in><h1>{NAME}, PMP</h1><p class=role>Project Manager &middot; Enterprise Software Delivery &middot; Applied AI &middot; PMP</p>"
            "<p>12+ years in enterprise software: leading cross-functional engineering teams, managing releases, and building "
            "AI-assisted tools to improve software delivery. Seven of those years were in software engineering and test automation.</p>"
            "<p style='margin-bottom:2px;color:#c9d7ea;font-size:15px'>Choose where to start:</p>"
            "<a class=btn href='for-recruiters.html'>Explore my experience</a>"
            "<a class=btn href='for-hiring-managers.html'>See how I make decisions</a>"
            "<a class=btn href='for-interviewers.html'>Inspect the implementation</a></div></section>")
    cards = "".join(f"<div class='card stat'><div class=v>{esc(v)}</div><div class=d>{esc(d)}</div></div>" for v, d in stats)
    headline = management.published()[0]
    latest = next((r for r in reversed(evaluate.load_runs()) if r["evidence_class"] == "Measured" and r["config"]["dataset"] == "dev"), None)
    gate_line = (f"Latest clean evaluation ({latest['id']}): retrieval {pill(latest['decision']['retrieval'])} model "
                 f"{pill(latest['decision']['model'])} release {pill(headline)}"
                 if latest else "No evaluation recorded yet.")
    feats = [("01", "DeliveryIQ", "A working app over ten project management tools: one dashboard, every figure traceable to the report that calculated it.",
              [("deliveryiq.html", "See the dashboard"), ("project/decisions-ADR-001-python-first.html", "Architecture decision"),
              (source_href(), "Source code")]),
             ("02", "AI quality and release governance", "A fixed evaluation and a gate that decides, by rule, whether an AI assistant may be released. "
              + ("A named person has approved the current build." if headline == "APPROVED" else "It has not approved the current build."),
              [("evaluation.html", "Evaluation results"), ("decide.html", "Make the release call"), ("project/release-checklist.html", "Release checklist")]),
             ("03", "AI incident investigation", "A controlled experiment: one access control switched off, 16 of 80 replies exposed restricted content, the release was blocked, two controls were added.",
              [("incident.html", "Incident review"), ("runs/run-002.html", "The blocked run"), ("runs/run-003.html", "After the fix")]),
             ("04", "Project management toolkit", "Ten tools for the weekly work: earned value, capacity, dependencies, risk, scope change, estimates, status, meetings, lessons, one-page brief.",
              [("tools.html", "The tools"), ("reports/earned-value.html", "A sample report"), ("tool-rules.html", "The rules")])]
    feat_html = "".join(f"<div class=card><div class=n>{n}</div><h3>{esc(t)}</h3><p>{esc(d)}</p><div class=act>"
                        + "".join(f"<a href='{h}'>{esc(l)}</a>" for h, l in links) + "</div></div>" for n, t, d, links in feats)
    flow = ["Project data", "Ten tools", "Dashboard", "Document assistant", "Evaluation", "Incident", "Corrective controls", "Re-evaluation", "Release decision"]
    flow_html = "<i>&rarr;</i>".join(f"<span>{esc(x)}</span>" for x in flow)
    depth = ("<div class=depth>"
             "<div class=card><div class=t>Recruiter</div><div class=m>about one minute</div><p>Career results, certifications and the featured project.</p>"
             "<p><a href='for-recruiters.html'>Explore my experience</a></p></div>"
             "<div class=card><div class=t>Hiring manager</div><div class=m>about five minutes</div><p>Five decisions to make yourself, an incident review and the decision log.</p>"
             "<p><a href='for-hiring-managers.html'>See how I make decisions</a></p></div>"
             "<div class=card><div class=t>Technical interviewer</div><div class=m>about half an hour</div><p>Architecture, evaluation runs, tests and the rule behind every figure.</p>"
             "<p><a href='for-interviewers.html'>Inspect the implementation</a></p></div></div>")
    actions = [("decide.html", "Make a delivery decision"), ("evaluation.html", "Explore the AI evaluation results"),
               ("incident.html", "Review the incident investigation"), ("deliveryiq.html", "See the application")]
    if DEMO_VIDEO:
        actions.insert(0, (DEMO_VIDEO, "Watch the 90-second demo"))
    featured = ("<div class=panel style='border-top:4px solid var(--accent);padding-top:14px'>"
                "<h3 style='font-size:20px;margin:.2em 0'>DeliveryIQ: AI-assisted project delivery and risk management</h3>"
                f"<p>{esc(management.PUBLIC_STATUS)}</p><p>"
                + "".join(f"<a class=btn style='display:inline-block;margin:4px 8px 4px 0;padding:8px 14px;border-radius:6px;background:var(--accent);"
                          f"color:#fff;text-decoration:none;font-weight:600' href='{h}'>{esc(l)}</a>" for h, l in actions)
                + "</p>"
                + ("<p><a href='deliveryiq.html'><img src='assets/dashboard.png' alt='The DeliveryIQ dashboard for the invented sample project' "
                   "style='max-width:100%;border:1px solid var(--line);border-radius:6px'></a></p>"
                   if os.path.exists(os.path.join(ROOT, "assets", "screenshots", "dashboard.png")) else "")
                + f"<p><strong>AI evaluation results.</strong> {esc(management.evaluation_sentence())}</p>"
                "<p class=note>The ten project management tools work without AI and are tested on their own. The release decision concerns "
                f"the AI assistant only. {gate_line}.</p></div>")
    body = (f"<h2>Professional impact</h2><div class=grid>{cards}</div>"
            "<p class=note>Self-reported results from my work at Crimson Innovative Technologies and earlier. Customer names and commercial details "
            "are left out. They are separate from the experimental results of the project below.</p>"
            f"<h2>Featured project</h2>{featured}"
            f"<h2>What is inside it</h2><div class=feat>{feat_html}</div>"
            f"<h2>How the pieces connect</h2><div class=flow>{flow_html}</div>"
            f"<h2>Three ways through this site</h2>{depth}"
            "<h2>Experience</h2><div class=panel><ul>"
            "<li><strong>Crimson Innovative Technologies</strong>, January 2022 to present: managing enterprise software and AI/ML projects and leading 18 people across development, QA and AI.</li>"
            "<li><strong>Crimson Innovative Technologies</strong>, Staff Software Engineer, December 2020 to December 2021.</li>"
            "<li><strong>Beckman Coulter India</strong>, Software Engineer, August 2017 to November 2020.</li>"
            "<li><strong>Sonata Software</strong>, Automation Test Engineer, August 2014 to February 2017.</li></ul>"
            "<p>PMP (June 2026) &middot; ISTQB Certified Tester (April 2019) &middot; CCIE Data Center (earned 2016) &middot; "
            "B.E. Electrical and Electronics Engineering, Visvesvaraya Technological University</p></div>"
            f"<h2>Contact</h2><p>Bangalore, India (IST, UTC+5:30). Open to fully remote roles. <a href='mailto:{EMAIL}'>{EMAIL}</a></p>")
    made.append(write("index.html", layout("Project Manager", body, "index.html", hero=hero)))

    # ---- three guided journeys
    step = lambda n, href, title, why: (f"<div class=card><div class=n style='color:var(--muted);font-size:13px'>STEP {n}</div>"      # noqa: E731
                                        f"<h3><a href='{href}'>{esc(title)}</a></h3><p>{why}</p></div>")
    journeys = {
        "for-recruiters.html": ("Explore my experience", "For recruiters. About one minute.", [
            ("index.html", "Results and experience", "Twelve years in enterprise software, a team of 18, ten releases, and the certifications."),
            ("case-studies.html", "Three projects I managed", "What the problem was, what I did, and what changed, from my work at Crimson Innovative Technologies."),
            ("decide.html", "One decision, your call", "Try the first scenario. It shows how I weigh a late change request better than a paragraph could."),
        ], f"Open to fully remote roles from Bangalore (IST, UTC+5:30). <a href='mailto:{EMAIL}'>{EMAIL}</a>"),
        "for-hiring-managers.html": ("See how I make decisions", "For hiring managers. Start with the first two; the rest is there if you want more.", [
            ("decide.html", "Five decisions", "A late change, a slipping schedule, two projects after the same people, a release with missing evidence, a provider choice. Choose, then compare with my call and what would change it."),
            ("incident.html", "An incident, start to finish", "A control failed in a test, restricted content was exposed, the release was blocked, two controls were added, and the fix was re-tested."),
            ("project/model-evaluation-1.html", "What the first model evaluation showed", "Two real models, both rejected by the gate. The review found two faults in my own evaluation rules and one model fault the automatic checks had missed."),
            ("project/model-evaluation-2.html", "What the second evaluation showed", "After the fixes both models pass on answer quality and fail on response time. The recommendation is still neither."),
            ("project/decision-log.html", "The decision log", "Every significant decision on this project with its reason, including the ones where I knowingly took the higher-risk option."),
            ("project/release-readiness.html", "The release readiness review", "One page: scope, quality, risks, evaluation results, business impact and the release recommendation, generated from the evidence."),
            ("project/steering-committee-outline.html", "A steering committee outline", "Six slides, each with one message and the evidence behind it."),
        ], "The requirements, priorities, acceptance criteria and release decisions on this project are mine."),
        "for-interviewers.html": ("Inspect the implementation", "For technical interviewers. About half an hour.", [
            ("deliveryiq.html", "The application", "A dashboard over ten tools and a document assistant with three independent access controls. Python standard library only."),
            ("evaluation.html", "The evaluation and the release gate", "How replies are scored, why a model is judged only on replies it actually wrote, and why missing evidence never passes."),
            ("evidence.html", "The evidence centre", "Every test result and evaluation run, each labelled measured, simulated, target or not evaluated."),
            ("tool-rules.html", "The rule behind every figure", "Earned value, capacity, critical chains, scope-change options: each calculation written out."),
            ("project/decisions-ADR-002-keyword-retrieval.html", "Why keyword retrieval", "The trade-off against embeddings, and what the held-out questions say about its limits."),
        ], esc(management.evaluation_sentence()) + " Known limits are stated on each page."),
    }
    for page, (title, sub, steps, closing) in journeys.items():
        cards_html = "".join(step(n, href, t, why) for n, (href, t, why) in enumerate(steps, 1))
        sub = f"{sub} {len(steps)} stops."
        made.append(write(page, layout(title, f"<h1>{esc(title)}</h1><p class=sub>{esc(sub)}</p><div class=grid>{cards_html}</div>"
                                       f"<p class=note>{closing}</p>", "index.html")))

    # ---- source: where links to code go while the repository is private
    made.append(write("source.html", layout("Source code", "<h1>Source code</h1><div class=panel>"
                                            + (f"<p>The source code is public: <a href='{REPO}'>{REPO.replace('https://', '')}</a>. "
                                               f"I am glad to walk through it on a call: <a href='mailto:{EMAIL}'>{EMAIL}</a>.</p>"
                                               "<p>What you can inspect on this site without reading code:</p><ul>" if SOURCE_PUBLIC else
                                               "<p>The source repository for this project is private at present. "
                                               f"I am glad to give read access or walk through the code on a call: <a href='mailto:{EMAIL}'>{EMAIL}</a>.</p>"
                                               "<p>What you can inspect on this site without it:</p><ul>") +
                                            "" 
                                            "<li><a href='tool-rules.html'>The rule behind every tool</a> and <a href='tools.html'>the recorded output of each</a></li>"
                                            "<li><a href='evaluation.html'>Every evaluation run</a>, question by question</li>"
                                            "<li><a href='evidence.html'>The evidence centre</a>, including test results</li>"
                                            "<li><a href='project.html'>The project documents</a>, including architecture decisions</li></ul></div>", "")))

    # ---- case studies
    listing = []
    for name in ["01-ai-predictive-maintenance.md", "02-schedule-predictability.md", "03-quality-turnaround.md"]:
        md = read("case-studies", name)
        md = re.sub(r"\n## Related tools in this repository.*?(?=\n---|\Z)", "\n", md, flags=re.S)
        slug, title = name[:-3], md.splitlines()[0].lstrip("# ")
        summary = re.search(r"^> \*\*Summary:\*\* (.+)$", md, re.M)
        made.append(write(f"case-studies/{slug}.html", layout(title, f"<div class=panel>{mdhtml.render(md)}</div>", "case-studies.html", 1)))
        listing.append(f"<div class=card><h3><a href='case-studies/{slug}.html'>{esc(title)}</a></h3><p>{esc(summary.group(1) if summary else '')}</p></div>")
    made.append(write("case-studies.html", layout("Case studies", "<h1>Case studies</h1><p class=sub>Projects I managed at Crimson Innovative Technologies. "
                                                 f"These are from my work, not from the sample project.</p><div class=grid>{''.join(listing)}</div>", "case-studies.html")))

    # ---- toolkit: the ten reports and the rules
    rows = []
    for slug, (title, question, folder, _, _) in deliveryiq.REPORTS.items():
        md = deliveryiq.run_report(slug)
        made.append(write(f"reports/{slug}.html", layout(title, f"<p class=note><a href='../tools.html'>Toolkit</a> / {esc(title)} &middot; {esc(question)}</p>{SAMPLE}"
                                                         f"<div class=panel>{mdhtml.render(md)}</div>", "tools.html", 1)))
        rows.append(f"<tr><td>{esc(question)}</td><td><a href='reports/{slug}.html'>{esc(title)}</a></td>"
                    f"<td><a href='{source_href('tools/' + folder)}'><code>tools/{esc(folder)}</code></a></td></tr>")
    rules = mdhtml.render(read("tools", "README.md"), link_map=repo_link("tools"))
    made.append(write("tool-rules.html", layout("Tool rules", f"<div class=panel>{rules}</div>", "tools.html")))
    made.append(write("tools.html", layout("Toolkit", "<h1>Project management toolkit</h1><p class=sub>Ten tools. Each turns a routine input into a first draft a project manager reviews. "
                                           "Every figure is calculated by rules in the code; AI is optional and its output is checked against the source. "
                                           "<a href='tool-rules.html'>The rule behind every tool</a>.</p>"
                                           f"<table><thead><tr><th>Question</th><th>Recorded output</th><th>Code</th></tr></thead><tbody>{''.join(rows)}</tbody></table>", "tools.html")))

    # ---- DeliveryIQ: dashboard snapshot and recorded questions
    index = knowledge.Index.from_project(deliveryiq.PROJECT)
    qa = []
    for question, role in [("Why was the pilot reduced from five sites to two?", "guest"),
                           ("Which cloud provider hosts the production servers?", "guest"),
                           ("What is the day rate for an AI engineer?", "guest"),
                           ("What is the day rate for an AI engineer?", "manager")]:
        r = knowledge.ask(index, question, role=role)
        who = "project manager" if role == "manager" else "team member"
        if r["refused"]:
            result = f"<div class='answer refused'>{esc(r['answer'])}</div>"
        else:
            p = r["passages"][0]
            result = (f"<div class=src><div class=h>{esc(p['title'])} / {esc(p['section'])}</div><div class=m>{esc(p['doc'])}"
                      f"{' &middot; restricted document' if p['restricted'] else ''}</div><div class=x>{esc(p['text'])}</div></div>")
        qa.append(f"<h3>{esc(question)} <span class=tag>asked as {who}</span></h3>{result}")
    modes = ("<table><thead><tr><th>Mode</th><th>What it is</th><th>AI calls</th></tr></thead><tbody>"
             "<tr><td>Public demonstration</td><td>This website: recorded outputs and two interactive decision pages</td><td>None</td></tr>"
             "<tr><td>Local demonstration</td><td>The app on my computer: <code>python app/deliveryiq.py</code></td><td>Optional, with my own keys</td></tr>"
             "<tr><td>Evaluation</td><td><code>python app/evaluate.py run --ai nvidia</code></td><td>Deliberate and counted</td></tr></tbody></table>")
    body = ("<h1>DeliveryIQ</h1><p class=sub>A local web app over the ten tools. It runs on a laptop with Python alone. "
            "The tests, the evaluation runs and the decisions are in the repository.</p>"
            "<div class=grid><div class=card><h3>Dashboard</h3><p>One screen for the project. Every figure links to the report that calculated it.</p></div>"
            "<div class=card><h3>Ask</h3><p>Answers questions from the project's documents and shows its sources. Declines when the documents do not cover the question.</p></div>"
            "<div class=card><h3>Three access controls</h3><p>At search, before anything is sent to a model, and on the reply. Each is tested by switching it off.</p></div>"
            "<div class=card><h3>Evaluation and operations</h3><p>A release gate before launch; a usage log with feedback and alerts after it.</p></div></div>"
            f"<h2>Three ways to see it</h2>{modes}<p class=note>Why there is no public live AI demo: "
            "<a href='project/decisions-ADR-003-no-public-live-ai.html'>ADR-003</a>.</p>"
            f"<h2>Dashboard, as recorded at build time</h2>{SAMPLE}{static_links(deliveryiq.dashboard_body())}"
            "<h2>Ask, as recorded at build time</h2><p class=note>Four replies produced by the assistant in retrieval mode (no AI model). "
            "The same question gets a different reply depending on the role.</p>" + "".join(qa))
    made.append(write("deliveryiq.html", layout("DeliveryIQ", body, "deliveryiq.html")))

    # ---- decisions
    made.append(write("decide.html", layout("Make the call", decision_page(), "decide.html")))

    # ---- evaluation, runs, comparison, operations
    for run in evaluate.load_runs():
        made.append(write(f"runs/{run['id']}.html", layout(run["id"], f"<p class=note><a href='../evaluation.html'>AI evaluation</a> / {esc(run['id'])}</p>"
                                                          f"<div class=panel>{mdhtml.render(evaluate.report(run))}</div>", "evaluation.html", 1)))
    replayed = usage.replay(save=False)
    ops = mdhtml.render(usage.report(replayed, "Post-release monitoring"))
    comparison = mdhtml.render(evaluate.compare(save=False), link_map=repo_link("evidence/model-comparisons"))
    body = (static_links(deliveryiq.monitor_body({}))
            + f"<h2>Retrieval against each AI provider</h2><div class=panel>{comparison}</div>"
            + (f"<h2>Retrieval versions compared</h2><div class=panel>{mdhtml.render(read('evidence', 'retrieval-experiment', 'report.md'), link_map=repo_link('evidence/retrieval-experiment'))}</div>"
               if os.path.exists(os.path.join(ROOT, 'evidence', 'retrieval-experiment', 'report.md')) else "")
            + (f"<h2>Is the evidence rule too strict?</h2><div class=panel>{mdhtml.render(read('evidence', 'sufficiency-experiment', 'report.md'))}</div>"
               if os.path.exists(os.path.join(ROOT, 'evidence', 'sufficiency-experiment', 'report.md')) else "")
            + "<h2>After release: watching real use</h2><p class=note>The app logs every question asked, with what the assistant did and any feedback. "
              "The figures below come from replaying the evaluation questions as traffic, so they are simulated, not real users.</p>"
            + f"<div class=panel>{ops}</div>")
    made.append(write("evaluation.html", layout("AI evaluation", body, "evaluation.html")))

    # ---- incident
    made.append(write("incident.html", layout("Incident review", f"<div class=panel>{mdhtml.render(read('incidents', 'AI-INC-001.md'), link_map=repo_link('incidents'))}</div>"
                                              "<p class=note>A second, measured finding came out of the first evaluation with real models: "
                                              "<a href='finding.html'>a model answers a restricted question with a different, visible number</a>.</p>", "incident.html")))
    made.append(write("finding.html", layout("Finding from the first model evaluation", "<p class=note><a href='incident.html'>Incident review</a> / AI-FND-002 &middot; "
                                             "<a href='project/model-evaluation-1.html'>What the first model evaluation showed</a></p>"
                                             f"<div class=panel>{mdhtml.render(read('incidents', 'AI-FND-002.md'), link_map=repo_link('incidents'))}</div>", "incident.html")))

    # ---- project management workspace
    pm = os.path.join(ROOT, "project-management")
    for folder, _, files in os.walk(pm):
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            rel = os.path.relpath(os.path.join(folder, name), pm).replace("\\", "/")[:-3]
            if rel == "README":
                continue
            source_folder = os.path.dirname("project-management/" + rel)
            md = read("project-management", rel + ".md")
            page = "project/" + rel.replace("/", "-") + ".html"
            title = md.splitlines()[0].lstrip("# ")
            made.append(write(page, layout(title, f"<p class=note><a href='../project.html'>Project management</a> / {esc(title)}</p>"
                                           f"<div class=panel>{mdhtml.render(md, link_map=sub_link(source_folder))}</div>", "project.html", 1)))
    made.append(write("project.html", layout("Project management", f"<div class=panel>{mdhtml.render(read('project-management', 'README.md'), link_map=repo_link('project-management'))}</div>"
                                             .replace('href="project.html"', 'href="project.html"'), "project.html")))

    # ---- evidence
    made.append(write("evidence.html", layout("Evidence", f"<div class=panel>{mdhtml.render(read('evidence', 'README.md'), link_map=repo_link('evidence'))}</div>", "evidence.html")))
    shot = os.path.join(ROOT, "assets", "screenshots", "dashboard.png")
    if os.path.exists(shot):
        os.makedirs(os.path.join(TARGET[0], "assets"), exist_ok=True)
        with open(shot, "rb") as src, open(os.path.join(TARGET[0], "assets", "dashboard.png"), "wb") as dst:
            dst.write(src.read())
    write(".nojekyll", "")
    return made


def sub_link(source_folder):
    return repo_link(source_folder, depth=1)


if __name__ == "__main__":
    pages = build()
    print(f"Built {len(pages)} pages in {OUT}")
    print("Open docs/index.html in a browser.")
