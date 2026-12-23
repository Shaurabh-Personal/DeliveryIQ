# Release checklist

Status on 23 December 2026 for releasing the Ask DeliveryIQ assistant to other people.

| # | Item | How it is verified |
|---|---|---|
| 1 | Both test suites pass on a clean copy | `evidence/test-results/latest.md`; GitHub Actions |
| 2 | An independent question set is written by someone other than the builder, reviewed, and sealed | `app/eval/independent.manifest.json`; [process](./independent-evaluation.md) |
| 3 | Development run of the release candidate is PENDING APPROVAL | The run's report |
| 4 | Independent run of the same release candidate is PENDING APPROVAL | The run's report |
| 5 | Regression run of the same candidate fails no check | The run's report |
| 6 | All three runs answered by the same model, with the model configuration recorded | Checked by `evaluate.py approve` |
| 7 | The predefined sample of model answers reviewed by a named person, for correctness and for whether the quotes support the answer | Review page in the app |
| 8 | No newer run of the candidate fails the gate | `python app/evaluate.py audit` |
| 9 | Evaluation run with the access filter off shows nothing restricted in a reply | run-003 |
| 10 | The same with a real model shows the pre-model check holding | Not done. Use invented documents only |
| 11 | Provider chosen from comparable runs, or "neither" recorded | [decisions/provider-selection.md](./decisions/provider-selection.md) |
| 12 | No secrets in the repository or its history | Search before each push; `.gitignore` |
| 13 | Every published figure has an evidence class and is generated from evidence | `app/tests/test_consistency.py` |
| 14 | A named person has approved, and the audit confirms the approval still holds | `python app/evaluate.py audit` |

**Which of these are met today** is not typed here. It is generated in the [release readiness review](./release-readiness.md), which lists exactly what still blocks an approval.

The software enforces items 3 to 8 and 14. `evaluate.py approve` lists every reason it refuses. An approval stops counting if any answer, quote, outcome or review in its runs changes, or the gate limits, documents, question sets, code, application version or model configuration change; and it is suspended if a newer run of the same candidate fails.

The role on the Ask page is chosen from a menu. Before any real release, the role must come from the signed-in user's identity.
