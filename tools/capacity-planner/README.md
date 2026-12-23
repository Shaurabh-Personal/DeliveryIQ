# Capacity and allocation planner

```
cd tools/capacity-planner
python capacity_planner.py sample-data --from 2027-01-18 --weeks 6 --what-if sample-data/new-project.json
```

**Input:** A folder with `people.csv` (Person, Team, Days per week), `allocations.csv` (Person, Project, Start, End, Days per week) and, optionally, `time-off.csv` (Person, Week starting, Days off).

**Options:** `--from` is any date in the first week to show. `--weeks` sets how many weeks. `--what-if file.json` tests a new project against free capacity. `-o` writes the report to a file. `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Sample output:** [`capacity-plan.md`](../../sample-outputs/capacity-plan.md)

The rules this tool applies are described in [the tools README](../README.md).
