# Project management tools

Ten command-line tools for routine project management work. Each reads a file you already have and writes a first draft for you to review.

| Tool | Run it on the sample data |
|---|---|
| [Status report writer](./status-report/) | `python tools/status-report/status_report.py tools/status-report/sample-data/issues.csv --as-of 2027-01-15` |
| [Meeting notes to actions](./meeting-actions/) | `python tools/meeting-actions/meeting_actions.py tools/meeting-actions/sample-data/2027-01-14-steering-review.md` |
| [Risk register assistant](./risk-register/) | `python tools/risk-register/risk_register.py tools/risk-register/sample-data/project-brief.md` |
| [Scope change analyzer](./scope-change/) | `python tools/scope-change/scope_change.py tools/scope-change/sample-data/baseline.json tools/scope-change/sample-data/change-request.json` |
| [Earned value tracker](./earned-value/) | `python tools/earned-value/earned_value.py tools/earned-value/sample-data/plan.csv --as-of 2027-01-15` |
| [Capacity and allocation planner](./capacity-planner/) | `python tools/capacity-planner/capacity_planner.py tools/capacity-planner/sample-data --from 2027-01-18 --what-if tools/capacity-planner/sample-data/new-project.json` |
| [Cross-team dependency map](./dependency-map/) | `python tools/dependency-map/dependency_map.py tools/dependency-map/sample-data/dependencies.csv --as-of 2027-01-15` |
| [Estimate calibration](./estimate-calibration/) | `python tools/estimate-calibration/estimate_calibration.py tools/estimate-calibration/sample-data/history.csv --estimate 9 --type Integration` |
| [Lessons-learned miner](./lessons-learned/) | `python tools/lessons-learned/lessons_learned.py tools/lessons-learned/sample-data/retros` |
| [Project control room](./control-room/) | `python tools/control-room/control_room.py tools/control-room/sample-data/project.json` |

Run all ten and refresh [`/sample-outputs`](../sample-outputs/): `python tools/run_demo.py`

Run the tests: `python -m unittest discover -s tools/tests -v`

Requirements: Python 3.9 or later. No packages to install. Run the commands from the repository root.

## What each tool does, and the rule behind it

**Status report writer.** Reads an issue export and reports progress by workstream, blocked and overdue items, what is due in the next seven days and open work per person.
- Status rule: RED when three or more items are blocked, or when at least two items are overdue and they are more than a quarter of the open work. AMBER when anything is blocked or overdue. GREEN otherwise.
- It flags anyone with more than three open items and any work with no owner.
- High-priority items that are blocked or overdue are listed as needing a decision.

**Meeting notes to actions.** Reads plain notes and extracts decisions, action items, open questions and risks.
- An action is a line labelled `Action:` or a line of the form "Name to ..." or "Name will ..." where the name is an attendee.
- Due dates such as "by Friday", "by 19 Jan" and "next week" are resolved against the meeting date.
- Any action with no owner or no date is flagged, because that is the action that will not happen.

**Risk register assistant.** Reads a project brief and drafts a RAID log.
- It matches the brief against a library of twelve common project risk patterns in [`risk_library.json`](./risk-register/risk_library.json), which you can edit.
- Each risk is scored as probability times impact on 1 to 5 scales: 15 or more is High, 8 to 14 Medium, under 8 Low.
- Each risk quotes the sentence that triggered it, with a response and an early warning sign.
- It also lists what the brief leaves out, such as budget or an out-of-scope statement.

**Scope change analyzer.** Compares a change request with the plan baseline.
- Effort uses a three-point estimate: (optimistic + 4 x likely + pessimistic) / 6.
- Capacity is working days to the deadline, times people, times the share of the day spent on project work.
- Recommendation rule: absorb the change if it fits with the contingency intact. If not, a must-have change swaps out lower-priority work that has not started, or moves the date when there is nothing to swap. Anything else is deferred.

**Earned value tracker.** Compares planned value, earned value and actual cost for a task plan.
- Planned value spreads each task's budget evenly over its working days. Earned value is budget times percent complete.
- SPI = EV / PV and CPI = EV / AC. An index of 0.95 or more is GREEN, 0.85 to 0.94 AMBER, below 0.85 RED.
- Forecast cost is budget divided by CPI. Forecast finish stretches the planned duration by 1 / SPI. Both assume the pace so far continues.
- TCPI shows the efficiency needed on the remaining work to finish on budget.

**Capacity and allocation planner.** Adds up each person's committed days per week across projects and compares them with available days, less time off.
- A person is over-allocated in any week where committed days exceed available days, and is listed as available when under half-allocated over the period.
- The what-if check compares a new project's weekly need per team with that team's free days. Spare time on one person does not cancel overload on another.
- If the project does not fit, it reports the shortfall by team and week and the earliest start, within twelve weeks, that fits without moving anyone.

**Cross-team dependency map.** Treats work items and their dependencies as a graph.
- It finds circular dependencies, items due before something they depend on, and unfinished work waiting behind a blocked or late item.
- It ranks items by how many unfinished items wait on them, directly or indirectly, and reports the longest chain and the hand-offs between teams.
- The map is a Mermaid diagram, which GitHub renders.

**Estimate calibration.** Compares estimates with actuals by type of work.
- The typical factor is the median of actual divided by estimate. The cautious factor is the 80th percentile.
- A type with fewer than five finished items uses the overall factors, because a small sample is not a pattern.
- The factors file feeds the scope change analyzer through `--calibration`.

