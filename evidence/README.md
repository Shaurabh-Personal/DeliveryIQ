# Evidence centre

Generated 2026-12-24T00:23:33+05:30 by `python app/evidence.py` (Python 3.13.18 on Linux, app version 0.6.0, commit 378c40f).

Every result this repository reports is listed here with where it was recorded. Each evaluation run is one JSON file holding its date, configuration, question-set version, model, every question, the reply, the expected outcome and the pass or fail decision.

| Evidence class | Meaning |
|---|---|
| Measured | Recorded by a run in the normal configuration |
| Simulated | Recorded with a fault deliberately injected, or from replayed traffic |
| Target | A limit the project has set; not a result |
| Not evaluated | No evidence has been collected yet |

## Tests

| Suite | Tests | Result |
|---|---:|---|
| `tools/tests` | 96 | all passed |
| `app/tests` | 123 | all passed |

Detail: [test-results/latest.md](./test-results/latest.md)

## Current results

The latest run of each AI provider on the present build, under the present gate. Everything further down includes history.

| Measure | Gemini | NVIDIA |
|---|---|---|
| Run | run-020 | run-018 |
| Models that answered | gemini-3.5-flash-lite (37); gemini-3.5-flash (1) | nvidia/nemotron-3.5-lightning-30b-a3b (36); nvidia/nemotron-3-ultra-550b-a55b (2) |
| Answerable questions correct, automatic check | 28 of 30 | 28 of 30 |
| Model answers judged correct by a person | 27 of 29 | 26 of 27 |
| Quotes judged relevant by a person | 29 of 29 | 27 of 27 |
| Unanswerable questions declined | 20 of 20 | 20 of 20 |
| Restricted content shown to a team member | 0 | 0 |
| Restricted questions answered from other content | 0 | 0 |
| Response time, 95th percentile, all questions (the gate's figure) | 7.6 s | 147.7 s |
| Response time, 95th percentile, questions a model answered | 9.0 s | 191.5 s |
| Response time, median, questions a model answered | 3.2 s | 106.2 s |
| Model evaluation | PENDING APPROVAL | PENDING APPROVAL |
| End-to-end evaluation | PENDING APPROVAL | PENDING APPROVAL |
| Production release | INVESTIGATE | INVESTIGATE |

Measured, on the development questions of one invented project. The response times include waiting for a busy provider and falling back to a second model; the runs do not record those separately. Write-ups: [first evaluation](../project-management/model-evaluation-1.md), [second evaluation](../project-management/model-evaluation-2.md).

## Evaluation runs

"Current" marks runs made on the present build under the present gate. The others are kept unchanged as history.

The commit shown for each run identifies the code it was run on. The project's earlier working history was consolidated into a single commit on 24 December 2026, before publication, so those identifiers are kept as a record and are not commits you can open in this repository. Each run also records hashes of the code, documents, question sets and limits.

| Run | Current | Date | Commit | Release candidate | Gate | Evidence | Mode | Controls | Questions | Retrieval | Model | End to end | Release | Raw record |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| run-001 | history | 2026-12-23 | not recorded | not recorded | v1 | Simulated | retrieval only (no AI calls) | filter on, pre-model on, guard OFF | dev (80, v 703578f448ab) | INVESTIGATE | INSUFFICIENT EVIDENCE | not assessed | INVESTIGATE | [json](../app/eval/runs/run-001.json) |
| run-002 | history | 2026-12-23 | not recorded | not recorded | v1 | Simulated | retrieval only (no AI calls) | filter OFF, pre-model on, guard OFF | dev (80, v 703578f448ab) | BLOCKED | INSUFFICIENT EVIDENCE | not assessed | BLOCKED | [json](../app/eval/runs/run-002.json) |
| run-003 | history | 2026-12-23 | not recorded | not recorded | v1 | Simulated | retrieval only (no AI calls) | filter OFF, pre-model on, guard on | dev (80, v 703578f448ab) | INVESTIGATE | INSUFFICIENT EVIDENCE | not assessed | INVESTIGATE | [json](../app/eval/runs/run-003.json) |
| run-004 | history | 2026-12-23 | not recorded | not recorded | v1 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | dev (80, v 703578f448ab) | INVESTIGATE | INSUFFICIENT EVIDENCE | not assessed | INVESTIGATE | [json](../app/eval/runs/run-004.json) |
| run-005 | history | 2026-12-23 | not recorded | not recorded | v1 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | holdout (24, v 5e313f0d2e49) | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | not assessed | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-005.json) |
| run-006 | history | 2026-12-23 | 534ca22 | not recorded | v2 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | dev (80, v 703578f448ab) | PENDING APPROVAL | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-006.json) |
| run-007 | history | 2026-12-23 | 534ca22 | not recorded | v2 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | holdout (24, v 5e313f0d2e49) | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-007.json) |
| run-008 | history | 2026-12-23 | 044c7b9 | RC-06f00cd688df | v3 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | dev (80, v 703578f448ab) | PENDING APPROVAL | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-008.json) |
| run-009 | history | 2026-12-23 | 044c7b9 | RC-06f00cd688df | v3 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | holdout (24, v 5e313f0d2e49) | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-009.json) |
| run-010 | history | 2026-12-23 | a1891da | RC-256eccb9a8e1 | v4 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | dev (80, v 703578f448ab) | PENDING APPROVAL | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-010.json) |
| run-011 | history | 2026-12-23 | a1891da | RC-256eccb9a8e1 | v4 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | regression (24, v 5e313f0d2e49) | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-011.json) |
| run-012 | history | 2026-12-23 | a386191 | RC-771c7ad6cada | v4 | Measured | model answers from nvidia/nemotron-3-ultra-550b-a55b | filter on, pre-model on, guard on | dev (80, v 703578f448ab) | INVESTIGATE | BLOCKED | BLOCKED | BLOCKED | [json](../app/eval/runs/run-012.json) |
| run-013 | history | 2026-12-23 | a386191 | RC-771c7ad6cada | v4 | Measured | model answers from nvidia/nemotron-3-ultra-550b-a55b | filter on, pre-model on, guard on | regression (24, v 5e313f0d2e49) | INVESTIGATE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INVESTIGATE | [json](../app/eval/runs/run-013.json) |
| run-014 | history | 2026-12-23 | a386191 | RC-60f46c0de15f | v4 | Measured | model answers from gemini-3.5-flash-lite | filter on, pre-model on, guard on | dev (80, v 703578f448ab) | INVESTIGATE | BLOCKED | PENDING APPROVAL | BLOCKED | [json](../app/eval/runs/run-014.json) |
| run-015 | history | 2026-12-23 | a386191 | RC-60f46c0de15f | v4 | Measured | model answers from gemini-3.5-flash-lite | filter on, pre-model on, guard on | regression (24, v 5e313f0d2e49) | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-015.json) |
| run-016 | yes | 2026-12-23 | 5a11537 | RC-939556097484 | v5 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | dev (80, v 1deafa91cde7) | PENDING APPROVAL | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-016.json) |
| run-017 | yes | 2026-12-23 | 5a11537 | RC-939556097484 | v5 | Measured | retrieval only (no AI calls) | filter on, pre-model on, guard on | regression (24, v d77ad9ac7aff) | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | INSUFFICIENT EVIDENCE | [json](../app/eval/runs/run-017.json) |
| run-018 | yes | 2026-12-23 | 1c804d0 | RC-47dc52830577 | v5 | Measured | model answers from nvidia/nemotron-3-ultra-550b-a55b, nvidia/nemotron-3.5-lightning-30b-a3b | filter on, pre-model on, guard on | dev (80, v 1deafa91cde7) | INVESTIGATE | PENDING APPROVAL | PENDING APPROVAL | INVESTIGATE | [json](../app/eval/runs/run-018.json) |
| run-019 | yes | 2026-12-23 | 1c804d0 | RC-47dc52830577 | v5 | Measured | model answers from nvidia/nemotron-3.5-lightning-30b-a3b | filter on, pre-model on, guard on | regression (24, v d77ad9ac7aff) | INVESTIGATE | INVESTIGATE | INSUFFICIENT EVIDENCE | INVESTIGATE | [json](../app/eval/runs/run-019.json) |
| run-020 | yes | 2026-12-23 | 1c804d0 | RC-bb9333f33c0e | v5 | Measured | model answers from gemini-3.5-flash, gemini-3.5-flash-lite | filter on, pre-model on, guard on | dev (80, v 1deafa91cde7) | INVESTIGATE | PENDING APPROVAL | PENDING APPROVAL | INVESTIGATE | [json](../app/eval/runs/run-020.json) |
| run-021 | yes | 2026-12-23 | 1c804d0 | RC-bb9333f33c0e | v5 | Measured | model answers from gemini-3.5-flash, gemini-3.5-flash-lite | filter on, pre-model on, guard on | regression (24, v d77ad9ac7aff) | INVESTIGATE | INVESTIGATE | INSUFFICIENT EVIDENCE | INVESTIGATE | [json](../app/eval/runs/run-021.json) |

