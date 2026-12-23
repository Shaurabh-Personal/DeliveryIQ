# Status report, 23 December 2026 (fourth issue)

> **Historical record.** This report is kept as written. It predates the model evaluations. For the current position see the [release readiness review](./release-readiness.md), which is generated from the evidence.

**Overall: AMBER.** The build is ready for the owner's validation. The two things that would make it green cannot be done by the builder: evaluating a real AI model, and an independent question set.

Current figures are generated in the [release readiness review](./release-readiness.md), the [main README](../README.md) and the [evidence centre](../evidence/README.md).

## Done since the third issue

- Release governance: a newer failed run suspends an approval; the model configuration is part of the release candidate; an approval is bound to every answer and quote; one status is shown everywhere.
- Provider decision can come out as "neither".
- Three question sets, with a tool to validate, seal and open the independent one.
- Experiment on the evidence rule (ADR-005). App behaviour unchanged.
- Benchmark refuses a productivity claim when quality fell or was not scored.
- Four management documents generated from evidence, and a demonstration script.

## Handover to the owner

1. Pull, run both test suites on Windows.
2. Run the development and regression evaluations with each provider; review the answers; read the comparison.
3. Record the benchmark pairs.
4. Arrange the independent question set (`independent-evaluation.md`).
5. Record the demonstration.

## Position on publishing

Publish as a clearly labelled experimental case study once the first model evaluation is in. Do not claim production readiness. The source repository goes public only after a last review of its contents and history.
