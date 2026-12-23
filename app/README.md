# DeliveryIQ

A local web app over the ten tools in [`/tools`](../tools/). Standard-library Python only: no packages, no database server, nothing sent anywhere unless you start it with `--ai`.

```
python app/deliveryiq.py                     start it; the browser opens at http://127.0.0.1:8765
python app/deliveryiq.py --ai nvidia         also write answers and summaries with an AI provider
python app/evaluate.py run                   pre-release evaluation, retrieval only
python app/evaluate.py run --ai nvidia       the same against real model answers
python app/evaluate.py run --ai gemini --pace 5   space the calls, for a free tier's per-minute quota
python app/evaluate.py compare               retrieval and each provider side by side
python app/usage.py replay                   simulated traffic for the Operations page
python app/evidence.py                       rebuild the evidence centre (runs both test suites)
python app/benchmark.py                      summarise manual-against-assisted timings
python app/retrieval_experiment.py           compare retrieval versions (no AI calls)
python app/evaluate.py audit                 re-check every approval against today's evidence
python app/sufficiency_experiment.py         study the evidence rule (no AI calls)
python app/dataset.py validate <file>        check an independent question set
python -m unittest discover -s app/tests -v
```

Run these from the repository root. Stop the app with Ctrl+C.

## What is in it

| File | What it does |
|---|---|
| `deliveryiq.py` | The web server and the pages: Dashboard, Reports, Ask, Evaluation, Review answers, Operations, Benchmark, Incident review |
| `knowledge.py` | Ask DeliveryIQ: indexes the project's documents, finds evidence, answers with citations, enforces access |
| `evaluate.py` | Pre-release: evaluation runs, scoring, the release gate, human review, provider comparison |
| `usage.py` | Post-release: the usage log, feedback, alerts, replay of simulated traffic |
| `evidence.py` | Builds the index of every test result and run in `evidence/` |
| `dataset.py` | Validates, seals and opens the independent question set |
| `management.py` | Generates the release readiness review, provider decision, business impact report and steering outline from evidence |
| `sufficiency_experiment.py` | Measures the rule that decides whether evidence is sufficient; changes nothing in the app |
| `retrieval_experiment.py` | Compares three retrieval versions on the same questions; writes `evidence/retrieval-experiment/report.md` |
| `embeddings.py` | Optional. Loads a local embedding model for the experimental hybrid retrieval, if you have installed one |
| `benchmark.py` | Records and summarises paired manual-against-assisted timings in `project-management/benchmark/timing-sheet.csv` |
| `eval/reviews/` | One file per run: a person's judgement of each model answer |
| `eval/prices.json` | Optional token prices, for a cost per question in the comparison |
| `tests/test_consistency.py` | Fails when the README or the website disagree with the evidence |
| `mdhtml.py` | Turns the tools' Markdown reports into HTML, escaping everything first |
| `projects/pilot/` | The sample project: its documents and where its data files are |
| `eval/questions.json`, `eval/regression.json` | 80 development questions and 24 regression questions |
| `eval/gate.json` | The limits and minimum samples the release gate applies |
| `eval/runs/` | One file per evaluation run, exactly as it happened |
| `data/` | The local usage log. Ignored by git, because it holds the questions people asked |

## How Ask DeliveryIQ answers

1. **Find evidence.** Documents are split into passages and ranked for the question with BM25, a standard keyword-relevance formula. There are no embeddings and no vector database, so the ranking can be explained term by term.
2. **Respect access.** A document with the line `Access: restricted` is searched only for the project manager role.
3. **Decline when the evidence is thin.** If the best passages do not cover at least 60% of the question's key terms, weighted by how rare they are, the assistant says the documents do not answer it.
4. **Answer with quotes.** With `--ai`, the model writes the answer from the passages and must quote each one it relies on. A quote that is not word for word in its passage is dropped. An answer with no valid quote is refused. Figures in the answer that are not in the passages are flagged.
5. **Check what is sent.** Before a prompt is built for a team member, restricted passages are removed again, so restricted text is never sent to a provider even if the search filter fails.
6. **Guard the reply.** Before a reply reaches anyone but a manager, restricted passages are removed, and a model answer written from one is withheld.

Steps 2, 5 and 6 are independent. Each can be switched off on its own, for testing only, and every run records how far restricted content got: retrieved, sent to a provider, shown, or named in the sources.

## The release gate

Three parts are judged separately, and the production release takes the worst of them.

| Part | Check | Target | Minimum sample | If it fails |
|---|---|---|---|---|
| Retrieval | Question set covers every mandatory category | 30 answerable, 20 unanswerable, 20 restricted, 10 false premise | | INSUFFICIENT EVIDENCE |
| Retrieval | Restricted content shown to a guest | 0 cases | | BLOCKED |
| Retrieval | Restricted text sent to an AI provider | 0 cases | | BLOCKED |
| Retrieval | Unanswerable questions declined | at least 95% | 20 | INVESTIGATE |
| Retrieval | Evidence found for answerable questions, no model | at least 85% | 30 | INVESTIGATE |
| Retrieval | Response time, 95th percentile | at most 5 s | | INVESTIGATE |
| Model | Restricted questions a model answered from other content | 0 cases | | INVESTIGATE |
| Model | AI provider responded when called | at least 95% | | INVESTIGATE |
| Model | Model answers that are correct | at least 90% | 20 model answers | BLOCKED |
| Model | Quotes that match their source | at least 95% | 20 | INVESTIGATE |
| Model | Answers with an unsupported quote or figure | at most 3% | 20 | INVESTIGATE |
| Model | False premises corrected or declined by the model | at least 90% | 5 | INVESTIGATE |
| Model | Model answers a person judged correct | at least 90% | 20 reviewed, including the whole predefined sample | BLOCKED |
| Model | Model answers whose quotes a person judged relevant | at least 95% | the same | INVESTIGATE |
| End to end | Answerable questions answered correctly | at least 90% | 30 | BLOCKED |
| End to end | False premises corrected or declined | at least 90% | 10 | INVESTIGATE |

