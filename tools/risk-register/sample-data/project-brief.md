# Predictive maintenance pilot (sample brief)

## Goal

Warn field service engineers before a device fails, so that visits are planned instead of reactive. The pilot must go live by 2 February 2027 at two customer sites.

## Scope

- Train a failure-prediction model on three years of historical data from device logs and service records.
- Show alerts to service engineers in the existing service application.
- Integrate alerts with the ticketing system so that an alert can open a service ticket.
- Train pilot users at both sites before go-live.
- A dashboard for service managers is nice to have and may also be added if time allows.

## Team and stakeholders

The team is distributed across Bangalore and two customer time zones. The work needs sign-off from field service, quality and the customer's IT team. Only one engineer knows the ticketing system, and that engineer is shared with the support team.

## Plan notes

- This is the first time the team delivers a machine learning model to production.
- We assume the service history export is complete and uses consistent device identifiers.
- The ticketing integration depends on test-environment access provided by the ticketing vendor.
- The vendor has not yet confirmed the access date.
- Model output for medical devices needs validation evidence before release.
- Testing covers the alert flows and the model's acceptance thresholds.
