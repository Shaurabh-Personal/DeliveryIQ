# Business case

Written retrospectively on 23 December 2026.

## The problem

A project manager running several workstreams repeats the same tasks every week: a status report from the issue tracker, decisions and actions from meeting notes, a risk review, an impact assessment for each change request, a check of who is overloaded. Each is mechanical in its first pass and judgment-heavy in its last. The mechanical part is the part worth automating.

Adding AI to that work brings a second problem. A model that reads a transcript can invent an action or a date, and a manager who forwards it owns the mistake.

## The proposal

Automate the first draft by rule. Use AI only for reading and writing text, and check what it returns against the source before showing it. Decide by rule, on recorded evidence, whether the AI part is good enough to rely on.

## Expected benefit

| Benefit | Evidence class | Evidence |
|---|---|---|
| Less time on routine first drafts | Not evaluated | No timing has been recorded. Method: [benchmark](./benchmark/method.md) |
| Fewer missed actions from meetings | Simulated, one sample | On one invented transcript the rules found no actions and two models together found four. One example is not a rate. |
| Fewer invented facts reaching stakeholders | Measured in tests only | Invented quotes and figures are rejected in unit tests with a stand-in model. Not yet measured on real model output at scale. |
| No restricted content exposed | Measured and simulated | 0 exposures in the normal configuration; 16 of 80 with the filter deliberately off, 0 after the fix. See AI-INC-001. |

No financial value is claimed. A figure would need measured time savings first.

## Cost

| Cost | Amount | Evidence |
|---|---|---|
| Infrastructure | None | Runs locally with Python |
| AI usage | No paid usage recorded as of 23 Dec 2026 | Gemini and NVIDIA free tiers were used; the OpenAI account had no credit and was not used. To be confirmed on each provider's billing page. |
| Owner's time | Not recorded | No timesheet was kept |

## Options considered

1. **Do nothing.** Free, and the portfolio stays a list of claims.
2. **Use an existing AI assistant directly.** Fast, but gives no control over what it invents and no evidence of quality.
3. **Build the checks ourselves (chosen).** More work, but the result can be shown, tested and explained.

## Recommendation

Continue, with effort on evaluation and evidence before any new feature. Do not present the assistant as ready: its own gate says it is not.
