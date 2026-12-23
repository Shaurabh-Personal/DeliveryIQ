# Status report writer

```
cd tools/status-report
python status_report.py sample-data/issues.csv --as-of 2027-01-15
```

**Input:** An issue export (CSV) with these columns: Issue key, Summary, Status, Priority, Assignee, Due Date, Workstream, Flagged. Edit `COLUMNS` at the top of the script to match your own export.

**Options:** `-o report.md` writes the report to a file. `--title` sets the heading. `--as-of` sets the report date (default: today). `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Sample output:** [`weekly-status-report.md`](../../sample-outputs/weekly-status-report.md)

The rules this tool applies are described in [the tools README](../README.md).
