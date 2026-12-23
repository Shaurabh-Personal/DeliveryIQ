# RACI

R responsible, A accountable, C consulted, I informed.

This is a one-person project, so the owner holds almost every role. The table is still worth keeping because it shows the two things that must not be done by the same hand: producing the work and approving its release.

| Activity | Owner (Shaurabh Kumar Singh) | Independent reviewer |
|---|---|---|
| Objectives, scope and priorities | A, R | |
| Design decisions | A, R | |
| Code and tests | A, R | |
| Running tests and evaluations | A, R | |
| Reviewing model answers | A, R | C |
| Reviewing every figure before publication | A, R | C |
| Writing the independent question set | A | R |
| Release decision | A, R | C |
| Incident review | A, R | I |
| Publishing the repository and website | A, R | |

**Gaps this table exposes**

- There is no independent reviewer yet. Until someone other than the owner reproduces the results, "reviewed" means reviewed by the person who built it.
- The same person produced the work and ran its tests. Outside reviews, the automated consistency tests and the release gate are the controls for that; an independent question set written by someone else is the missing one.
