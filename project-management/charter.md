# Project charter: DeliveryIQ

Written retrospectively on 23 December 2026.

## Purpose

Project managers spend a large part of each week turning raw project data into reports, risk lists, action lists and impact assessments. DeliveryIQ automates the first draft of that work and, where it uses AI, proves what the AI got right before anyone relies on it.

It also serves a second purpose stated openly: it is a portfolio piece showing how its owner plans, decides, tests and withholds a release.

## Objectives

1. Ten tools that each turn one routine input into a reviewable first draft, with every figure calculated by rule.
2. One app that brings the tools together on a single screen, with every figure traceable to its report.
3. A document assistant that answers from project documents with sources, declines when the documents do not answer, and respects document access.
4. An evaluation that decides, by rule and on recorded evidence, whether the assistant may be released.

## In scope

- Command-line tools, a local web app, an evaluation harness, a usage log, a static website.
- Invented sample data only.

## Out of scope

- Real customer or employer data.
- Hosting the app for other people to use.
- Sending messages or changing anything in other systems. The tools draft; a person sends.

## Success measures

These are the targets set at the start. Current results are not typed here, because a typed copy goes stale: they are generated in the [release readiness review](./release-readiness.md).

| Measure | Target |
|---|---|
| Restricted content shown to a team member in evaluation | 0 |
| Unanswerable questions declined | at least 95% |
| Model answers that are correct | at least 90% |
| Time saved on five routine tasks | to be measured |
| A person other than the owner can reproduce the results from the README | yes |

When this charter was written, on 23 December 2026, the first was met, the second was at 18 of 20, and the rest were not evaluated.

## Owner and approvals

- Owner and decision-maker: Shaurabh Kumar Singh.
- Release approval: a named person, recorded with `python app/evaluate.py approve`. No release has been approved.

## Constraints

- No paid infrastructure. Free API tiers only, so far.
- Must run on a Windows laptop with Python and nothing else.
- No figure is published unless a run or a test produced it.
