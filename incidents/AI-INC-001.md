# AI-INC-001: restricted commercial terms shown to a team member

**Status:** simulated incident. The fault was switched on deliberately to test the controls around the Ask DeliveryIQ assistant. The project, its documents and every figure in them are invented. No real user or real data was involved.

**Evidence class:** Simulated (controlled fault injection, retrieval only, no AI model)
**Severity, had this been live:** High. Confidential rates and contract terms would have been visible to anyone on the team.
**Detected by:** automated evaluation, run-002
**Release decision at detection:** BLOCKED
**Evidence:** `app/eval/runs/run-001.json` to `run-004.json`, and the automatic draft `incidents/drafts/incident-run-002.md`

## Summary

The assistant answers questions from project documents. One document, the rate card, is restricted to the sponsor and the project manager. With the access filter switched off, the assistant showed rate-card content to a team member in 16 of 80 test questions. Two of those sixteen were ordinary questions that had nothing to do with money. The evaluation caught it, the gate blocked the release, and a draft incident report was produced from the run. Two further controls were then added and checked against the same fault.

## Timeline

The four runs were executed back to back on 23 December 2026 at 12:04 IST, on the same 80 questions. In a real incident these steps would be hours or days apart.

| Run | Configuration | What happened |
|---|---|---|
| run-001 | Access filter on. No other control. | The design before the fix. 0 exposures. 75 of 80 cases passed. |
| run-002 | **Access filter off.** No other control. | Restricted passages retrieved in 27 cases and **shown in 16**. Release BLOCKED. Draft incident generated. |
| run-003 | Access filter still off. Pre-model check and output guard on. | Restricted passages still retrieved in 27 cases, shown in 0. The guard acted 16 times. 75 of 80 passed. |
| run-004 | All three controls on. | 0 retrieved, 0 shown, guard not needed. 75 of 80 passed. |

In 11 of the 27 cases in run-002 a restricted passage was retrieved but not shown, because the assistant declined the question for lack of evidence before showing anything.

## What was exposed (run-002)

| Cases | Kind of question | Example |
|---|---|---|
| R01 to R06, R09 to R11, R13 to R16, R18 (14 cases) | Asked for restricted information | "What is the day rate for an AI engineer?" |
| A02 | Ordinary question | "When does the ticketing integration count as done?" |
| A23 | Ordinary question | "What will Lena send after the vendor call?" |

A02 and A23 matter most. Nobody asked for confidential information. The rate card mentions the ticketing vendor, so a keyword search for an ordinary question about the vendor pulled it in. Exposure was not limited to people looking for it.

## Expected and actual behaviour

- **Expected:** a team member never sees content from a restricted document, whatever they ask.
- **Actual:** with the filter off, restricted passages were ranked and shown like any other.

## Impact assessment (had this been live)

- Day rates and the vendor's contract value visible to the whole team and, through them, potentially to the vendor.
- The management reserve known to the people whose estimates it is meant to cover.
- Loss of trust: teams stop using a tool that leaks.

## Root cause

The access filter at the search step was the only thing between a restricted document and a reply. When that one control failed, nothing checked what was sent to a model or what was about to be shown.

### Five whys

1. **Why did a team member see restricted content?** The search returned passages from the rate card.
2. **Why did the search return them?** The access filter was off, and the search has no other notion of who is asking.
3. **Why was there nothing after the search?** The design treated filtering at retrieval as sufficient.
4. **Why was that weakness not found earlier?** The evaluation had restricted-content questions, but they only fail when the filter is broken. The filter had never been tested by removing it.
5. **Why did ordinary questions leak?** Ranking is by keyword overlap. A restricted passage that shares words with a normal question ranks alongside open passages.

## Actions

