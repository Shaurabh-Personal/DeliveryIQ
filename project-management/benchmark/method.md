# Benchmark method: manual against assisted

**Status:** Not evaluated. No timing has been recorded. This document is the method.

## Question

For five routine tasks, how long does a project manager take to produce an output they would be willing to send, by hand and with the tool?

## Tasks

| Task | Input | Tool |
|---|---|---|
| Weekly stakeholder report | Issue export | `status-report` |
| Scope change assessment | Baseline and change request | `scope-change` |
| Risk identification | Project brief | `risk-register` |
| Dependency analysis | Dependency list | `dependency-map` |
| Meeting action extraction | Notes or transcript | `meeting-actions` |

Five pairs for each of five tasks: 25 pairs, 50 timed attempts.

## Rules

1. Trials are paired. One pair is one task done both ways by the same person, on two different input files of similar size. Both rows carry the same pair number.
2. Five pairs per task, so 25 pairs across the five tasks. No saving is reported for a task with fewer than five complete pairs.
3. Alternate which method goes first. The summary warns when one method was usually first.
4. Time from opening the input to having an output you would send. That includes preparation, running the tool, reading its output, checking, correcting and final formatting.
5. Score the output from 1 (unusable) to 5 (would send as it is), and record errors found afterwards in either output.
6. Record every attempt, including the slow ones.
7. If possible, have a second person do the same. One person timing their own tool is biased, and the summary says so.

## Recording

Start the app (`python app/deliveryiq.py`) and open the Benchmark page. Record one row per attempt. The rows are saved to [timing-sheet.csv](./timing-sheet.csv), which you can also edit directly. Summary: `python app/benchmark.py`.

## Reporting

- Time saved is the median of the per-pair differences (manual minus assisted), shown with its range and as a share of the manual median.
- A saving is called a productivity improvement only when every complete pair has a quality score for both attempts, the assisted outputs score at least as well as the manual ones and at least 4 of 5, and no more errors were found in them later. Otherwise the report shows the time difference and states why it is not a claim. A faster report with wrong information is not an improvement.
- State the number of pairs and people with every figure.
- Record AI cost per assisted attempt where a provider was used.
- Until the sheet has data, every published page says "not evaluated".
