# Forgepath

[![Python](https://img.shields.io/badge/python-3.12-3776AB)](https://www.python.org/)
[![dbt](https://img.shields.io/badge/dbt-1.10%20%2B%20DuckDB-FF694B)](https://www.getdbt.com/)
[![CI](https://github.com/subash-gtm-pm/forgepath-attribution/actions/workflows/ci.yml/badge.svg)](https://github.com/subash-gtm-pm/forgepath-attribution/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Forgepath is the pipeline-attribution system for **Lumenforge**, a fictional
enterprise software company. The CMO is being told three different stories
about the same closed-won dollars: paid social opened the account, the demo
form was direct, and the SDR closed it. This project puts those stories in one
reconciled table.

**Every number in this repository is synthetic.** Lumenforge, its accounts, and
its campaigns were simulated. Do not present them as a real customer's
pipeline, spend, or ROI.

## The business problem

Enterprise deals take months and pass through ads, content, webinars, outbound
email, and an SDR. Last-touch gives the last tracked event the whole deal.
On this dataset that last event, before the opportunity exists, is usually the
demo form with an empty referrer. Last-touch then reports that **direct**
sourced the revenue, and the ad invoice looks worthless.

Finance will not accept a model that does not add up. Every model here,
including Markov and Shapley, is forced to allocate 100% of closed-won revenue
and 100% of created pipeline. The argument becomes "which split do we trust",
not "whose spreadsheet is missing $400k".

## Results at a glance

Measured from `make demo` with seed `42`, fiscal window 1 Oct 2025 through
15 Oct 2026. These are the warehouse totals, not targets the generator was
tuned to hit after the fact.

| Measure | Value |
| --- | --- |
| Closed-won revenue | $6,092,300 |
| Won deals | 87 |
| Average won amount | $70,026.44 |
| Created pipeline | $11,152,900 |
| Open pipeline | $2,262,000 |
| Media + program + SDR cost | $1,880,000 |
| Blended ROAS | 3.24x |
| Blended CAC | $21,609.20 |
| Payback at 78% gross margin | 4.75 months |

Sourced revenue, 180-day lookback, seed 42:

| Claim the model makes | Measured |
| --- | --- |
| Last-touch gives direct | $5,143,500 (84.4%) |
| First-touch gives paid social | $2,283,600 (37.5%) |
| First-touch gives paid search | $1,150,900 |
| Outbound email, first-touch and last-touch | 13.7% on both |
| No in-window touch (unattributed) | $112,300 |
| Partner on first-touch at 90 days | $0 |
| Partner on first-touch at 180 days | $401,800, which the 90-day window calls direct |

Outbound email program cost is $54,000. First-touch and last-touch both assign
it $836,500 of sourced revenue, ROAS 15.49. Paid social media cost is $330,000.
First-touch ROAS on that cost is 6.92. Time decay (14-day half-life) ROAS is
0.29. Shapley ROAS is 0.75. The invoice did not change. The credit did.

Identity, same run: 31,000 ad clicks, 282 stitched to an account.
Unresolved click cost is $761,680 of $770,000 in media. The journey graph only
sees resolved accounts. The cost tables still carry the anonymous clicks, which
is why a channel can look helpful on first-touch and expensive on ROAS at the
same time.

Reconciliation gap across every model, scope, lookback, and half-life: under
one billionth of a dollar. The test fails above five cents.

## Architecture

```mermaid
flowchart LR
  subgraph extracts [Synthetic source extracts]
    ads[Google and LinkedIn clicks plus spend]
    web[Web sessions]
    seq[Northstar sequencer]
    hall[Hallway webinars]
    crm[CRM accounts, contacts, opportunities, meetings]
  end
  extracts --> stg[dbt staging]
  stg --> ident[Identity graph]
  ident --> touch[Sessionized account touches]
  touch --> opp[Opportunity windows]
  touch --> path[Account paths]
  opp --> rules[SQL credit rules]
  path --> dd[Python Markov and Shapley]
  rules --> marts[Channel, campaign, and economics marts]
  dd --> marts
  marts --> dash[Streamlit CMO view]
  marts --> recon[Reconciliation tests]
```

DuckDB is the demo warehouse. `dbt/profiles.yml` also has Snowflake and
BigQuery outputs. The few non-portable functions sit in `dbt/macros/cross_db.sql`.

## Lineage

```mermaid
flowchart TD
  raw[raw parquet views] --> stg[staging views]
  stg --> bridges[int_identity_bridges]
  stg --> email[int_email_account]
  stg --> union[int_touches_union]
  bridges --> resolved[int_touches_resolved]
  email --> resolved
  union --> resolved
  resolved --> sess[int_touches_sessionized]
  sess --> opp[int_opportunity_touches]
  sess --> paths[int_markov_paths]
  opp --> credits[fct_touch_credits]
  paths --> py[channel_credits.parquet]
  py --> driven[fct_data_driven_credits]
  credits --> channel[fct_channel_attribution]
  driven --> channel
  channel --> econ[fct_unit_economics]
  channel --> recon[fct_reconciliation]
  credits --> campaign[fct_campaign_attribution]
```

## Quickstart

Requires Python 3.11+.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
make demo
make dashboard
```

Open [Forgepath](http://127.0.0.1:8741).

`make demo` does not call the network. It generates the year, builds journeys,
scores the two data-driven models, runs `dbt build` (models and tests), runs
pytest, and prints `data/results.json`.

Docker, after the image has been built (the build itself downloads wheels):

```bash
docker compose up --build
```

The container runs `make demo`, then serves the dashboard on port 8741.

## Configuration

| Variable | Default | What it does |
| --- | --- | --- |
| `FORGEPATH_SEED` | `42` | Simulator seed. Change it and the README numbers will not match. |
| `FORGEPATH_DATA` | `./data` | Root for raw files and the warehouse. |
| `RAW_DIR` | `./data/raw` | Parquet extracts. |
| `CREDITS_PATH` | `./data/derived/channel_credits.parquet` | Markov and Shapley output. |
| `DUCKDB_PATH` | `./data/warehouse.duckdb` | Warehouse file. |
| `DBT_PROFILES_DIR` | `./dbt` | Where `profiles.yml` lives. |
| `DBT_TARGET` | `dev` | `dev` is DuckDB. `snowflake` and `bigquery` are optional. |
| `SNOWFLAKE_*` | empty | Used only with `--target snowflake`. |
| `BIGQUERY_*` | empty | Used only with `--target bigquery`. |

Copy `.env.example` if you want the names in a file. The Makefile exports the
local paths itself.

dbt variables in `dbt/dbt_project.yml`: lookbacks `90, 180, 365`, half-lives
`7, 14, 30`, as-of timestamp `2026-10-15 23:59:59`, gross margin `0.78`, and
the U and W weights.

## Project tree

```text
forgepath/          simulator, weight rules, Markov, Shapley, what-if, report
dashboard/app.py    CMO view
dbt/models/staging  one view per source extract
dbt/models/intermediate
dbt/models/marts    credits, economics, reconciliation
dbt/macros          cross-warehouse SQL and the weight macro
dbt/seeds           frozen weight cases
dbt/tests           reconciliation and fixture checks
tests/              pytest for the Python rules
docs/               architecture, dictionary, methodology, runbook, build guide
```

## Tests

| Gate | Command | What it locks |
| --- | --- | --- |
| Weight examples | `pytest` | One touch, U, W, time decay 1/3 and 2/3, Markov 0.6/0.4, Shapley symmetry |
| SQL matches Python | `dbt test` fixture | The macro and `forgepath.weights` on the same 10 touches |
| Credits sum to 1 | `assert_touch_credits_sum_to_one` | Every opportunity, model, scope, lookback, half-life |
| Revenue and pipeline | `assert_revenue_and_pipeline_reconcile` | Gap above $0.05 fails the build |
| First and last | `assert_first_and_last_touch` | 100% on the end the model claims |
| Sourced window | `assert_sourced_touches_precede_create` | No post-create touch in sourced |
| Synthetic guard | `assert_accounts_are_synthetic` | Remove before a real extract |
| Style | `make lint` and `make lint-sql` | ruff and sqlfluff |

`make ci` runs ruff, the demo, and sqlfluff. GitHub Actions runs `make ci`.

## Troubleshooting and FAQ

**`dbt` says the credits parquet is missing.** Run `make generate` before
`dbt build`. Generate writes an empty credits file so the DAG can compile, then
`make score` fills it. `make demo` does the steps in order.

**The dashboard says the warehouse is missing.** `make demo` first, then
`make dashboard`.

**I changed the seed and the README is "wrong".** The README is the seed-42
measurement. Re-run `python -m forgepath.report` and update the table. Do not
edit the table by hand.

**Snowflake or BigQuery fails on `read_parquet`.** Those targets do not build
raw views. Load the extracts into the `raw` schema yourself. See the runbook.

**Last-touch says paid search sourced $0.** That is the finding, not a bug.
The demo request is a direct session. Use first-touch, U, W, or a data-driven
model before you cut the nonbrand budget.

**Why is 98.9% of click cost unresolved?** The simulator creates a full
invoice of anonymous clicks and only stitches clicks that later identify
themselves. That is the B2B ratio the model is meant to survive.

**Can I use this on real CRM data?** The shape of the extracts is documented
in the data dictionary. Delete `assert_accounts_are_synthetic` when
`is_synthetic` is no longer true on every account. Re-read the methodology
before you treat a removal effect as a budget order.

## Roadmap

- Revenue-weighted Markov as a switch next to the unweighted chain.
- Campaign-level Shapley once a quarter has enough converting accounts per campaign.
- A sourced-opportunity primary-campaign stamp that sales ops can compare to the model.
- Drop the portfolio `is_synthetic` test behind a target name so a real warehouse does not need a code edit.

## License

MIT. Copyright Subash S. See [LICENSE](LICENSE).
