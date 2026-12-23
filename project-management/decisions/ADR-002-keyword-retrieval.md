# ADR-002: Keyword search, not embeddings

**Date:** 23 December 2026
**Status:** Accepted, to be revisited after the model evaluation

## Context

The assistant must find the passages that answer a question. The usual approach is embeddings and a vector database.

## Options

| Option | For | Against |
|---|---|---|
| Embeddings and a vector store | Finds passages that use different words from the question | Needs a model call or a large download to index; a database to install; ranking cannot be explained term by term |
| **BM25 keyword ranking (chosen)** | No installation; instant; every ranking can be explained by which words matched | Misses passages phrased differently from the question |

## Decision

BM25 over passages split at headings, with a coverage rule: if the best passages do not contain at least 60% of the question's key terms, weighted by rarity, the assistant declines.

## Consequences, measured

First version (run-004 and run-005):

- Evidence found for 28 of 30 answerable development questions and 5 of 8 held-out ones.
- 18 of 20 unanswerable development questions declined.

After an outside review, five general changes were made on 23 December 2026. None is a rule for a particular question:

1. Words in a heading count double.
2. A document replaced by a newer version (`name-v1.md` once `name-v2.md` exists) is ranked lower and labelled as superseded.
3. The list of filler words was widened ("made", "include", "itself", "happen" and similar), so that they are not treated as missing evidence.
4. Word endings "-ing" and "-ed" are matched as well as plurals.
5. A key term that appears in no document the reader can see counts double against the evidence, and the refusal names it.

Result (run-006 and run-007):

- Development: 30 of 30 answerable found, 20 of 20 unanswerable declined.
- Held out: 5 of 8 answerable found, unchanged. 6 of 6 unanswerable declined, up from 5.

The development questions were in view while these changes were made, so their score is not independent. The held-out answerable result did not move. The honest reading: the changes made the assistant better at declining and fixed the known failures, and they did not make it better at finding evidence for questions worded differently from the documents. Change 5 may even work against paraphrased questions, because an unfamiliar synonym now counts against the evidence.

## Follow-up experiment

`python app/retrieval_experiment.py` compares the first version, this version and an optional hybrid on the same questions. Its finding so far: on the held-out questions the expected content is in the top three passages every time, and the three misses are cases where the assistant declined anyway. See ADR-004.

## Not evaluated

A comparison with semantic (embedding) retrieval. It needs a model download or an external service, which ADR-001 keeps out of the core. It could be run as an optional experiment on the same question sets.

## What would change this decision

- A larger held-out set confirming that paraphrased questions are missed at this rate.
- The model evaluation showing that wrong evidence, not wrong reasoning, is the main cause of wrong answers.
- A document set too large or too varied in wording for keywords.