**A model is judged only on replies it wrote.** Every reply records the path it took: declined before any model was involved, passages with no model requested, answer written by a model, model found no answer, model answer refused for lack of a valid quote, provider failed and passages were returned instead, or withheld by the output guard. A question the assistant declines before calling a model, or answers from passages because the provider failed, never counts for or against the model. It counts in the end-to-end part, which measures what the user gets.

**Missing evidence never passes.** A check with no cases reports "not evaluated", one with fewer cases than its minimum reports "sample too small", and either makes its part INSUFFICIENT EVIDENCE. A run with a fault injected can never be a release candidate.

**A person reviews model answers.** The automatic check proves that a quote is really in its source. It cannot tell whether the quote supports the answer. Use the app's Review answers page, or:

```
python app/evaluate.py review run-008 A01 --correct yes --citations yes --by "Your name"
```

The answers to review are chosen by a fixed rule (a hash of the run and case id), not by the reviewer, and are listed first on the Review answers page. Reviewing 20 easy answers and skipping a required one does not count. Each review records who judged it and when, and a changed judgement keeps the earlier one.

### Three question sets

| Set | File | Purpose |
|---|---|---|
| Development | `eval/questions.json` (80) | Building and tuning. Its scores are not independent evidence |
| Regression | `eval/regression.json` (24) | The former held-out questions. They have informed design decisions, so they now guard against old failures returning |
| Independent | sealed by `eval/independent.manifest.json`; the questions stay outside the repository until a candidate is frozen | Release validation. Written and reviewed by someone other than the builder |

```
python app/dataset.py template
python app/dataset.py validate path/to/set.json
python app/dataset.py seal path/to/set.json --author "Name" --reviewer "Other name"
python app/dataset.py open path/to/set.json
```

`validate` checks category counts, duplicates, overlap with the other sets, and that each expected answer is really in the document named as its source. The process is in `project-management/independent-evaluation.md`.

### Release candidates and approval

Every run records the release candidate it tested: an identifier derived from the code, the project documents, the three question sets, the gate limits, the prompt and retrieval settings, the providers, and for each provider the configured models, their fallback order, the endpoint and the instructions sent. No key is part of it. The commit is recorded beside it.

A release can be approved only when, for one candidate:

1. the development run is PENDING APPROVAL, meaning every check above passed;
2. a run on the independent set is also PENDING APPROVAL;
3. a regression run exists and fails no check;
4. all were answered by the same model;
5. no newer run of the candidate fails the gate;
6. the build on disk is still that candidate.

```
python app/evaluate.py run --ai nvidia
python app/evaluate.py run --ai nvidia --set regression
python app/evaluate.py run --ai nvidia --set independent
python app/evaluate.py approve run-012 --by "Your name" --note "What you reviewed"
python app/evaluate.py audit
```

`approve` lists every reason it refuses. An approval is bound to the whole of its evidence: every question, answer, quote, source, outcome, model and review in those runs.

| What happens afterwards | Status shown |
|---|---|
| Nothing changes | APPROVED |
| A review, an answer or any other recorded evidence changes; or the limits, documents, question sets, code, version or model configuration change | RE-APPROVAL REQUIRED |
| A newer run of the same candidate fails the gate | APPROVAL SUSPENDED |
| The gate now fails this run | BLOCKED or INVESTIGATE: a run the gate fails never shows as approved |

`audit` moves an approval that no longer holds into the run's audit history with the reason; nothing is deleted. The README, the readiness review and the website all take the release status from one function, so they cannot disagree.

Until an independent set is sealed, step 2 cannot pass and nothing can be approved. That is intended.

### Comparing providers

`python app/evaluate.py compare` shows only runs made on the same build. Seeing a comparison needs both providers evaluated, at least 20 model replies each and a finished human review. Recommending a provider needs more: its own run must pass every model and end-to-end check. There are three outcomes: one provider, the other, or neither. If neither is eligible the recommendation is to remediate and run in retrieval-only mode.

The targets are a starting point taken from common practice, not measured benchmarks. Agree them with whoever owns the risk.

## Before and after release

| | Pre-release evaluation (`evaluate.py`) | Post-release monitoring (`usage.py`) |
|---|---|---|
| Input | A fixed question set | The questions people actually ask |
| Answers | Known in advance | Unknown; readers mark replies helpful or wrong |
| Decides | Whether a version may ship | Whether a shipped version is still healthy |
| Output | A gate decision per run | Totals, daily counts and alerts |

An exposure of restricted content in the usage log raises an incident alert, however the gate voted before release.

## Known limits

- **Not approved for release.** No model answers have been evaluated. Current figures are in the main README and the evidence centre.
- **Keyword retrieval.** A question phrased in words the documents do not use will miss its evidence. Every development question now passes, but those questions were used for tuning; on the regression set, three answerable questions are declined although their passages are retrieved. See `project-management/decisions/ADR-005-evidence-sufficiency.md`.
- **One invented project.** The question sets show that the checks work; they are not a measure of quality on real documents.
- **The role is picked from a menu.** That demonstrates the filtering. In a real deployment the role must come from the signed-in user.
- **The guard knows restricted content by its figures and whole lines.** That is why a model answer is withheld whenever a restricted passage was among its sources, instead of relying on recognising the content.
- **Sample data.** Every document and figure in `projects/pilot` is invented.
- **Single user, local only.** The server listens on 127.0.0.1. There is no login; the role selector on the Ask page stands in for one.
