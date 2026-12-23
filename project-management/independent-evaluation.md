# Independent evaluation: how the release-validation questions are written and kept

**Status:** No independent set exists yet. Until one is sealed and a release candidate passes on it, nothing can be approved.

## Why

A release decision should rest on questions nobody could tune against. The 80 development questions were in view while retrieval was tuned. The 24 questions that used to be held out have since been used to study the evidence rule, so they are now a regression set: they guard against old failures coming back and no longer count as independent.

| Set | Questions | Purpose | Who may see it during development |
|---|---:|---|---|
| Development | 80 | Building and tuning | Everyone |
| Regression | 24 | Previously seen failures must not return | Everyone |
| Independent | 100 proposed (40 answerable, 25 unanswerable, 20 restricted, 15 false premise) | Release validation | Its author and reviewer only, until a release candidate is frozen |

The proposed sizes give some margin above the gate's minimum of 30, 20, 20 and 10. They are a proposal, not a result. The gate's limits are not lowered to make approval easier.

## Who writes it

The author must not be whoever built or tuned the application, and should not have read the failure analysis in `evidence/`. In order of preference:

1. Another person writes the questions from the project documents alone, and a second person checks each expected answer.
2. The owner writes them from the documents alone, without looking at the earlier question sets or the failure analysis, and another person reviews them.

The seal records who wrote and who reviewed, and records it when they are the same person.

## What to write

Start from `python app/dataset.py template`. Each question has an id, a kind, the question, the content a correct reply must contain, and the document that holds the answer. Spread the questions over these variations, and mark each one:

- unfamiliar-terms: wording the documents do not use
- abbreviation
- multi-document: the answer needs two documents
- ambiguous: more than one reading
- outdated: an older version of a document says something different
- conflicting: two documents disagree
- partial: only part of the answer is in the documents
- numerical: the answer needs a figure read correctly

Do not copy or rephrase development or regression questions. The validator rejects near-duplicates.

## Steps

```
python app/dataset.py validate C:\somewhere-outside-the-repository\independent.json
python app/dataset.py seal     C:\somewhere-outside-the-repository\independent.json --author "Name" --reviewer "Other name"
```

`validate` checks category counts, duplicate ids and questions, overlap with the other two sets, that every expected answer is really present in the document named as its source, that restricted questions point at a restricted document, and that unanswerable questions name no source. It does not run the assistant.

`seal` stores only the file's hash, its counts and the two names in `app/eval/independent.manifest.json`. Commit that file. Keep the questions out of the repository until the release candidate is frozen.

Sealing changes the release candidate, because the question sets are part of its identity. So seal first, then freeze the candidate, then:

```
python app/dataset.py open C:\somewhere-outside-the-repository\independent.json
python app/evaluate.py run --ai <provider>
python app/evaluate.py run --ai <provider> --set regression
python app/evaluate.py run --ai <provider> --set independent
```

`open` refuses a file whose hash differs from the seal. Review the model answers of the development and independent runs, then `python app/evaluate.py approve <development run>`.

## After it has been used

Once independent results have guided a fix, those questions are no longer independent. Move them into the regression set and write new ones for the next release candidate.