**Lessons-learned miner.** Reads retrospective notes across releases and counts recurring problems.
- Problems are matched to themes by keyword from [`themes.json`](./lessons-learned/themes.json), which you can edit. A theme seen in three or more retrospectives is recurring.
- Trend compares the first half of the retrospectives with the second half.
- Actions that share most of their key words across two retrospectives are reported as agreed more than once.
- Anything the keywords do not recognise is listed separately so that it is not lost.

**Project control room.** Runs the other tools over one project's files and writes a one-page weekly brief.
- Overall status is the worst of three signals: work items, schedule (SPI) and cost (CPI).
- "Needs a decision" combines high-priority blocked or overdue items, change requests awaiting approval and items holding up other work.

## Optional AI

No tool calls an AI model unless you add `--ai`. Without it, everything above still works and nothing leaves your machine.

```
--ai gemini            one provider
--ai gemini,nvidia     two or more, cross-checked against each other
--ai all               every provider that has a key set
```

Providers: `gemini`, `nvidia` (Nemotron models), `tokenharbor`, `openai`, `claude`. NVIDIA and Token Harbor use the same request format as OpenAI, so they share its code path.

```
python tools/check_ai.py     which providers and models work with your keys
```

### The design rule

Code does the arithmetic; AI reads and writes text; code then checks the AI.

- **A model is never asked for a number.** Dates, sums, scores, capacity and forecasts are always calculated by the tool.
- **Every extracted item must quote its source.** When a model pulls an action, a risk or a work type out of text, it must return the sentence it came from. The tool checks that the sentence is really in the source, word for word, and drops the item if it is not.
- **Every drafted figure is checked.** When a model writes a summary, each figure in it is compared with the figures in the tool's own report. Any that do not match are listed under the draft.
- **Two providers check each other.** With two providers, such as `gemini,nvidia`, the report shows which provider found each item, and an item found by both is marked with both names.

### What AI adds to each tool

| Tool | With `--ai` | How it is checked |
|---|---|---|
| Meeting notes to actions | Reads unlabelled notes and transcripts and extracts decisions, actions, questions and risks the rules miss | Quote must be in the notes; owner must be in the notes; due dates are computed by the tool from the quoted phrase |
| Risk register assistant | Proposes risks specific to this project, beyond the pattern library | Quote must be in the brief; scores must be 1 to 5; score, level and ranking are recalculated |
| Lessons-learned miner | Assigns each problem to a theme, catching wording the keyword list does not know | Line numbers must exist; with two providers both must agree; a new theme needs at least two problems; counting stays in code |
| Capacity and allocation planner | Proposes moves of work from overloaded people to free ones | Every move is simulated against the data and marked Verified, with its effect, or Rejected, with the reason |
| Scope change analyzer | Classifies the change's work type, so the right calibration factor applies; rewords the reply for a business reader | Type must be one the team has history for and all providers must agree; figures in the reply are checked |
| Status report writer | Four-sentence executive summary | Figure check |
| Earned value tracker | Plain-language explanation for a sponsor | Figure check |
| Cross-team dependency map | Where to act first | Figure check |
| Estimate calibration | Questions for the next retrospective | Figure check |
| Project control room | Runs the meeting and risk extraction above, and drafts a covering note | Same quote checks; figure check on the note |

### Set up the keys

1. Copy `.env.example` to `.env` in the repository root.
2. Paste a key after each provider you use, for example `GEMINI_API_KEY=` and `NVIDIA_API_KEY=`.
3. Run `python tools/check_ai.py`. It reports which providers answer and never prints a key.

`.env` is in `.gitignore`, so the keys are not committed. Never put a key in a script, a README or a chat.

- The shared code is in [`ai_assist.py`](./ai_assist.py). It uses only the Python standard library.
- Each provider has a default model, shown by `check_ai.py`. Override it in `.env` with `PM_GEMINI_MODEL`, `PM_NVIDIA_MODEL`, `PM_OPENAI_MODEL` or `PM_CLAUDE_MODEL`. Token Harbor is a gateway to many models and has no default: set `PM_TOKENHARBOR_MODEL`.
- **Model fallback.** A model setting can be a comma-separated list. A busy model is retried; if it stays busy, is over its rate limit or is not available, the next model in the list is used and the tool says which one answered. Gemini defaults to `gemini-3.5-flash`, then `gemini-3.5-flash-lite`, then `gemini-3-flash-preview`. NVIDIA defaults to `nvidia/nemotron-3-ultra-550b-a55b`, then `nvidia/nemotron-3.5-lightning-30b-a3b`.
- **Last fallback is the rules.** If no model answers, or a key is missing, the tool prints the reason and still produces the rule-based result.
- With `--ai`, the content of your input file is sent to the provider you choose. Do not use it on confidential project data without approval.
- The checks catch invented quotes and figures. They do not catch a real quote that is misread, so review AI rows before acting on them.

## Limits

- The inputs here are illustrative sample data.
- The rules are deliberately simple so they can be explained and tuned. They support a project manager's judgment and do not replace it.
- The meeting, risk and lessons-learned tools match patterns in text, so they miss items phrased in unusual ways. Read the source once before sending the result.
- The earned value and capacity figures are only as good as the percent complete and allocations entered.
