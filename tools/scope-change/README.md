# Scope change analyzer

```
cd tools/scope-change
python scope_change.py sample-data/baseline.json sample-data/change-request.json
```

**Input:** Two JSON files: the plan baseline (deadline, team, budget, backlog with estimates and must/should/could priorities) and the change request (three-point estimate and priority). Copy the samples and edit them.

**Options:** `-o impact.md` writes the assessment to a file. `--log change-log.csv` appends a line to the change log. `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Sample output:** [`change-impact-assessment.md`](../../sample-outputs/change-impact-assessment.md)

The rules this tool applies are described in [the tools README](../README.md).
