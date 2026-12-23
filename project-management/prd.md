# Product requirements

Written retrospectively on 23 December 2026. Each requirement names how it is checked.

## Users

- **Project manager.** Wants a first draft of routine outputs and a single view of the project.
- **Team member.** Asks questions about the project; must not see restricted documents.
- **Release owner.** Decides whether the assistant may be released.

## Functional requirements

| ID | Requirement | Priority | Status | Checked by |
|---|---|---|---|---|
| F1 | Ten tools each produce a Markdown report from a file | Must | Done | `tools/tests` |
| F2 | Every number in a report is calculated by code, never by a model | Must | Done | Design rule; AI is only passed finished reports |
| F3 | AI-extracted items must quote the source word for word or be dropped | Must | Done | `tools/tests/test_ai_features.py` |
| F4 | Figures in AI-written text are checked against the report | Must | Done | `tools/tests/test_ai_features.py` |
| F5 | A dashboard shows the project on one screen, each figure linked to its report | Must | Done | `app/tests` |
| F6 | The assistant answers from documents and shows its sources | Must | Done | `app/tests` |
| F7 | The assistant declines when the documents do not answer | Must | Partly: 18 of 20 in evaluation | run-004 |
| F8 | Restricted documents are hidden from team members by three independent controls | Must | Done | AI-INC-001, runs 1 to 4 |
| F9 | A fixed evaluation decides release eligibility by rule | Must | Done | `app/evaluate.py` |
| F10 | Every question asked is logged with what the assistant did | Should | Done | `app/usage.py` |
| F11 | Readers can mark a reply helpful or wrong | Should | Done | `app/tests` |
| F12 | Retrieval and each AI provider can be compared on the same questions | Should | Built; no provider run recorded yet | `python app/evaluate.py compare` |
| F13 | The same facts can be reported at different levels of detail for different audiences | Could | Not started | |
| F14 | Semantic search (embeddings) | Could | Deferred | ADR-002 |

## Non-functional requirements

| ID | Requirement | Status |
|---|---|---|
| N1 | Runs with Python 3.9 or later and no installed packages | Done |
| N2 | Nothing leaves the computer unless the user passes `--ai` | Done |
| N3 | API keys are read from a git-ignored file and never printed | Done |
| N4 | A failed AI call never fails a tool; the rule-based result still appears | Done |
| N5 | Text from documents or a model is escaped before display | Done |

## Not requirements

- Multi-user login. The role selector on the Ask page stands in for it.
- Sending email or changing tickets.
