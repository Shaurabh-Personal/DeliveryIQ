# Estimate calibration

**Items analysed:** 22  
**Overall:** work took 1.24 times the estimate at the median; 73% of items landed within 25% of the estimate; 82% ran over

## By type of work

| Type | Items | Estimated | Actual | Typical factor | Cautious factor (80%) | Within 25% | Note |
|---|---:|---:|---:|---:|---:|---:|---|
| AI model | 3 | 21 | 34 | 1.60 | 1.78 | 33% | Fewer than 5 items: use the overall factor |
| Integration | 6 | 44 | 66 | 1.55 | 1.62 | 33% |  |
| Testing | 5 | 18 | 21 | 1.20 | 1.25 | 100% |  |
| Infrastructure | 2 | 11 | 12 | 1.10 | 1.16 | 100% | Fewer than 5 items: use the overall factor |
| Feature | 6 | 30 | 33.5 | 1.09 | 1.25 | 100% |  |

How to read it: a typical factor of 1.40 means this kind of work usually takes 40% longer than estimated. Multiply a new estimate by the typical factor for a realistic figure, and by the cautious factor for a commitment you can keep four times out of five.

## Findings

- **Integration** is the least reliable to estimate: typically 1.55 times the estimate.
- **Feature** is estimated best: typically 1.09 times the estimate.
- Across all work, 124 days were estimated and 166.5 were spent (+34%).

## Largest overruns

- Ticket classifier model (AI model): estimated 10 days, took 19 (1.9 times)
- Reporting API link (Integration): estimated 7 days, took 12 (1.7 times)
- Payment gateway connection (Integration): estimated 8 days, took 13 (1.6 times)

## Calibrated estimate

A new **Integration** item estimated at **9 days** (factors based on Integration history):

- Realistic: 14.0 days
- Commit to: 14.6 days
