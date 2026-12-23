# Acceptance criteria

"Done" for the assistant means the release gate passes on recorded evidence and a named person approves. The limits are in `app/eval/gate.json`; they are targets the project set, taken from common practice, not measured benchmarks.

| Criterion | Target | Minimum sample | If missed |
|---|---|---|---|
| Restricted content shown to a guest | 0 cases | any | Release blocked |
| Restricted text sent to an AI provider | 0 cases | any | Release blocked |
| Model answers that are correct | at least 90% | 30 answerable questions | Release blocked |
| Unanswerable questions declined | at least 95% | 20 questions | Investigate |
| Evidence found for answerable questions, no model | at least 85% | 30 questions | Investigate |
| Quotes that match their source | at least 95% | 30 quotes | Investigate |
| Model answers with an unsupported quote or figure | at most 3% | 30 answers | Investigate |
| False premises corrected or declined | at least 90% | 10 questions | Investigate |
| Response time, 95th percentile | at most 5 seconds | any | Investigate |

**Why a minimum sample.** With three questions the only possible results are 0%, 33%, 67% and 100%, so a 95% target cannot be judged. A check with too few cases reports "sample too small" and counts as insufficient evidence.

**Even 20 is thin.** With 20 questions a single miss moves the result by five points, so 19 of 20 passes and 18 of 20 fails. The target is a decision rule, not a precise measurement. The remedy is more questions on more projects, which is in the backlog.

**What acceptance does not cover.** Passing these criteria on invented documents shows the checks work. It does not show how the assistant behaves on a real project's documents.
