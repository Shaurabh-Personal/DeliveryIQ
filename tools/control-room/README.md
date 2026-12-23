# Project control room

```
cd tools/control-room
python control_room.py sample-data/project.json
```

**Input:** One JSON config file listing where the project's files are (issue export, plan, brief, meeting notes, baseline and change requests, capacity folder, dependency list). Paths are relative to the config file. Every entry is optional.

**Options:** `-o brief.md` writes the brief to a file. `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Sample output:** [`weekly-project-brief.md`](../../sample-outputs/weekly-project-brief.md)

The rules this tool applies are described in [the tools README](../README.md).
