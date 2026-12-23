# Inputs for the weekly-status-report benchmark

Ten invented issue exports of similar size, written by `make_inputs.py` from a fixed seed. Use each file for one attempt only.

Suggested pairing, alternating which method goes first:

| Pair | Do first | File | Then | File | Report date (`--as-of`) |
|---:|---|---|---|---|---|
| 1 | manual | `week-01.csv` | assisted | `week-02.csv` | 2027-03-01 and 2027-03-08 |
| 2 | assisted | `week-03.csv` | manual | `week-04.csv` | 2027-03-15 and 2027-03-22 |
| 3 | manual | `week-05.csv` | assisted | `week-06.csv` | 2027-03-29 and 2027-04-05 |
| 4 | assisted | `week-07.csv` | manual | `week-08.csv` | 2027-04-12 and 2027-04-19 |
| 5 | manual | `week-09.csv` | assisted | `week-10.csv` | 2027-04-26 and 2027-05-03 |

| File | Invented project | Issues | Report date |
|---|---|---:|---|
| `week-01.csv` | Customer portal refresh | 15 | 2027-03-01 |
| `week-02.csv` | Warehouse scanning app | 14 | 2027-03-08 |
| `week-03.csv` | Billing system migration | 14 | 2027-03-15 |
| `week-04.csv` | Field service scheduling | 16 | 2027-03-22 |
| `week-05.csv` | Data platform upgrade | 16 | 2027-03-29 |
| `week-06.csv` | Customer portal refresh | 16 | 2027-04-05 |
| `week-07.csv` | Warehouse scanning app | 16 | 2027-04-12 |
| `week-08.csv` | Billing system migration | 15 | 2027-04-19 |
| `week-09.csv` | Field service scheduling | 16 | 2027-04-26 |
| `week-10.csv` | Data platform upgrade | 15 | 2027-05-03 |

## The assisted attempt

```
python tools/status-report/status_report.py project-management/benchmark/inputs/week-02.csv --as-of 2027-03-08
```

Start the timer before you run it. Read the report, correct anything you would not send, and stop the timer when you would send it.

## The manual attempt

Open the CSV in a spreadsheet and write the weekly status report as you would at work: overall status, what was done, what is overdue, what is blocked, what is due next, and anything that needs a decision. Stop the timer when you would send it.

Record both attempts on the app's Benchmark page, under the task "Weekly stakeholder report", with the same pair number.
