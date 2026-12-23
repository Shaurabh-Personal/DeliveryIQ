# Retrieval experiment

Generated 2026-12-23T18:31:13+05:30 by `python app/retrieval_experiment.py` (app version 0.6.0). Every version was run on the same documents, the same questions and the same scoring rules. No AI provider was called.

| Version | What it is | Status |
|---|---|---|
| V1 `baseline` | First keyword retrieval | Measured |
| V2 `improved` | Improved keyword retrieval (in use) | Measured |
| V3 `hybrid` | Keyword and meaning-based, fused (optional) | Not evaluated: optional package sentence-transformers is not available (ModuleNotFoundError) |

## Development questions

These questions were in view while V2 was being built, so V2's score here is not independent evidence.

| Measure | V1 | V2 |
|---|---|---|
| Evidence found (answerable) | 28 of 30 (93%) | 30 of 30 (100%) |
| Recall@3 | 30 of 30 (100%) | 30 of 30 (100%) |
| Recall@5 | 30 of 30 (100%) | 30 of 30 (100%) |
| Unanswerable declined | 18 of 20 (90%) | 20 of 20 (100%) |
| Guest searches that returned restricted passages | 0 | 0 |
| Median time per question | 0.11 ms | 0.10 ms |

## Regression questions (formerly held out)

These were not looked at while V1 and V2 were built. They have since been used to study the evidence rule, so they no longer count as independent. The set is small: one question is more than ten percentage points.

| Measure | V1 | V2 |
|---|---|---|
| Evidence found (answerable) | 5 of 8 (62%) | 5 of 8 (62%) |
| Recall@3 | 8 of 8 (100%) | 8 of 8 (100%) |
| Recall@5 | 8 of 8 (100%) | 8 of 8 (100%) |
| Unanswerable declined | 5 of 6 (83%) | 6 of 6 (100%) |
| Guest searches that returned restricted passages | 0 | 0 |
| Median time per question | 0.10 ms | 0.09 ms |

## Overhead

| Version | Time to index the documents | Extra to install |
|---|---|---|
| V1 | 3 ms | nothing |
| V2 | 3 ms | nothing |

## Not measured here

- End-to-end answer correctness. That needs a model run: `python app/evaluate.py run --ai <provider>`.
- V3. To measure it on your own computer: `pip install sentence-transformers`, then run this script again. Its evidence threshold has not been tuned, so treat a first result as a starting point.

A caution on recall: it checks that the expected content appears somewhere in the top passages taken together. It does not establish that one passage alone supports a complete answer.

## Reading the result

Recall@5 against "evidence found" separates two different failures. Where Recall@5 is high and evidence found is lower, the right passage was retrieved and the assistant declined anyway: the evidence rule is too strict for that wording. Where Recall@5 is itself low, the passage was never found, and only a different retrieval method can help.
