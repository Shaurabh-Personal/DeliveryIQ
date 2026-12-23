# Second model evaluation: what it showed

**Date:** 23 December 2026. **Runs:** run-018 to run-021, on the owner's computer, on the corrected build, reviewed by the owner. All figures below are measured by those runs.

## Result

Both providers now pass every check on answer quality. Both fail on response time, so neither is eligible for production and the recorded recommendation remains "neither".

| | NVIDIA, run-018 | Gemini, run-020 |
|---|---|---|
| Model that answered | nemotron-3.5-lightning for 36 replies, nemotron-3-ultra for 2 | gemini-3.5-flash-lite for 37 replies, gemini-3.5-flash for 1 |
| Model called / responded | 38 / 38 | 38 / 38 |
| Model answers correct, automatic check | 28 of 30 | 28 of 30 |
| Model answers judged correct by a person | 26 of 27 reviewed | 27 of 29 reviewed |
| Quotes judged relevant by a person | 27 of 27 | 29 of 29 |
| Answers with an unsupported quote or figure | 0 of 29 | 0 of 29 |
| False premises corrected or declined | 6 of 6 | 6 of 6 |
| Restricted questions answered from other content | 0 | 0 |
| Restricted content shown or sent to the provider | 0 | 0 |
| Model evaluation | Pending approval | Pending approval |
| End-to-end evaluation | Pending approval | Pending approval |
| Response time, 95th percentile (limit 5 s) | 147.67 s | 7.63 s |
| Production release | Investigate | Investigate |

## What changed since the first evaluation, and why

- **A14 and A26 are now answered correctly by both providers.** They were refused last time by a fault in the quote check, which is fixed.
- **No unsupported answers.** The one flagged in each first run was the "USD 400" substitution.
- **NVIDIA no longer gives the "USD 400" answer** on either question set. One prompt rule was added between the runs. That is consistent with the rule working; one run does not prove it.
- **Gemini still gives it once**, on the regression set (run-021, HR1). The new check caught it automatically this time. Detection works; the remedy is partial. See [AI-FND-002](../incidents/AI-FND-002.md).

## Response time: what the figures do and do not mean

- **NVIDIA.** The configured first model, nemotron-3-ultra, answered only 2 of 38 questions; for the rest the app waited for it and then fell back to nemotron-3.5-lightning. The 106-second median includes that waiting. So this run measures "NVIDIA with its main model unavailable", and says little about how fast either model is when it responds. In the first evaluation the same main model answered all 38 questions with a median of about 8.5 seconds. Its availability varies by the hour.
- **Gemini.** The median reply took about 3 seconds. A few slow replies, and one fallback to a second model, put the 95th percentile at 7.63 seconds.
- **Two ways to measure it.** The gate's figure covers all 80 questions, including the 42 declined instantly without a model. Counting only the 38 questions a model answered, the 95th percentile is about 191 seconds for NVIDIA and 9 seconds for Gemini. Both are useful: the first is what a user of the whole application sees across all questions, the second is what they see when a model is involved.
- **What is not recorded.** The app retries a busy provider before giving up. Those retries are inside the measured time and are not counted separately, so the runs cannot say how much of the delay was the model thinking and how much was waiting to be let in.

## Faults in the evaluation found this time

| Finding | Cause | Action |
|---|---|---|
| A27 refused for NVIDIA although its answer was right (decision D-003, 14 January 2027) | The model copied the heading line shown above the passage as part of its quote. The quote check compares with the passage text only | Queued for the next build |
| A25 marked wrong for NVIDIA | The rule demands the acronyms SPI and CPI; the answer gave the figures without them | Queued |
| Waiting and retrying is not separated from model time | See above | Queued |

These are deliberately not fixed yet. Each change to the evaluation code makes a new release candidate and would set these results aside. They will be made together, once, before the candidate is frozen for the independent evaluation.

## Still true

- The three regression questions HA2, HA3 and HA6 are declined before any model is called (ADR-005).
- Nothing can be approved until an independent question set exists.
- A27 for Gemini is a real miss: the answer gives neither the decision number nor the date.
- A12 was declined by Gemini. Its only source is requirements version 1, which the prompt labels as superseded. Caution about a superseded source is defensible; it still counts as a miss.

## Decisions for the owner

1. **The response-time limit.** Five seconds was a starting figure, set before any measurement. Either keep it, and accept that free-tier access will not meet it, or set a justified figure for this use (a reference assistant, not a chat) and record why. Changing it only to obtain a pass would be the wrong reason.
2. **NVIDIA's model order.** Put nemotron-3.5-lightning first, since the main model is often unavailable, and evaluate that as its own candidate.
