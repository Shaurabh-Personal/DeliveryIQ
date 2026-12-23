# Cross-team dependency map

```
cd tools/dependency-map
python dependency_map.py sample-data/dependencies.csv --as-of 2027-01-15
```

**Input:** A CSV with these columns: ID, Item, Team, Depends on (IDs separated by semicolons), Status, Due.

**Options:** `-o map.md` writes the report, including the Mermaid diagram, to a file. `--as-of` sets the date used to judge what is late. `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Sample output:** [`dependency-map.md`](../../sample-outputs/dependency-map.md)

The rules this tool applies are described in [the tools README](../README.md).
