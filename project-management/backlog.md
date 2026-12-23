# Work breakdown and backlog

Status on 23 December 2026. Priority order within each section.

## Done

| Area | Item |
|---|---|
| Tools | Status report, meeting actions, risk register, scope change |
| Tools | Earned value, capacity planner, dependency map, estimate calibration, lessons learned, control room |
| AI layer | Four providers behind one interface, retries, model fallback, key file, setup check |
| AI checks | Quote check, figure check, cross-check between two providers, verified staffing moves |
| App | Dashboard, reports, Ask, evaluation page, operations page, incident page |
| Access control | Search filter, pre-model check, output guard, each switchable for testing |
| Evaluation | 80 development and 24 held-out questions, split gate, sample-size rule, evidence classes |
| Monitoring | Usage log, feedback, alerts, replay of simulated traffic |
| Evidence | Evidence centre, recorded runs, incident review AI-INC-001 |
| Website | Static site built from the repository, two interactive decision pages |

## Done since the first issue of this backlog

| Item | Evidence |
|---|---|
| Owner ran everything on a clean copy on Windows | Both test suites passed on the owner's computer, 23 December 2026 |
| Real model answers evaluated with NVIDIA and with Gemini, twice, with human review | run-012 to run-015 and run-018 to run-021; [first](./model-evaluation-1.md) and [second](./model-evaluation-2.md) write-ups |
| Provider decision recorded | "Neither yet", in [decisions/provider-selection.md](./decisions/provider-selection.md) |
| Declining of unanswerable questions improved | 20 of 20 on the development questions, 6 of 6 on the regression questions (ADR-002) |

## Next (in this order)

| # | Item | Why now | Needs |
|---|---|---|---|
| 1 | Independent question set, written and reviewed by someone other than the builder, then sealed | No release can be approved without it | Another person; [process](./independent-evaluation.md) |
| 2 | Benchmark, starting with five pairs of the weekly stakeholder report | No benefit is evidenced yet | A stopwatch; ten input files are in `benchmark/inputs/` |
| 3 | One batch of queued evaluation fixes, then a final run of the frozen candidate | See the queue below | Items 1 and the owner's decisions |
| 4 | Response time: limit stays at 5 seconds (D-34); set `PM_NVIDIA_MODEL` in `.env` to try the faster model first; record retries separately | The only failing check in the second evaluation | Next evaluation |
| 5 | Repeat the incident runs with a real model | The pre-model check has only met a stand-in | API keys, invented documents only |
| 6 | Record the 90-second demonstration | Communication is part of the role | [Script](./demo-script.md) |

## Later

| Item | Reason deferred |
|---|---|
| Second and third invented project; 200 questions | More questions on one project add less than a second project would; needs new documents |
| Stakeholder communication centre | Useful, but adds a feature before the evidence is in |
| Two more invented projects (banking modernisation, SaaS migration) and about 300 questions split into development, validation and final sets | Several days of careful writing; labelled as simulated domains |
| Semantic retrieval comparison on the same question sets | Optional experiment; needs an embedding model |
| Provider selection matrix with adjustable weights | Needs measured provider figures first |
| Product roadmap case study | Needs facts about that product from the owner |
| Embeddings-based search | See ADR-002 for the conditions that would justify it |
| Demo recordings | The owner records these |

## Queued for the next build (one batch, before the candidate is frozen)

Each of these changes the evaluation code or rules, so each makes a new release candidate. They are held and made together.

| Item | Source |
|---|---|
| Quote check: accept a quote that includes the heading line shown above the passage | Second model evaluation, A27 |
| Expected-content rule for A25: accept the figures without the acronyms | Second model evaluation |
| Record retries and waiting separately from model time | Second model evaluation |
| Response-time limit: decided, stays at 5 seconds (D-34) | Done |
