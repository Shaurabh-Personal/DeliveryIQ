# ADR-004: Semantic retrieval as an optional experiment

**Status:** Accepted, 23 December 2026. Built; not yet measured.

## Context

Keyword retrieval finds evidence for every development question and for 5 of 8 held-out ones. An outside review recommended comparing it with meaning-based retrieval. ADR-001 keeps the application to the Python standard library so that anyone can run it without installing anything.

## Decision

- The default stays as it is: keyword retrieval, nothing to install.
- A third retrieval profile, `hybrid`, fuses the keyword ranking with a ranking by embedding similarity (reciprocal rank fusion). It is used only by `app/retrieval_experiment.py`, and only when the optional package `sentence-transformers` is installed. The embedding model runs on the user's own computer; nothing is sent to a provider.
- The first keyword version is kept as the `baseline` profile so that all three can be compared on the same questions.

## What the experiment has shown so far

Measured for the two keyword versions (see `evidence/retrieval-experiment/report.md`):

- On the held-out questions the expected content is within the top three passages for all 8 answerable questions, in both versions. Yet evidence is "found" for only 5.
- So for those three questions the passage was retrieved and the assistant then declined, because the question's wording did not overlap enough with the passage. The weak point is the rule that decides whether the evidence is sufficient, not the search.

This matters for the decision: meaning-based search improves ranking, and ranking is not what failed here. The hybrid profile also accepts a passage as evidence when it is close in meaning, which does address the failure, but that threshold has not been tuned or measured.

A caution on the figure: "within the top three" is judged by the same expected-content patterns as the evaluation, so it is as loose or as strict as they are.

## Not evaluated

The hybrid profile on the real question sets. It is tested with a stand-in embedder only. To measure it: `pip install sentence-transformers`, then `python app/retrieval_experiment.py`.

## What would change this decision

- The hybrid profile declining unanswerable questions as reliably as the keyword version while finding clearly more evidence, on a fresh independent question set. Then it becomes a supported option, still not the default.
- A model evaluation showing that letting the model judge borderline evidence works better than either rule.
