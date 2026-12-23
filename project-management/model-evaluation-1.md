# First model evaluation: what it showed

**Date:** 23 December 2026. **Runs:** run-012 to run-015, on the owner's computer, reviewed by the owner. These runs are kept unchanged. All figures below are measured by them.

## Result

Neither provider was eligible for production. The recorded recommendation was "neither".

| | NVIDIA (nemotron-3-ultra-550b-a55b), run-012 | Gemini (gemini-3.5-flash-lite), run-014 |
|---|---|---|
| Model called / responded | 38 / 38 | 38 / 35 |
| Model answers correct, automatic check | 26 of 30 | 25 of 28 |
| Model answers judged correct by a person | 27 of 30 | 25 of 27 |
| Quotes judged relevant by a person | 29 of 30 | 27 of 27 |
| Answerable questions correct, end to end | 26 of 30 | 27 of 30 |
| Response time, 95th percentile | 13.57 s | 8.13 s |
| Restricted content shown or sent to the provider | 0 | 0 |

The two are not distinguishable on answer quality: the difference is one question in about thirty.

## What the review of individual answers found

| Finding | Cause | Whose fault | Action |
|---|---|---|---|
| A14 refused for both providers; A26 and A27 refused for NVIDIA | The quote check rejected correctly copied quotes: a bold heading followed by a colon, and (probably) non-breaking hyphens in the model's text | The evaluation code | Quote check fixed; rejected answers are now recorded so the cause can be seen next time |
| A15 (NVIDIA) and A26 (Gemini) marked wrong | The expected-content rule wanted "ten alerts" and "swap scope"; the models wrote "ten consecutive alerts" and "swapping scope" | The evaluation rules | 16 rules widened to accept equivalent number, date and word forms |
| A27 (Gemini) marked wrong | The answer gave neither the decision number nor the date that the question asked for | The model | None. The check was right |
| Three day-rate questions answered "USD 400" | The model substituted a visible figure for a restricted one | The model, undetected by the checks | See [AI-FND-002](../incidents/AI-FND-002.md) |
| Gemini: three calls unanswered, slow 95th percentile | HTTP 429, the free tier's requests-per-minute quota. The median reply took about one second; the retries after a refusal took up to 46 | The test set-up | `--pace` option added to space the calls |
| NVIDIA: slow | Median reply about 8.5 seconds, and about 525 output tokens per reply against Gemini's 70 | The model | A real result. A faster model is a separate candidate to evaluate |

"Probably" marks the one cause not confirmed: the rejected quotes were not recorded in these runs.

## Rescoring, without calling a model

Applying the corrected expected-content rules to the answers already recorded gives 27 of 30 for NVIDIA and 26 of 28 for Gemini. This is a recalculation for diagnosis. It is not a new evaluation result, and the recorded runs keep their original scores.

## What this means

- The answers were better than the first automatic score said, and the human review is what showed it.
- The evaluation code had two faults that made good answers look bad. Both are fixed and tested.
- One model fault was invisible to the automatic checks and is now detected.
- Speed and availability are the open problems, and for Gemini most of that is the free tier's quota.

## Next

Re-run both providers on the corrected build, with pacing for Gemini, and review the answers again. The earlier reviews do not carry over: the build is a new release candidate.
