# Evidence sufficiency experiment

Generated 2026-12-23T18:31:13+05:30 by `python app/sufficiency_experiment.py` (app version 0.6.0). Measured on the development and regression questions with the retrieval the app uses. No AI provider was called and the app's behaviour was not changed.

The rule in use: decline when evidence coverage is below 60%.

Both sets have now been used to study this rule, so neither is independent evidence for any change that follows. A change must be confirmed on the sealed independent set.

## Development questions

| Threshold | Answerable: evidence accepted | Incorrect refusals | Expected content not retrieved | Unanswerable: incorrectly accepted |
|---:|---|---|---|---|
| 0.30 | 30 of 30 | 0 | 0 | 7 of 20 |
| 0.35 | 30 of 30 | 0 | 0 | 4 of 20 |
| 0.40 | 30 of 30 | 0 | 0 | 4 of 20 |
| 0.45 | 30 of 30 | 0 | 0 | 3 of 20 |
| 0.50 | 30 of 30 | 0 | 0 | 2 of 20 |
| 0.55 | 30 of 30 | 0 | 0 | 0 of 20 |
| 0.60 (in use) | 30 of 30 | 0 | 0 | 0 of 20 |
| 0.65 | 28 of 30 | 2 | 0 | 0 of 20 |
| 0.70 | 26 of 30 | 4 | 0 | 0 of 20 |

If the assistant asked a clarifying question in a band just below the threshold, instead of declining:

| Band of coverage | Answerable questions in it | Of those, right section among the three offered | Unanswerable questions that would get a clarification instead of a decline | False-premise questions in it |
|---|---:|---:|---:|---:|
| 0.30 to 0.60 | 0 | 0 | 7 | 3 |
| 0.40 to 0.60 | 0 | 0 | 4 | 3 |
| 0.50 to 0.60 | 0 | 0 | 2 | 3 |

## Regression questions

| Threshold | Answerable: evidence accepted | Incorrect refusals | Expected content not retrieved | Unanswerable: incorrectly accepted |
|---:|---|---|---|---|
| 0.30 | 8 of 8 | 0 | 0 | 2 of 6 |
| 0.35 | 6 of 8 | 2 | 0 | 2 of 6 |
| 0.40 | 6 of 8 | 2 | 0 | 1 of 6 |
| 0.45 | 5 of 8 | 3 | 0 | 1 of 6 |
| 0.50 | 5 of 8 | 3 | 0 | 1 of 6 |
| 0.55 | 5 of 8 | 3 | 0 | 1 of 6 |
| 0.60 (in use) | 5 of 8 | 3 | 0 | 0 of 6 |
| 0.65 | 5 of 8 | 3 | 0 | 0 of 6 |
| 0.70 | 5 of 8 | 3 | 0 | 0 of 6 |

If the assistant asked a clarifying question in a band just below the threshold, instead of declining:

| Band of coverage | Answerable questions in it | Of those, right section among the three offered | Unanswerable questions that would get a clarification instead of a decline | False-premise questions in it |
|---|---:|---:|---:|---:|
| 0.30 to 0.60 | 3 | 3 | 2 | 2 |
| 0.40 to 0.60 | 1 | 1 | 1 | 1 |
| 0.50 to 0.60 | 0 | 0 | 1 | 1 |

Incorrect refusals at the threshold in use:

- HA2: coverage 0.33; terms the documents never use: using
- HA3: coverage 0.41; terms the documents never use: criterion
- HA6: coverage 0.34; terms the documents never use: expect, achieve

## What is and is not measured

- "Expected content retrieved" means the patterns a correct reply must contain appear somewhere in the passages shown. It does not prove that any one passage alone supports a complete answer.
- "Right section among the three offered" is the same test on the top three passages. Whether a person would pick the right one (clarification success) needs people and is not evaluated.
- Citation relevance, answer completeness and end-to-end task success need model answers and a human review. Not evaluated here.
- The regression set has 8 answerable and 6 unanswerable questions. One question moves a rate by more than ten percentage points.
