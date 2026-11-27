# Contributing

Thanks for looking. The useful changes are the ones that keep the models
honest: a credit rule that still sums to one, a test that would have caught a
drift, or a clearer sentence in the methodology.

## Setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
make demo
```

`make demo` is offline. It generates the synthetic year, builds the dbt
project, scores Markov and Shapley, and fails if attributed revenue does not
match closed-won.

## Before you open a pull request

- `make ci` (ruff, the demo, sqlfluff).
- If you change a weight rule, update `forgepath/weights.py`, the dbt macro
  `attribution_weights`, and the rows in `dbt/seeds/weight_case_expected.csv`.
- If you change the simulator, re-run `make demo` and update the measured
  numbers in the README. Do not invent a figure.
- Keep the synthetic banner. Do not add real CRM or ads extracts.

## Branch names

Use a short lowercase name. Describe the decision in the pull request, not
just the files.

## Reporting bugs

Use the bug template and include the seed, the model, the scope, and the
lookback.
