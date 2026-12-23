# RAID log (draft): Predictive maintenance pilot (sample brief)

Drafted from the project brief by pattern matching. Review each line with the team; owners and dates are for the project manager to assign.

**Risks found:** 11 (2 high, 8 medium, 1 low)

## Risks

Score = probability x impact, each on a 1 to 5 scale.

| Ref | Category | Risk | P | I | Score | Level | Response | Owner |
|---|---|---|---|---|---|---|---|---|
| R1 | Compliance | Regulatory, validation or privacy requirements add work or approvals that are not in the plan. | 3 | 5 | 15 | High | Avoid | [assign] |
| R2 | Schedule | The date is fixed, so any slip has to be absorbed by cutting scope or quality. | 3 | 5 | 15 | High | Mitigate | [assign] |
| R3 | Adoption | The people who must use the result do not adopt it, so the benefit is not realised. | 3 | 4 | 12 | Medium | Mitigate | [assign] |
| R4 | Technical | Integration with another system surfaces late and takes longer than planned. | 3 | 4 | 12 | Medium | Mitigate | [assign] |
| R5 | Dependency | An external party delivers late or changes what it delivers, and dependent work stalls. | 3 | 4 | 12 | Medium | Mitigate | [assign] |
| R6 | Data | The data needed is incomplete, late or of poor quality. | 3 | 4 | 12 | Medium | Mitigate | [assign] |
| R7 | Resource | Critical knowledge or capacity sits with one person, and their absence stops the work. | 3 | 4 | 12 | Medium | Mitigate | [assign] |
| R8 | Technical | The team is building with technology it has not delivered before, so estimates are unreliable. | 4 | 3 | 12 | Medium | Mitigate | [assign] |
| R9 | Scope | Scope is not fully agreed, so it will grow during the project. | 4 | 3 | 12 | Medium | Mitigate | [assign] |
| R10 | Stakeholder | Decisions and sign-offs wait on several people and slow the schedule. | 3 | 3 | 9 | Medium | Mitigate | [assign] |
| R11 | Communication | Hand-offs across locations and time zones lose information and add waiting time. | 3 | 2 | 6 | Low | Mitigate | [assign] |

### Risk detail

**R1 Compliance (High, score 15)**

- From the brief: "Model output for medical devices needs validation evidence before release."
- Response: Bring the quality or compliance owner into planning, list the required evidence and approvals, and schedule them as milestones.
- Early warning sign: An approval step has no named approver or date.

**R2 Schedule (High, score 15)**

- From the brief: "The pilot must go live by 2 February 2027 at two customer sites."
- Response: Rank scope as must, should and could before work starts, hold a schedule buffer, and agree in advance what is cut first.
- Early warning sign: A milestone is missed with no agreed recovery plan.

**R3 Adoption (Medium, score 12)**

- From the brief: "Warn field service engineers before a device fails, so that visits are planned instead of reactive."
- Response: Involve end users in acceptance, pilot before full rollout, and plan training and support as project work.
- Early warning sign: Pilot users bypass the new process or tool.

**R4 Technical (Medium, score 12)**

- From the brief: "Integrate alerts with the ticketing system so that an alert can open a service ticket."
- Response: Get test-environment access early, agree the interface in writing, and test the integration end to end in the first third of the plan.
- Early warning sign: Test-environment access is not available at the planned date.

**R5 Dependency (Medium, score 12)**

- From the brief: "The ticketing integration depends on test-environment access provided by the ticketing vendor."
- Response: Name an owner for the relationship, agree dates in writing, and plan the dependent work so it can start against a stub or mock.
- Early warning sign: A requested date or access is not confirmed within one week.

**R6 Data (Medium, score 12)**

- From the brief: "Train a failure-prediction model on three years of historical data from device logs and service records."
- Response: Assess the data in the first two weeks, agree how gaps are handled, and name who supplies it and by when.
- Early warning sign: The first data extract arrives late or fails basic checks.

**R7 Resource (Medium, score 12)**

- From the brief: "Only one engineer knows the ticketing system, and that engineer is shared with the support team."
- Response: Pair a second person on the critical area, document the setup, and confirm availability with the line manager for the whole plan.
- Early warning sign: The person is pulled onto other work or takes unplanned leave.

**R8 Technical (Medium, score 12)**

- From the brief: "This is the first time the team delivers a machine learning model to production."
- Response: Time-box an early spike on the riskiest part, set measurable acceptance thresholds, and re-estimate after the spike.
- Early warning sign: The spike overruns its time box or misses its threshold.

**R9 Scope (Medium, score 12)**

- From the brief: "A dashboard for service managers is nice to have and may also be added if time allows."
- Response: Baseline the scope, write down what is out of scope, and route every change through a change request with schedule and cost impact.
- Early warning sign: New requests arrive without a change request.

**R10 Stakeholder (Medium, score 9)**

- From the brief: "The work needs sign-off from field service, quality and the customer's IT team."
- Response: Name one decision-maker per decision, set a response time for sign-offs, and escalate through the sponsor when it is missed.
- Early warning sign: A decision is open for more than five working days.

**R11 Communication (Low, score 6)**

- From the brief: "The team is distributed across Bangalore and two customer time zones."
- Response: Use written daily updates and a decision log, and protect a fixed overlap window for decisions.
- Early warning sign: The same question is asked twice, or a blocker waits overnight more than once a week.

## Assumptions

- We assume the service history export is complete and uses consistent device identifiers.

## Issues

- The vendor has not yet confirmed the access date.

## Dependencies

- The ticketing integration depends on test-environment access provided by the ticketing vendor.

## Not covered in the brief

- Sponsor or decision-maker: not mentioned. Confirm before baselining the plan.
- Budget: not mentioned. Confirm before baselining the plan.
- Out-of-scope statement: not mentioned. Confirm before baselining the plan.
