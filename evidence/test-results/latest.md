# Test results

Run 2026-12-24T01:45:33+05:30 (Python 3.13.18 on Linux, app version 0.6.0, commit cd86fb5).

| Suite | Tests | Result | Time |
|---|---:|---|---:|
| `tools/tests` | 96 | all passed | 2.649 s |
| `app/tests` | 124 | all passed | 6.610 s |

Reproduce:

```
python -m unittest discover -s tools/tests -v
python -m unittest discover -s app/tests -v
```

## `tools/tests`

```text
----------------------------------------------------------------------
Ran 96 tests in 2.649s

OK
```

## `app/tests`

```text
----------------------------------------------------------------------
Ran 124 tests in 6.610s

OK (skipped=1)
```