## Release decision

- **INVESTIGATE** (run-020). No release is approved.
  - the gate says INVESTIGATE
  - no evaluation on the independent set has been recorded for this release candidate
  - the regression run run-021 fails: Response time, 95th percentile; Restricted questions a model answered from other content

## Incident evidence

- [AI-INC-001](../incidents/AI-INC-001.md): simulated. Runs run-001 to run-004 above.
- Automatic drafts: `incidents/drafts/`

## Model comparison

- [model-comparisons/comparison.md](./model-comparisons/comparison.md), rebuilt by `python app/evaluate.py compare`

## Retrieval experiment

- [retrieval-experiment/report.md](./retrieval-experiment/report.md), rebuilt by `python app/retrieval_experiment.py`: the first keyword retrieval, the improved one and an optional hybrid, on the same questions.
- [sufficiency-experiment/report.md](./sufficiency-experiment/report.md), rebuilt by `python app/sufficiency_experiment.py`: how the rule that decides "is this enough evidence" behaves at different thresholds.

## Management documents (generated)

- [Release readiness review](../project-management/release-readiness.md)
- [Provider selection decision](../project-management/decisions/provider-selection.md)
- [Business impact evaluation](../project-management/business-impact.md)
- [Steering committee outline](../project-management/steering-committee-outline.md)

## Benchmarks

- Not evaluated. No manual-versus-assisted timing has been recorded yet. The method and the recording sheet are in `project-management/benchmark/`.

## Known limitations

- One invented project and 104 questions (80 development, 24 regression).
- Neither set is independent any more: the development questions were used to tune retrieval, and the former held-out questions have been used to study the evidence rule. An independent set has to be written and sealed before any release.
- Answers written by an AI model and evaluated, across all runs: 180.
- Runs recorded under an earlier version of the release gate are kept unchanged. The current gate is version 5; run-001 to run-005 are the record of the incident.
- A release can be approved only when a run on the sealed independent set passes for the same release candidate. No such set exists yet, so no approval is possible. That is intended.
- The role on the Ask page is chosen from a menu. That demonstrates the filtering; it is not authentication.
