# Earned value tracker

```
cd tools/earned-value
python earned_value.py sample-data/plan.csv --as-of 2027-01-15
```

**Input:** A task plan (CSV) with these columns: Task, Workstream, Planned start, Planned finish, Budget, Percent complete, Actual cost.

**Options:** `-o report.md` writes the report to a file. `--as-of` sets the report date (default: today). `--currency` sets the label on the totals. `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Sample output:** [`earned-value-report.md`](../../sample-outputs/earned-value-report.md)

The rules this tool applies are described in [the tools README](../README.md).
