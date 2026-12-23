# Lessons-learned miner

```
cd tools/lessons-learned
python lessons_learned.py sample-data/retros
```

**Input:** A folder of retrospective notes (`.md` or `.txt`). Each needs a `Date: YYYY-MM-DD` line and headings containing "wrong" (or "improve"), "well" and "action".

**Options:** `-o lessons.md` writes the report to a file. `--themes` points to your own theme list; the default is [`themes.json`](./themes.json). `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Sample output:** [`lessons-learned.md`](../../sample-outputs/lessons-learned.md)

The rules this tool applies are described in [the tools README](../README.md).
