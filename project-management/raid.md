# RAID register

Status on 23 December 2026. Score is probability times impact, each 1 to 5.

## Risks

| ID | Risk | P | I | Score | Response | Owner | Status |
|---|---|---|---|---|---|---|---|
| R1 | The portfolio claims more than the evidence supports | 3 | 5 | 15 | Every figure carries an evidence class; no figure without a run | Owner | Controlled |
| R2 | The owner cannot explain every part of the code in an interview | 4 | 4 | 16 | Rules are written out in `tools/README.md` and `app/README.md`; the owner reviews three tools in depth first | Owner | Open |
| R3 | API keys are published with the repository | 2 | 5 | 10 | Keys live in a git-ignored file; the repository was checked before its first push | Owner | Controlled |
| R4 | A free AI tier changes or ends | 3 | 3 | 9 | Four providers behind one interface, with model fallback; every tool works without AI | Owner | Controlled |
| R5 | Free tiers use prompts to improve the provider's products | 4 | 3 | 12 | Sample data only; README warns against confidential data with `--ai` | Owner | Accepted |
| R6 | The question set is too small to judge quality | 4 | 3 | 12 | Sample-size rule in the gate; grow the set and add projects | Owner | Open |
| R7 | Model answers turn out worse than retrieval alone | 3 | 3 | 9 | Compare on the same questions before choosing | Owner | Open |
| R9 | Retrieval does not generalise: every development question passes, 5 of 8 held-out answerable questions do | 4 | 4 | 16 | Do not tune on the held-out set; write a larger one; consider an optional semantic-search experiment | Owner | Open |
| R10 | Evaluation code counts something it should not, again | 2 | 5 | 10 | Each reply records its path; regression tests for both faults found; consistency tests on published figures | Owner | Mitigated |
| R11 | Nothing can be approved, because no independent question set exists | 5 | 3 | 15 | Intended. Someone other than the builder writes and reviews about 100 questions; they are sealed before the candidate is frozen | Owner | Open |
| R13 | A model answers a question it should decline by substituting a nearby fact, with a real citation | 4 | 4 | 16 | Detected by scoring and a gate check; prompt rule added; human review of every restricted question a model answers (AI-FND-002) | Owner | Open |
| R12 | The provider serves a different model under the same name, or a fallback answers | 3 | 4 | 12 | The model that answered is recorded for every reply; development, regression and independent runs must match; the configured models are part of the candidate | Owner | Open |
| R8 | Two public repositories give different job titles for the same role | 4 | 4 | 16 | Decide one title and correct the other repository | Owner | Open |

## Assumptions

- Recruiters and hiring managers will open a website before they open code.
- Keyword search is adequate for a few dozen short documents.
- The owner will run the model evaluation before describing the assistant's answer quality to anyone.

## Issues

| ID | Issue | Status |
|---|---|---|
| I1 | Unanswerable questions are declined 18 of 20 times, below the 95% target | Closed 23 Dec: 20 of 20 on the development questions after the retrieval changes (ADR-002) |
| I2 | No model answers evaluated | Closed 23 Dec: two providers evaluated twice, with human review |
| I6 | Response time is over the 5-second limit for both providers | Open: see the second model evaluation |
| I7 | No independent question set exists | Open: blocks any approval (R11) |
| I3 | OpenAI account has no API credit | Closed: provider not used |
| I4 | Token Harbor account cannot pay for the chosen model | Closed: provider not used |
| I5 | Gemini's main model was repeatedly busy | Mitigated: automatic fallback to a second model |

## Dependencies

- Model evaluation depends on API keys that exist only on the owner's PC.
- The provider decision depends on the model evaluation and, for response time, on the provider's free-tier quota and availability at the time of the run.
- Publishing depends on the owner's review of every page.
