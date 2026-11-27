# Runbook

## Demo, local

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
make demo
make dashboard
```

Dashboard: http://127.0.0.1:8741

`make demo` is offline. Expect it to finish in well under a minute on a
laptop. The generator writes about 31,000 clicks and 31,000 sessions.

If a step fails, the Makefile stops. Fix that step. Do not skip ahead to the
dashboard with a half-built warehouse.

## What each target does

| Target | Action |
| --- | --- |
| `make generate` | Parquet extracts plus an empty credits file. |
| `make journeys` | Generate, then `dbt run` through `int_markov_paths`. |
| `make score` | Journeys, then Markov and Shapley. |
| `make build` | Score, then full `dbt build` including tests. |
| `make demo` | Build, pytest, and `python -m forgepath.report`. |
| `make dashboard` | Streamlit. Requires the warehouse. |
| `make lint` | ruff. |
| `make lint-sql` | sqlfluff with the dbt templater. |
| `make ci` | lint, demo, lint-sql. |
| `make clean` | Deletes raw files, the warehouse, and dbt artifacts. |

`forgepath.report` exits 1 when the largest reconciliation gap exceeds $0.05.
`data/results.json` is gitignored. The README is the checked-in copy of seed 42.

## DuckDB file

Path: `data/warehouse.duckdb`, override with `DUCKDB_PATH`.

Schemas:

| Schema | Contents |
| --- | --- |
| `raw` | Parquet views, rebuilt every run. |
| `derived` | `channel_credits` view over the Python parquet. |
| `staging` | Views. |
| `intermediate` | Tables. |
| `marts` | Tables the dashboard reads. |
| `qa` | Weight-case seeds and fixture models. |

The dashboard opens the file read-only and closes it. Do not run `dbt build`
while a process holds a read-write connection. Streamlit does not.

## Failure modes

**Hook fails on `read_parquet`.** `RAW_DIR` or `CREDITS_PATH` does not point
at a file. Run `make generate`. Paths in the Makefile are absolute.

**`int_markov_paths` is missing when scoring.** You ran
`python -m forgepath.run_data_driven` before dbt. Use `make score`.

**Reconciliation test fails.** A model allocated more or less than CRM.
Look at `marts.fct_reconciliation`. Usual causes: a new model that does not
emit `unattributed`, a half-life that was summed three times into one row, or
a join that duplicated touches before the credit macro.

**Fixture weight test fails.** `forgepath.weights` and
`dbt/macros/attribution_weights.sql` drifted. Update the seed from the Python
function only after you intend the new numbers, and say so in the changelog.

**Dashboard is empty.** The process started before `make demo` finished, or
`DUCKDB_PATH` points somewhere else. The app shows that error on purpose.

**`dbt` prints that 1.10 is deprecated.** The project is pinned to the 1.10
line we tested. Upgrading the adapter is a deliberate change, not a drive-by.

## Docker

```bash
docker compose up --build
```

The image build needs the network for wheels. After that, `make demo` inside
the container is offline. The service then serves the dashboard on port 8741.
Data lives in the container filesystem. `docker compose down` drops it unless
you copy the warehouse out.

## Snowflake

1. `pip install dbt-snowflake`.
2. Create database `FORGEPATH` (or set `SNOWFLAKE_DATABASE`) and schemas `raw`,
   `derived`, `staging`, `intermediate`, `marts`, `qa`.
3. Load each parquet file into `raw.<name>` with the columns in the data
   dictionary. Load `channel_credits` into `derived.channel_credits` after you
   have scored paths. Column names are lowercase.
4. Export `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`, and
   optionally role and warehouse. See `.env.example`.
5. `cd dbt && dbt build --target snowflake`.

The DuckDB hook that runs `read_parquet` is not used on this target. Scoring
still happens in Python. Export `int_markov_paths` to a local DuckDB or
parquet, run `python -m forgepath.run_data_driven` against a file that contains
that table in schema `intermediate`, then load the resulting parquet to
`derived.channel_credits` and rebuild the marts that depend on it
(`tag:needs_data_driven`).

Do not point this at a production role that can write raw CRM tables. Use a
transformer role whose write access starts at the analytics schemas.

## BigQuery

Same shape as Snowflake.

1. `pip install dbt-bigquery`.
2. Set `BIGQUERY_PROJECT`, `BIGQUERY_DATASET`, `BIGQUERY_KEYFILE`,
   `BIGQUERY_LOCATION`.
3. Load raw tables into the dataset. The profile uses a single dataset. If you
   need separate datasets per schema, override `generate_schema_name` for that
   target before you run. The DuckDB demo uses one file and several schemas.
4. `cd dbt && dbt build --target bigquery`.

`dbt/macros/cross_db.sql` dispatches date differences, day shifts, `power`,
string aggregation, email domain, and month truncation. If BigQuery rejects a
macro, fix the `bigquery__` body. Do not special-case the model SQL.

## Going from synthetic to a real extract

1. Map the real exports onto the source columns. Do not skip identity links
   and then expect ad clicks to resolve.
2. Remove or disable `dbt/tests/assert_accounts_are_synthetic`. It will fail
   as soon as an account is not flagged synthetic. That failure is the point
   of the test in this portfolio.
3. Keep the reconciliation tests. They are the production tests.
4. Re-estimate before you trust ROAS. A real unresolved rate and a real sales
   cycle will move time decay and Markov. Re-read
   `docs/attribution-methodology.md` with the new ranks in front of you.
5. Do not paste this README's dollar table into a board deck. Those dollars
   are seed 42.

## Logs

dbt writes `dbt/logs` and `dbt/target`. Both are gitignored. `dbt build`
prints the failing test's compiled SQL under `dbt/target` when a singular
test returns rows.
