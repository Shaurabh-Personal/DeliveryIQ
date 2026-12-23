# ADR-005: The evidence-sufficiency rule stays as it is until an independent set exists

**Status:** Accepted, 23 December 2026.

## Context

The assistant declines when the best passages cover less than 60% of a question's key terms. On the regression questions, three answerable questions are declined although the expected content is in the passages retrieved. `python app/sufficiency_experiment.py` measures the rule on its own (`evidence/sufficiency-experiment/report.md`).

## What the experiment shows

- No single threshold fixes it. Lowering it far enough to accept those three questions also accepts unanswerable ones, on both sets.
- The three questions fail because they use ordinary words the documents do not ("expect", "achieve", "criterion"). The rule cannot tell a paraphrase from a topic the documents never cover. The missing-term penalty added on 23 December makes this slightly worse for such questions, and it is also what makes the assistant decline every unanswerable development question.
- A clarification band below the threshold would reach all three (the right section is among the three it would offer), and would also send a clarifying question, in place of a plain decline, to some unanswerable and false-premise questions.

Cautions: "expected content retrieved" means the patterns appear somewhere in the passages shown, not that one passage alone supports a full answer; and the regression set has eight answerable questions.

## Options considered

| Option | For | Against |
|---|---|---|
| Lower the threshold | One line | Accepts unanswerable questions; measured |
| Clarifying question in a band below the threshold | No answer is generated, so little risk of an unsupported one; helps paraphrased questions | Unanswerable questions get a list of sections that do not answer them; needs people to judge whether it helps |
| Let the model judge borderline evidence when AI is on | The model can read meaning | Cannot be measured until model evaluations exist; restricted-content controls must still apply first |
| Semantic retrieval (ADR-004) | Addresses wording | Ranking was not what failed |

## Decision

Change nothing in the app now. Both available question sets have been used to study this rule, so any change chosen from them would be confirmed on the same data that suggested it. The order of work is: model evaluations, then the independent set, then one of the middle two options, measured on that set.

## What would change this decision

Model evaluations showing that most model refusals and errors trace back to this rule. Then the third option is tested first.
