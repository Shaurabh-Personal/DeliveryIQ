# Changelog

Technical changes by version. The reasons behind them, and what was deferred, are in the project's [change log](./project-management/change-log.md) and [decision log](./project-management/decision-log.md). All versions are dated 23 December 2026 unless noted; the tools were first built on 21 and 22 December.

## 0.6.0

After the first evaluation with real models.

- Quote check matches through Markdown markup and typography. Correctly copied quotes had been rejected.
- Sixteen expected-content rules accept equivalent number, date and word forms.
- A restricted question that a model answers from other content is a failed case, with its own gate check (AI-FND-002). One prompt rule added.
- Rejected answers are recorded for diagnosis. `--pace` option for provider quotas.
- Published documents no longer depend on the model names in one computer's `.env`.
- Review page returns to the card just saved.

## 0.5.0

- Release status is decided per release candidate: a newer failed run suspends an approval.
- The configured models, fallback order, endpoint and instructions are part of the candidate's identity.
- An approval is bound to every answer, quote, outcome and review in its runs.
- Provider recommendation can be "neither".
- Three question sets: development, regression and a sealed independent set, with a tool to validate, seal and open it.
- Evidence-sufficiency experiment. Benchmark refuses a productivity claim when quality fell or was not scored.
- Management documents generated from the evidence.

## 0.4.0

- Release-candidate identifier on every run. Approval needs passing independent evidence and expires when its evidence changes.
- Human judgement of citation relevance is a gate check; reviews follow a predefined sample and keep a history.
- Retrieval profiles: the first version kept as a baseline, the improved one in use, an optional hybrid.
- Paired benchmark trials with quality scores. An intermittent test fixed.

## 0.3.0

- Each reply records the path it took; a model is judged only on replies it wrote.
- The gate checks that the question set covers every mandatory category, checks provider availability, and requires human review.
- Retrieval: heading weighting, superseded-version demotion, wider filler-word list, light stemming, missing-term detection.
- README and website figures generated from evidence, with tests that fail when they disagree.
- Review page, benchmark recording, three guided journeys, five decision scenarios.

## 0.2.0

First version in this repository.

- Ten project management tools with a shared AI layer (retries, model fallback, quote and figure checks).
- DeliveryIQ web app: dashboard, reports, document assistant with three access controls.
- Evaluation with 80 development and 24 held-out questions, a split release gate and evidence classes.
- Usage log with feedback and alerts. Simulated incident AI-INC-001.
- Project management workspace and the generated website.
