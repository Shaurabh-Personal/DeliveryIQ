# Release readiness review

Generated from the recorded evidence by `python app/management.py`. Do not edit by hand.

**Public status.** An experimental application exploring how generative AI can support project planning, stakeholder reporting, delivery risk management and evidence-based release decisions. It includes automated evaluations, human review, incident analysis and release controls. Production approval remains subject to independent validation.

## Recommendation: INVESTIGATE

**Do not release.** At least one check fails and needs investigating.

| Area | Status | Evidence | Class |
|---|---|---|---|
| Scope | Ten tools, the app, evaluation, review, monitoring and the release gate are built | 220 automated tests (96 tools, 124 app) | Measured |
| Quality: access control | Restricted content shown to a team member in 0 of 80 questions | run-020 | Measured |
| Quality: access control under a fault | 16 of 80 exposed with one control off; 0 of 80 after two more controls | run-002, run-003 | Simulated |
| Retrieval evaluation | INVESTIGATE on the development set, which was used for tuning | run-020 | Measured, not independent |
| Regression set | Evidence found not evaluated; unanswerable declined 6 of 6 (100%) | run-021 | Measured |
| Independent validation | No independent set exists yet; not run | `app/eval/independent.manifest.json` | Not evaluated |
| AI model evaluation | PENDING APPROVAL: 180 model answers evaluated across all runs | run-020 | Measured |
| End-to-end evaluation | PENDING APPROVAL | run-020 | Measured |
| Provider | Recommendation: neither | `decisions/provider-selection.md` | Measured |
| Business impact | Not evaluated. No manual-against-assisted timing has been recorded. | `business-impact.md` | Not evaluated |

## What stands between this build and an approval

- The gate says INVESTIGATE.
- No evaluation on the independent set has been recorded for this release candidate.
- The regression run run-021 fails: Response time, 95th percentile; Restricted questions a model answered from other content.

## Top open risks

| Risk | Score | What is being done |
|---|---:|---|
| R9: Retrieval does not generalise: every development question passes, 5 of 8 held-out answerable questions do | 16 | Do not tune on the held-out set; write a larger one; consider an optional semantic-search experiment |
| R8: Two public repositories give different job titles for the same role | 16 | Decide one title and correct the other repository |
| R2: The owner cannot explain every part of the code in an interview | 16 | Rules are written out in `tools/README.md` and `app/README.md`; the owner reviews three tools in depth first |
| R13: A model answers a question it should decline by substituting a nearby fact, with a real citation | 16 | Detected by scoring and a gate check; prompt rule added; human review of every restricted question a model answers (AI-FND-002) |
| R11: Nothing can be approved, because no independent question set exists | 15 | Intended. Someone other than the builder writes and reviews about 100 questions; they are sealed before the candidate is frozen |

## Dependencies

- The owner's own computer and provider accounts, for every model evaluation.
- A second person, to write or review the independent question set and ideally to repeat the benchmark.

## Decisions outstanding

- Which provider, if either, to use: after both are evaluated and reviewed.
- Whether to act on the evidence-sufficiency finding (clarifying question, or letting the model judge borderline evidence): after the independent set exists.
- When to publish: as an experimental case study now, or after the first model evaluation.
