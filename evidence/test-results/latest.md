# Test results

Run 2026-12-24T00:23:33+05:30 (Python 3.13.18 on Linux, app version 0.6.0, commit 378c40f).

| Suite | Tests | Result | Time |
|---|---:|---|---:|
| `tools/tests` | 96 | all passed | 3.210 s |
| `app/tests` | 123 | all passed | 7.247 s |

Reproduce:

```
python -m unittest discover -s tools/tests -v
python -m unittest discover -s app/tests -v
```

## `tools/tests`

```text
----------------------------------------------------------------------
Ran 96 tests in 3.210s

OK
```

## `app/tests`

```text
----------------------------------------------------------------------
Ran 123 tests in 7.247s

OK
```
