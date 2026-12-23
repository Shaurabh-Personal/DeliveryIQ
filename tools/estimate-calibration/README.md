# Estimate calibration

```
cd tools/estimate-calibration
python estimate_calibration.py sample-data/history.csv --estimate 9 --type Integration
```

**Input:** A history of finished work (CSV) with these columns: Item, Type, Estimate days, Actual days.

**Options:** `--estimate N --type T` calibrates a new estimate. `--factors factors.json` writes the correction factors, which the scope change analyzer accepts with `--calibration`. `-o` writes the report to a file. `--ai openai`, `--ai gemini` or `--ai openai,gemini` turns on the AI features; see [the tools README](../README.md#optional-ai).

**Sample output:** [`estimate-calibration.md`](../../sample-outputs/estimate-calibration.md)

The rules this tool applies are described in [the tools README](../README.md).
