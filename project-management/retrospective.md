# Retrospective, 21 to 23 December 2026

## What went well

- **Testing against a real provider early.** The first real call showed that two fallback model names were wrong for this account and that the main model was often busy. Both were fixed the same day.
- **Refusing invented figures.** The proposal's dashboard numbers were left out. The first real evaluation then produced a less flattering result, which is the one being reported.
- **Injecting a fault on purpose.** Switching the access filter off found that ordinary questions leak too, and that the first scoring rule passed a case that had exposed restricted content.
- **Keeping every tool working without AI.** When no provider answered, nothing broke.

## What did not go well

- **Scope grew faster than evidence.** Four tools became ten, then an app, in three days. Each step added things to explain before the previous step had been reproduced by the owner.
- **The first evaluation was too small to mean anything.** Three unanswerable questions were judged against a 95% target. An external review caught this; it should have been caught at design.
- **Runs were re-recorded.** The first incident runs used 20 questions, then 23. They were discarded and re-run on one fixed set so the columns compare. The earlier runs should not have been presented as final.
- **Guessed model names.** Two default model names were taken from documentation without checking them against the account.
- **Two repositories.** The portfolio now lives in two places with different titles.

## What changes

| Change | Owner | Status |
|---|---|---|
| No new feature until the owner has reproduced the existing ones | Owner | Open |
| Every check in the gate has a minimum sample | Owner | Done |
| A question set is fixed before a sequence of runs that will be compared | Owner | Done |
| Defaults that depend on an account are verified by the setup check, not assumed | Owner | Done: `python tools/check_ai.py` |
| One title, one main repository | Owner | Open |
