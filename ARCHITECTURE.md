# Architecture

A short tour. The decisions behind it are in [`project-management/decisions/`](./project-management/decisions/).

## One rule

Code does the arithmetic. AI reads and writes text. Code then checks the AI. Without the `--ai` option no model is called at all, and the whole application still works.

## The parts

```mermaid
flowchart TD
    A[Project data: issues, plans, notes, documents] --> B[Ten project management tools]
    A --> D[Document assistant]
    B --> C[Dashboard and reports]

    D --> E[Search the documents]
    E --> F[Access check and evidence check]
    F -->|optional| G[AI provider: NVIDIA or Gemini]
    F -->|no model| H[Source passages]
    G --> I[Verify quotes and figures, guard the reply]
    I --> J[Answer with sources]

    D --> K[Evaluation: fixed question sets]
    K --> L[Human review of model answers]
    L --> M[Release gate]
    M --> N[Release decision by a named person]
    J --> O[Usage log, feedback and alerts]
```

| Part | Where | What it does |
|---|---|---|
| Tools | `tools/` | Ten command-line programs. Each reads a CSV, JSON or text file and writes a Markdown report. Each has its rule written in `tools/README.md` |
| AI layer | `tools/ai_assist.py` | One small module for every provider: reads keys from `.env`, retries, falls back to a second model, and holds the checks on AI output |
| App | `app/deliveryiq.py` | A local web server over the tools. No framework |
| Assistant | `app/knowledge.py` | Splits the project's documents into passages, ranks them by keyword (BM25), decides whether the evidence is sufficient, and optionally asks a model to write the answer |
| Evaluation | `app/evaluate.py` | Runs fixed question sets through the assistant, scores each reply by rule, applies the release gate, records approvals |
| Monitoring | `app/usage.py` | Logs each question asked in the app, with feedback and alerts |
| Evidence | `app/evidence.py`, `app/management.py` | Generate the status tables and management documents from the recorded runs |
| Website | `website/build.py` | Generates the static site in `docs/` from the same code and evidence |

## How a question is answered

1. **Search.** The question's key terms are matched against passages. A team member's search leaves out passages from restricted documents.
2. **Evidence check.** If the best passages cover too little of the question, the assistant declines before any model is involved.
3. **Pre-model check.** Restricted passages are removed again before a prompt is built, so restricted text is not sent to a provider even if step 1 failed.
4. **Model, if requested.** The model must return an answer with quotes. Each quote is checked against its source; an answer with no valid quote is refused.
5. **Output guard.** Restricted content is removed from the reply, and an answer written from it is withheld.

Steps 1, 3 and 5 are independent controls. Each can be switched off on its own in a test, which is how the incident review was produced.

## How a release decision is made

Each evaluation run records the release candidate it tested: the code, the documents, the question sets, the gate limits, the prompt, and the configured models. The gate judges retrieval, the model's own replies, and the end-to-end result separately. Missing evidence never passes. An approval needs a passing run on the development questions and on a separately written, sealed question set, plus a named person, and it stops counting if any of that evidence changes. Details: [`app/README.md`](./app/README.md).

## Deliberate limits

- **Standard library only.** Anyone with Python can run it. A semantic search option exists as an optional extra and is not part of the default (ADR-001, ADR-004).
- **Keyword search.** Explainable and dependency-free; it misses questions worded differently from the documents (ADR-002, ADR-005).
- **No public live AI.** The website shows recorded results. Live AI runs on your own computer with your own key (ADR-003).
- **The role is chosen from a menu.** That demonstrates the filtering. It is not authentication.
