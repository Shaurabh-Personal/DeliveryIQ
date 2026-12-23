# Change impact assessment: CR-007 Service manager dashboard for the pilot

**Project:** Predictive maintenance pilot  
**Requested by:** Priya  
**Priority claimed:** must  
**Assessed on:** 2027-01-15

> Service managers at both pilot sites need a dashboard showing open alerts and planned visits, so that they can judge the pilot from day one.

**Recommendation: Swap scope**, because the change is a must-have and enough lower-priority work can be deferred, so the date holds.

## Impact

| Area | Finding |
|---|---|
| Effort | 10.4 person-days (three-point estimate from 6 / 9 / 15 = 9.5, times 1.09 from the team's Feature estimate history) |
| Cost | USD 4,142 at USD 400 a person-day |
| Budget | USD 17,200 unallocated before the change; USD 13,058 after |
| Schedule | 12 working days to 2027-02-02; capacity 59 person-days, remaining work 52, slack 7 |
| Fit | Short by 9 person-days once the 5-day contingency is protected |

## Options

| Option | Effect on date | Effect on scope | Verdict |
|---|---|---|---|
| Absorb | None | None | Not workable: it would use the contingency or overrun |
| Swap scope | None | DEMO-206, DEMO-204 move to the next release (11 person-days) | Workable |
| Move the date | 2027-02-04 (+2 working days) | None | Workable if the date can move |
| Defer | None | Change goes to the next release | Always workable |

## Draft reply to the requester

```text
Subject: CR-007 Service manager dashboard for the pilot: impact and recommendation

Hi Priya,

I have assessed CR-007 against the current plan for Predictive maintenance pilot.

- Effort: about 10 person-days (USD 4,142).
- Unplanned capacity before 2027-02-02: 7 person-days. The plan holds 5 person-days as contingency.
- Recommendation: accept the change and move this work to the next release: DEMO-206 Offline mode for field tablets; DEMO-204 Role-based access for service managers. The date holds.

Please confirm which option you want by replying to this message. Nothing changes in the plan until the change is approved.

Regards
```