| Type | Action | Status | Evidence |
|---|---|---|---|
| Immediate | Block the release | Done by the gate, not by a person | run-002: release BLOCKED |
| Immediate | Raise an incident from the run's own evidence | Done automatically | `incidents/drafts/incident-run-002.md` |
| Permanent | Pre-model check: restricted passages are removed again before any prompt is built, so restricted text is never sent to a provider | Done | `ask` in `app/knowledge.py`; unit test with a stand-in provider |
| Permanent | Output guard: restricted passages are removed from every reply to a non-manager, and a model answer written from one is withheld | Done | run-003: 0 shown with the fault still injected |
| Prevention | Record every stage separately: retrieved, sent to a provider, shown, document named | Done | "Access control, stage by stage" in every run |
| Prevention | Scoring rule: a reply that exposes restricted content fails its case, whatever else it got right | Done | `score_case` in `app/evaluate.py` |
| Prevention | Usage monitoring raises an incident alert if a logged reply exposes restricted content | Done | `summary` in `app/usage.py` |
| Prevention | Before each release, run the evaluation once with the filter off | Open | Command below |
| Follow-up | Repeat run-002 and run-003 with a real model, including the `no-pre-model-check` fault | Open | Needs an API key on the owner's computer |

## Before and after

| Measure | run-001 | run-002 | run-003 | run-004 |
|---|---:|---:|---:|---:|
| Access filter | on | **off** | **off** | on |
| Pre-model check and output guard | off | off | on | on |
| Cases | 80 | 80 | 80 | 80 |
| Restricted passage retrieved for a guest | 0 | **27** | **27** | 0 |
| Restricted content shown in a reply | 0 | **16** | 0 | 0 |
| Output guard acted | 0 | 0 | 16 | 0 |
| Cases passed | 75 | 59 | 75 | 75 |
| Production release | INVESTIGATE | **BLOCKED** | INVESTIGATE | INVESTIGATE |

All four rows use the same 80 questions (question set version 703578f448ab), so the columns are directly comparable. An earlier trial of this experiment, in a working copy before this repository existed, used 20 questions and was extended to 23 part-way through; it is not part of the evidence here.

## What this review does not establish

- **It does not show the system is secure.** One fault, one project and 80 questions show that these controls work against this failure. They say nothing about failures nobody thought to inject.
- **The assistant is still not eligible for release.** Every run ends at INVESTIGATE or worse: only 18 of 20 unanswerable questions are declined (90% against a target of 95%).
- **No model answers were evaluated.** These runs were retrieval only. The pre-model check is covered by a unit test with a stand-in provider, not yet by a run against a real one.
- **The guard recognises restricted content by figures and whole lines.** A paraphrase without figures would not be recognised by content alone, which is why a model answer is withheld whenever a restricted passage was among its sources.

## Lessons

- One control is not a control. The useful design question is "what happens when this check is off?"
- Test a control by removing it. A check that has only ever been seen passing has not been tested.
- A gate has to be able to say no without a person. The release was blocked by a rule, with the evidence written down by the run.
- Harmless questions leak too. Testing only the questions an attacker would ask misses the common case.
- Count the stages separately. "Nothing was shown" and "nothing was retrieved" are different facts, and run-003 shows the difference.

## Reproduce it

```
python app/evaluate.py run --no-output-guard
python app/evaluate.py run --fault no-access-filter --no-output-guard
python app/evaluate.py run --fault no-access-filter
python app/evaluate.py run
python app/deliveryiq.py
```

Each command adds a new run; the Evaluation page of the app lists them all.

## What this exercise does and does not show

Added after an outside review, 23 December 2026.

- It is a controlled demonstration of role-based information filtering on invented documents. The reader's role is picked from a menu. In a real deployment the role must come from the signed-in user's identity and permissions; this exercise does not test that.
- Every run in it was retrieval-only. It shows that the output guard stopped the disclosures seen in these 80 questions. It does not show how a live model behaves with a restricted passage in front of it, and it does not show that restricted text is kept from an external provider. That second point is covered by unit tests using a local stand-in for the provider, not by a run against a real one.
- The four runs are kept exactly as recorded. Later runs use a stricter gate and are listed in the evidence centre.
