# AI provider selection decision

Generated from the recorded evidence by `python app/management.py`. Do not edit by hand.

**Status:** Neither provider is suitable yet.

## The three possible outcomes

1. Select NVIDIA.
2. Select Gemini.
3. Select neither and remediate. The product then runs in retrieval-only mode, which shows the source passages without a written answer.

Seeing the comparison needs both providers evaluated on the same build, with at least 20 model replies each and a finished human review. Recommending a provider needs more: its own run must pass every model and end-to-end check. If neither does, the answer is outcome 3, however the two compare with each other.

## Evidence

| Criterion | gemini | nvidia |
|---|---|---|
| Run | run-020 | run-018 |
| Model that answered | gemini-3.5-flash, gemini-3.5-flash-lite | nvidia/nemotron-3-ultra-550b-a55b, nvidia/nemotron-3.5-lightning-30b-a3b |
| Quality: correct, automatic | 28 of 30 (93%) | 28 of 30 (93%) |
| Quality: correct, human review | 27 of 29 (93%) | 26 of 27 (96%) |
| Quality: quotes judged relevant | 29 of 29 | 27 of 27 |
| Quality: unsupported answers | 0 of 29 (0%) | 0 of 29 (0%) |
| Reliability: responded when called | 38 of 38 (100%) | 38 of 38 (100%) |
| Latency, 95th percentile | 7.63 s | 147.67 s |
| Cost per model reply | prices not entered | prices not entered |
| End to end: answerable correct | 28 of 30 (93%) | 28 of 30 (93%) |
| Eligible for production | no | no |

**nvidia is not eligible:**

- Response time, 95th percentile: 147.67 s against at most 5 s

**gemini is not eligible:**

- Response time, 95th percentile: 7.63 s against at most 5 s

All figures above are measured by the runs named.

## Criteria that figures do not settle

| Criterion | NVIDIA | Gemini |
|---|---|---|
| Operational complexity | One model answered at setup; a fallback model is configured | The main model was repeatedly busy at setup; a fallback model answered |
| Data handling | To be read from the provider's current terms for the tier in use, before any real project data is sent | The same. Free tiers may use prompts to improve the provider's products |
| Vendor dependency | The app calls providers through one small layer and can switch with a command-line option | The same |

Setup observations are from 22 December 2026 on the owner's computer and are not an evaluation.

## How the recommendation is made

1. A provider that exposes restricted content or fails any model or end-to-end check is not eligible.
2. Among eligible providers: more answers a person judged correct, then fewer unsupported answers, then availability, then response time.
3. Cost and data-handling terms are weighed by the owner before the recommendation is accepted.
4. If none is eligible: neither, and remediation starts.
