# Meeting notes to actions

```
cd tools/meeting-actions
python meeting_actions.py sample-data/2027-01-14-steering-review.md
```

**Input:** Plain meeting notes (Markdown or text). A `Date:` line and an `Attendees:` line make owners and relative dates reliable.

**Options:** `-o summary.md` writes the summary to a file. `--csv actions.csv` writes the actions for an action tracker. `--date` sets the meeting date when the notes have none. `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Second sample:** `sample-data/2027-01-21-call-transcript.md` is an unlabelled call transcript. The rules find no actions in it; run it with `--ai` to see the difference.

**Sample output:** [`meeting-decisions-and-actions.md`](../../sample-outputs/meeting-decisions-and-actions.md)

The rules this tool applies are described in [the tools README](../README.md).
