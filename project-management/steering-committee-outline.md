# Steering committee presentation: outline

Generated from the recorded evidence by `python app/management.py`. Do not edit by hand.

Six slides, about ten minutes. Each slide has one message; the bullets are its evidence.

## Slide 1. The problem and the opportunity

**Message:** project managers spend hours each week assembling status, impact and risk views by hand, and cannot easily tell whether an AI assistant's answer about their project can be trusted.

- Routine outputs: weekly report, change assessment, risk review, dependency view, meeting actions.
- The opportunity is a first draft in seconds, with every figure traceable.
- Size of the saving: not measured yet (slide 4).

## Slide 2. What was built

**Message:** a working application, not a concept.

- Ten tools where code does the arithmetic and AI only reads and writes text.
- A document assistant with three independent access controls.
- 220 automated tests. Runs on a laptop with Python alone.

## Slide 3. Delivery progress

**Message:** built in days; successive outside reviews drove the hardening.

- Each review's findings and what was done: change log.
- Decisions, including those where the higher-risk option was taken knowingly: decision log.

## Slide 4. AI evaluation and business impact

**Message:** 180 model answers have been evaluated.

- Restricted content shown to a team member: 0 of 80 questions (measured).
- Retrieval on the regression questions: evidence found not evaluated (measured).
- Model answer quality: see the provider decision.
- Business impact: Not evaluated. No manual-against-assisted timing has been recorded.

## Slide 5. Risks, the incident and what changed

**Message:** a control was switched off on purpose, the gate caught it, and two more controls were added.

- Simulated: 16 of 80 replies exposed restricted content with one control off; 0 of 80 after the fix.
- Open risk R9: Retrieval does not generalise: every development question passes, 5 of 8 held-out answerable questions do.
- Open risk R8: Two public repositories give different job titles for the same role.
- Open risk R2: The owner cannot explain every part of the code in an interview.

## Slide 6. Release recommendation and the next decision

**Message:** Do not release. At least one check fails and needs investigating.

- The gate says INVESTIGATE.
- No evaluation on the independent set has been recorded for this release candidate.
- The regression run run-021 fails: Response time, 95th percentile; Restricted questions a model answered from other content.
- Decision asked of the committee: fund the independent question set and a second reviewer, or stop at an experimental case study.

