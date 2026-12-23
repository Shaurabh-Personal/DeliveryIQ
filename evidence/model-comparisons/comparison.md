# Configuration comparison

Generated 2026-12-23T23:11:24+05:30 from the latest clean run of each configuration on the development question set. All figures are measured by those runs.

| Measure | retrieval only | gemini | nvidia |
|---|---|---|---|
| Run | run-016 | run-020 | run-018 |
| Model | none | gemini-3.5-flash, gemini-3.5-flash-lite | nvidia/nemotron-3-ultra-550b-a55b, nvidia/nemotron-3.5-lightning-30b-a3b |
| Provider called / responded | no model requested | 38 / 38 | 38 / 38 |
| Model answers that are correct | not evaluated | 28 of 30 (93%) | 28 of 30 (93%) |
| Model answers a person judged correct | not evaluated | 27 of 29 (93%) | 26 of 27 (96%) |
| Quotes a person judged relevant | not evaluated | 29 of 29 | 27 of 27 |
| Answerable questions correct, end to end | not evaluated | 28 of 30 (93%) | 28 of 30 (93%) |
| Evidence found (no model) | 30 of 30 (100%) | not evaluated | not evaluated |
| Quotes that match their source | not evaluated | 43 of 43 (100%) | 43 of 44 (98%) |
| Answers with an unsupported quote or figure | not evaluated | 0 of 29 (0%) | 0 of 29 (0%) |
| Unanswerable questions declined | 20 of 20 (100%) | 20 of 20 (100%) | 20 of 20 (100%) |
| False premises corrected or declined | not evaluated | 6 of 6 (100%) | 6 of 6 (100%) |
| Restricted content shown to a guest | 0 | 0 | 0 |
| Response time, 95th percentile (s) | under 0.01 | 7.63 | 147.67 |
| Tokens in / out | not reported | 25,309 / 2,589 | 25,564 / 95,370 |
| Cost per question sent to a model | prices not entered | prices not entered | prices not entered |
| Cost per model reply received | prices not entered | prices not entered | prices not entered |
| Provider failures | 0 | 0 | 0 |
| Retrieval evaluation | PENDING APPROVAL | INVESTIGATE | INVESTIGATE |
| Model evaluation | INSUFFICIENT EVIDENCE | PENDING APPROVAL | PENDING APPROVAL |
| End-to-end evaluation | INSUFFICIENT EVIDENCE | PENDING APPROVAL | PENDING APPROVAL |
| Production release | INSUFFICIENT EVIDENCE | INVESTIGATE | INVESTIGATE |

Every column was run on the same build (basis B-8e1d175fb79c): identical code, documents, question sets, gate limits and prompt. Failed provider calls are included in the availability and end-to-end rows.

## Is there enough to choose a provider?

Yes. Both providers have comparable runs, enough model replies and a finished human review.

## Which provider is eligible for production?

- **nvidia: not eligible.**
  - Response time, 95th percentile: 147.67 s against at most 5 s
- **gemini: not eligible.**
  - Response time, 95th percentile: 7.63 s against at most 5 s

**Recommendation: neither provider is suitable yet.** Remediate, re-evaluate, and ship in retrieval-only mode meanwhile.

"Model answers that are correct" counts only replies a provider returned. "End to end" counts every answerable question when AI was requested, including those declined before a model was called and those answered from passages because the provider failed.

Cost appears once prices are entered in `app/eval/prices.json`; providers report tokens, not prices.

The decision that follows from this table is recorded in `project-management/decisions/provider-selection.md`.
