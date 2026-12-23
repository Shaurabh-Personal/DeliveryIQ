# Risk register assistant

```
cd tools/risk-register
python risk_register.py sample-data/project-brief.md
```

**Input:** A project brief or plan (Markdown or text).

**Options:** `-o raid-log.md` writes the log to a file. `--csv risks.csv` writes the risks for a spreadsheet. `--library` points to your own risk library. `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Sample output:** [`raid-log.md`](../../sample-outputs/raid-log.md)

The rules this tool applies are described in [the tools README](../README.md).
