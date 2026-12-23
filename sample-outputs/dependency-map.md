# Cross-team dependency map

**As of:** 2027-01-15  
**Items:** 11 across 5 teams  
**Circular dependencies:** 0 · **Date conflicts:** 1 · **Blocked or late items holding up other work:** 1

## Blocked or late items and what waits on them

- **D3 Agree acceptance thresholds (Field Service)**: blocked. 3 item(s) wait on it: D4, D9, D11.

## Dates that cannot work

- D7 Integrate alerts with ticketing (Development) is due 2027-01-20, before D6 Ticketing test-environment access (Vendor) which it depends on (due 2027-01-21).

## Circular dependencies

- None.

## Items most other work waits on

- D5 Build alert API (Development): 5 unfinished items depend on it, directly or indirectly.
- D6 Ticketing test-environment access (Vendor): 4 unfinished items depend on it, directly or indirectly.
- D3 Agree acceptance thresholds (Field Service): 3 unfinished items depend on it, directly or indirectly.
- D7 Integrate alerts with ticketing (Development): 3 unfinished items depend on it, directly or indirectly.
- D4 Validate model (AI): 2 unfinished items depend on it, directly or indirectly.

## Longest dependency chain

6 items in sequence: D1 -> D2 -> D5 -> D7 -> D9 -> D11

## Hand-offs between teams (open work only)

| From | To | Hand-offs |
|---|---|---:|
| Development | QA | 3 |
| QA | Field Service | 2 |
| Field Service | AI | 1 |
| AI | Development | 1 |
| Vendor | Development | 1 |
| AI | QA | 1 |

## Map

Red: blocked or late. Yellow: waiting on a red item. Green: done.

```mermaid
flowchart LR
  subgraph T0["AI"]
    n_D2["D2: Train failure-prediction model"]
    n_D4["D4: Validate model"]
  end
  subgraph T1["Development"]
    n_D5["D5: Build alert API"]
    n_D7["D7: Integrate alerts with ticketing"]
  end
  subgraph T2["Field Service"]
    n_D1["D1: Service history export"]
    n_D3["D3: Agree acceptance thresholds"]
    n_D11["D11: Pilot rollout"]
  end
  subgraph T3["QA"]
    n_D8["D8: Regression suite for alert flows"]
    n_D9["D9: End-to-end test"]
    n_D10["D10: Pilot training material"]
  end
  subgraph T4["Vendor"]
    n_D6["D6: Ticketing test-environment access"]
  end
  n_D1 --> n_D2
  n_D2 --> n_D4
  n_D3 --> n_D4
  n_D2 --> n_D5
  n_D5 --> n_D7
  n_D6 --> n_D7
  n_D5 --> n_D8
  n_D4 --> n_D9
  n_D7 --> n_D9
  n_D8 --> n_D9
  n_D7 --> n_D10
  n_D9 --> n_D11
  n_D10 --> n_D11
  classDef trouble fill:#f8d7da,stroke:#b02a37,color:#000;
  classDef risk fill:#fff3cd,stroke:#997404,color:#000;
  classDef done fill:#d1e7dd,stroke:#0f5132,color:#000;
  class n_D3 trouble;
  class n_D4,n_D9,n_D11 risk;
  class n_D1,n_D2 done;
```
