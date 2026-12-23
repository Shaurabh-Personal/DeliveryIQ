# ADR-003: No public live AI demo

**Date:** 23 December 2026
**Status:** Accepted

## Context

The proposal asked for a guest demo, with no registration, in which visitors use the AI features.

## Decision

Three ways to see the product, none of which lets a stranger spend the owner's API quota:

| Mode | What it is | AI calls |
|---|---|---|
| Public demonstration | The website. Recorded outputs produced by real runs, plus two interactive decision pages that run in the visitor's browser on recorded data | None |
| Local demonstration | The app on the owner's computer, shown live in an interview | Optional, the owner's keys |
| Evaluation | `python app/evaluate.py run --ai ...` | Yes, deliberate and counted |

## Reasons

- A public endpoint that calls a paid or rate-limited API can be exhausted by anyone.
- Free tiers may use prompts to improve the provider's products, so visitor input should not be sent there.
- Recorded outputs are reproducible; a live demo that fails in front of a hiring manager is not.

## Consequences

- Visitors cannot type their own question. The website says so and shows recorded questions instead.
- The site must be rebuilt after each change so that what it shows matches the code. `python website/build.py` does this.
