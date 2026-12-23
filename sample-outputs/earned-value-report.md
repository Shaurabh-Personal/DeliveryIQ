# Earned value report: predictive maintenance pilot

**As of:** 2027-01-15  
**Schedule:** AMBER (SPI 0.85)  
**Cost:** AMBER (CPI 0.89)

## What the numbers say

- Schedule: the project has earned 85% of the work planned to date, so it is 15% behind plan.
- Cost: every 1.00 spent has produced 0.89 of planned value.
- Forecast: at this cost efficiency the project finishes 10,995 over budget.
- To finish on budget the team must work at 1.15 from now on, against 0.89 so far. Plan for a budget or scope decision.
- At the current pace the finish moves from 2027-02-02 to about 2027-02-12 (8 working days later). This assumes the pace does not change.

## Project totals (USD)

| Measure | Value |
|---|---:|
| Budget at completion (BAC) | 90,000 |
| Planned value (PV) | 54,625 |
| Earned value (EV) | 46,250 |
| Actual cost (AC) | 51,900 |
| Schedule variance (EV - PV) | -8,375 |
| Cost variance (EV - AC) | -5,650 |
| Estimate at completion (EAC) | 100,995 |
| Variance at completion (BAC - EAC) | -10,995 |
| To-complete performance index (TCPI) | 1.15 |

## By workstream

| Workstream | Budget | PV | EV | AC | SPI | CPI | Schedule | Cost |
|---|---:|---:|---:|---:|---:|---:|---|---|
| Predictive model | 31,000 | 29,125 | 25,100 | 30,100 | 0.86 | 0.83 | AMBER | RED |
| Service application | 34,000 | 14,500 | 11,950 | 12,000 | 0.82 | 1.00 | RED | GREEN |
| Testing and rollout | 25,000 | 11,000 | 9,200 | 9,800 | 0.84 | 0.94 | RED | AMBER |

## Tasks to look at

- Validate model against service history: planned finish 2027-01-13, 60% complete
- Regression suite for alert flows: planned finish 2027-01-12, 70% complete
- Collect device performance data: spent 8,600 against a budget of 8,000
- Train first failure-prediction model: spent 14,500 against a budget of 12,000
