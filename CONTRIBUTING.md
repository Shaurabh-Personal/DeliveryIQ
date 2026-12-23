# Contributing

This is a personal portfolio project, so I am not looking for feature contributions. Corrections and bug reports are welcome.

## Running it

See [QUICKSTART.md](./QUICKSTART.md). There is nothing to install.

## Before proposing a change

```
python -m unittest discover -s tools/tests
python -m unittest discover -s app/tests
```

Both must pass. If you change anything that a generated page reports, also run:

```
python app/evidence.py
python website/build.py
```

The consistency tests fail when the README, the management documents or the website disagree with the recorded evidence.

## Ground rules

- Standard library only for the default application.
- No figure is typed into a document by hand. Figures come from a test run or an evaluation run and carry an evidence class: measured, simulated, target or not evaluated.
- Recorded evaluation runs are never edited. A correction is a new run.
- No real project data, customer names or keys.
