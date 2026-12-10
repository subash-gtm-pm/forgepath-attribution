# Forgepath

[![Python](https://img.shields.io/badge/python-3.12-3776AB)](https://www.python.org/)
[![dbt](https://img.shields.io/badge/dbt-1.10%20%2B%20DuckDB-FF694B)](https://www.getdbt.com/)
[![CI](https://github.com/subash-gtm-pm/forgepath-attribution/actions/workflows/ci.yml/badge.svg)](https://github.com/subash-gtm-pm/forgepath-attribution/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## In plain English

A company spends on ads, webinars, and salespeople, then argues about which of
those things "caused" a closed deal. Forgepath is the internal tool that ends
the argument by putting every story in one table that adds up to the revenue
finance already booked. The user is a CMO (and the finance partner who will
not trust a model that drops dollars). It matters because the usual shortcut,
giving 100% of the deal to the last thing that happened, calls most of this
company's revenue "direct" and makes the ad budget look worthless.

**Every number below is synthetic.** Lumenforge is a fictional B2B software
company. Do not present these figures as a real customer's pipeline or ROI.

## The business problem

Enterprise deals take months. One account is touched by a LinkedIn ad, a
Google click, a blog post, a webinar, a cold email, and an SDR meeting. Each
team's report gives itself the win.

On this dataset the last tracked event before an opportunity exists is usually
the demo form, and that form has no referrer. Last-touch therefore says
**direct** sourced the revenue. The paid teams look like they produced nothing.
A short lookback makes it worse: a partner click 110 days before the deal
falls out of a 90-day window and is also called direct.

Go-to-market context, in the words the dashboard uses:

- **Sourced** asks who touched the account *before* the opportunity was
  created. That is the "what created pipeline" question, and the one CAC
  should use.
- **Influenced** keeps touches through the close, including the SDR meeting
  and a webinar during the evaluation. That is "who showed up while the deal
  was being worked."
- Finance's constraint is reconciliation. Every model, including the two
  statistical ones, is forced to allocate 100% of closed-won revenue and 100%
  of created pipeline. The argument becomes which split to trust, not whose
  spreadsheet is missing money.

## Roles this demonstrates

| Role | What in this repo is that job |
| --- | --- |
| Data Engineer | dbt project: staging, identity joins, incremental-free but tested marts, DuckDB plus Snowflake and BigQuery profiles, reconciliation tests that fail the build. |
| Data Scientist | Markov removal effect and Shapley, with the value function, the clipping rule, and the tests written down in `docs/attribution-methodology.md`. |
| Data Analyst | Channel and campaign marts, CAC, ROAS, payback, and a CMO dashboard that switches the question instead of hiding it. |
| GTM Engineer | The system a go-to-market team would actually run: source extracts shaped like ads, webinars, a sequencer, and a CRM, plus a budget what-if that does not pretend to be an experiment. |

AI Engineer is not one of them. Nothing here calls a language model or serves
an ML API.

## How it works

```mermaid
flowchart LR
  subgraph extracts [Synthetic extracts]
    ads[ad_clicks.parquet]
    web[web_sessions.parquet]
    seq[email_events.parquet]
    hall[webinar_attendance.parquet]
    crm[CRM parquet]
  end
  extracts --> stg[dbt/models/staging]
  stg --> ident[int_touches_resolved]
  ident --> touch[int_touches_sessionized]
  touch --> opp[int_opportunity_touches]
  touch --> path[int_markov_paths]
  opp --> rules[fct_touch_credits via attribution_weights.sql]
  path --> dd[forgepath/score.py]
  rules --> marts[fct_channel_attribution]
  dd --> marts
  marts --> dash[dashboard/app.py]
  marts --> recon[fct_reconciliation]
```

1. `forgepath/generate.py` writes a year of source files under `data/raw/`.
   They look like exports from Google Ads, LinkedIn Ads, a website, a webinar
   tool, an email sequencer, and a CRM. Ad clicks do not carry an account id.
2. `dbt/macros/setup_external_sources.sql` points DuckDB at those parquet
   files. Staging models cast types, drop duplicate click ids, and name the
   channel from the platform rather than from a column the simulator could
   set wrong.
3. `int_identity_bridges` and `int_touches_resolved` attach a cookie, a
   Google click id, or a LinkedIn click id to an email, then to a CRM
   account. Meetings already logged against an account skip that stitch.
4. `int_touches_sessionized` keeps one touch per account, channel, campaign,
   and day, so five page views do not outweigh one meeting.
5. `int_opportunity_touches` builds two windows per deal, sourced and
   influenced, at 90, 180, and 365 days. `dbt/macros/attribution_weights.sql`
   assigns first-touch, last-touch, linear, U-shaped, W-shaped, and time
   decay. The same rules live in `forgepath/weights.py` so a unit test can
   lock them.
6. `int_markov_paths` is one path per account. `forgepath/run_data_driven.py`
   calls `forgepath/score.py`, which runs `forgepath/markov.py` and
   `forgepath/shapley.py`, and writes `data/derived/channel_credits.parquet`.
7. `fct_channel_attribution` unions the SQL credits and the Python credits.
   `fct_unit_economics` divides them by cost from `fct_channel_cost`.
   `fct_reconciliation` checks the sum. `dashboard/app.py` reads the marts.

Deals with no touch inside the window are not dropped. They land on a channel
called `unattributed`, which is why the columns still add up.

## Data

All of it is synthetic. `python -m forgepath.generate` (seed 42 unless
`FORGEPATH_SEED` is set) builds the files. `data/raw/SYNTHETIC.txt` and
`is_synthetic = true` on every source row say so again. Domains end in
`.example`.

The generator does not write the answer. It writes the extracts. dbt has to
stitch them. The main tables and the fields that matter:

| File | What a row is | Fields the models use |
| --- | --- | --- |
| `accounts.parquet` | A company | `account_id`, `domain` |
| `contacts.parquet` | A person | `email`, `account_id` |
| `opportunities.parquet` | A deal | `stage`, `amount`, `created_at`, `close_date` |
| `ad_clicks.parquet` | One click | `gclid` or `li_fat_id`, `cost`, campaign. `cookie_id` is null on purpose |
| `ad_spend_daily.parquet` | The invoice | `spend` by campaign and day |
| `web_sessions.parquet` | A visit | `cookie_id`, referrer, `gclid`, demo and download flags |
| `identity_links.parquet` | A form fill | cookie or click id tied to an email |
| `email_events.parquet` | Send, open, or reply | only the first send and the replies become touches |
| `webinar_attendance.parquet` | A registration | only `attended = true` becomes a touch |
| `sdr_meetings.parquet` | A meeting | `held = true`, and the CRM `account_id` |
| `cost_centers_monthly.parquet` | People and program cost | SDR, content, webinar, outbound, partner |

`docs/data-dictionary.md` is the full column list.

Realistic on purpose: anonymous clicks that never identify, a demo form with
no referrer, duplicate click ids, freemail contacts that must not match a
company by domain, long deals whose first touch sits outside 90 days, and a
few won deals with no digital trail.

Simplified on purpose: one scripted shape per scenario rather than a learned
behavior model, impressions set to sixty times clicks and then ignored, no
offline events, Markov and Shapley at channel grain only, and a what-if curve
anchored at today's spend instead of an experiment.

## Run it in 5 minutes

These are the commands CI runs, plus the dashboard. Python 3.11 or newer.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
make demo
make dashboard
```

Open [Forgepath](http://127.0.0.1:8741).

`make demo` does not use the network. It generates the year, builds the
warehouse, scores Markov and Shapley, runs `dbt build`, runs pytest, and
writes `data/results.json`. The first `pip install` is the only step that
downloads packages.

`make ci` is what GitHub Actions runs after that same install: ruff, the
demo, and sqlfluff.

Docker, after the image build has downloaded wheels:

```bash
docker compose up --build
```

## Results

Do not edit these by hand. They come from seed 42. Reproduce the block with:

```bash
python -m forgepath.report
```

That command reads the warehouse `make demo` just built and exits non-zero if
any model is off by more than five cents. The JSON keys below are the fields
it prints.

| JSON key | Value |
| --- | --- |
| `closed_won_revenue` | $6,092,300 |
| `won_deals` | 87 |
| `average_acv` | $70,026.44 |
| `created_pipeline` | $11,152,900 |
| `open_pipeline` | $2,262,000 |
| `total_cost` | $1,880,000 |
| `blended_roas` | 3.2406 |
| `blended_cac` | $21,609.20 |
| `payback_months_at_78_percent_margin` | 4.75 |
| `sourced_180.last_touch_direct_revenue` | $5,143,500 |
| `sourced_180.last_touch_direct_share` | 0.8443 |
| `sourced_180.first_touch_paid_social_revenue` | $2,283,600 |
| `sourced_180.first_touch_paid_social_share` | 0.3748 |
| `sourced_180.first_touch_paid_search_revenue` | $1,150,900 |
| `sourced_180.outbound_email_share_first_and_last` | 0.1373 |
| `sourced_180.unattributed_revenue` | $112,300 |
| `ad_clicks` | 31,000 |
| `resolved_ad_clicks` | 282 |
| `unresolved_click_cost` | $761,680 |
| `max_abs_revenue_gap` | under 1e-9 |

Sourced, 180-day lookback, from `marts.fct_unit_economics` after `make demo`:

```sql
select model_name, channel, cost, attributed_revenue, roas
from marts.fct_unit_economics
where scope_name = 'sourced'
  and lookback_days = 180
  and (half_life_days is null or half_life_days = 14)
  and (
    (model_name in ('first_touch', 'last_touch') and channel = 'outbound_email')
    or (model_name in ('first_touch', 'time_decay', 'shapley') and channel = 'paid_social')
  );
```

That query returns outbound email at $54,000 cost and $836,500 revenue, ROAS
15.49, on both first-touch and last-touch. Paid social costs $330,000.
First-touch ROAS on it is 6.92, time decay (14-day half-life) is 0.29, and
Shapley is 0.75. The invoice did not change. The credit did.

Partner on first-touch, sourced, from `marts.fct_sensitivity`:

```sql
select lookback_days, attributed_revenue
from marts.fct_sensitivity
where model_name = 'first_touch'
  and scope_name = 'sourced'
  and channel = 'partner'
order by 1;
```

There is no 90-day row: attributed revenue at 90 days is zero, so the channel
is absent. At 180 and 365 days the revenue is $401,800. The 90-day window
files that money as direct. The dashboard caption states the same pair.

## Design decisions and tradeoffs

The longer version is `docs/decisions.md`. The ones that change a reading of
the numbers:

- **Eight models, one total.** A single "best" model would hide the
  disagreement the CMO is paying to see. The cost is eight numbers for every
  channel.
- **Redirect-to-null Markov, not "send the traffic somewhere else."** Deleting
  a channel kills the journeys that needed it. The alternative can make
  conversion go up when you delete a weak channel, which is a different
  question. Markov's share is also company-wide: it will not say healthcare
  starts on LinkedIn and logistics starts on outbound.
- **Anonymous clicks are cost, not paths.** Training the chain on tens of
  thousands of one-click cookies would zero out ads for a mechanical reason.
  ROAS still charges the channel for them. 282 of 31,000 clicks resolve.
- **Account paths for the statistical models, opportunity touches for the
  rules.** A buying committee is one chain. Each deal's dollars still sum to
  the deal in the SQL models, which is what a reconciliation on a single
  opportunity needs.
- **Time decay's comparison view uses a 14-day half-life.** The sales cycle is
  longer than that, so time decay sits close to last-touch. Half-lives 7 and
  30 are in the table. Summing all three would triple the revenue.

## Limitations

- The journeys are scripted. A real extract will be messier, and the ranks
  will move. The reconciliation tests are the part that should survive that.
- Shapley is not fit at campaign grain. Eighty-seven wins are not enough for
  a coalition of campaigns.
- The what-if is a curve pinned to today's attributed revenue. It is not an
  experiment, and it will recommend whatever the selected model already
  believes.
- Direct and organic have no cost, so they have no ROAS. That is not an
  infinite return.
- Snowflake and BigQuery are profiles and macros, not a tested run. `make
  demo` never connects to them.

## What I'd build next

- A switch for revenue-weighted Markov next to the unweighted chain, labeled
  as a different question.
- Campaign-level Shapley only after a quarter has enough converting accounts
  per campaign to make the rate stable.
- A primary-campaign field sales ops can compare with the model's sourced
  credit, so the CRM stamp and the model can disagree in public.
- The synthetic-data test moved behind a dbt target name, so a real warehouse
  does not require a code edit.

## Glossary

| Term | Meaning here |
| --- | --- |
| CMO | Chief marketing officer. The person who has to defend the budget. |
| SDR | Sales development rep. The person who holds the first meeting. |
| Closed-won | A deal finance counts as revenue. |
| Created pipeline | The dollar amount of every opportunity, including open and lost. |
| Sourced | Credit only for touches before the opportunity was created. |
| Influenced | Credit for touches through the close, or through "today" if it is still open. |
| Lookback | How far before that anchor a touch still counts. 90, 180, or 365 days. |
| Last-touch | 100% of the deal to the most recent touch in the window. |
| First-touch | 100% to the earliest touch in the window. |
| U-shaped | 40% first, 40% last, 20% shared by the middle. |
| W-shaped | 30% first, 30% to the first real engagement, 30% last, 10% shared. |
| Time decay | More credit to recent touches. A half-life of 14 days means a touch two weeks earlier counts half as much. |
| Markov removal | How much conversion probability disappears if that channel is deleted and nothing replaces it. |
| Shapley | The average extra conversion a channel adds across every order it could have arrived in. |
| ROAS | Attributed revenue divided by the channel's cost. |
| CAC | Cost divided by attributed won deals. |
| Payback | Months of gross profit needed to cover CAC. Margin here is 78%. |
| Identity stitch | Deciding that a click, a cookie, and an email are the same account. |
| Unattributed | Dollars in the window with no resolved touch. Kept so the total still matches. |
| Reconciliation | Attributed dollars minus booked dollars. The build fails above five cents. |

## Configuration

| Variable | Default | What it does |
| --- | --- | --- |
| `FORGEPATH_SEED` | `42` | Simulator seed. Another seed will not match the table above. |
| `FORGEPATH_DATA` | `./data` | Root for raw files and the warehouse. |
| `RAW_DIR` | `./data/raw` | Parquet extracts. |
| `CREDITS_PATH` | `./data/derived/channel_credits.parquet` | Markov and Shapley output. |
| `DUCKDB_PATH` | `./data/warehouse.duckdb` | Warehouse file. |
| `DBT_PROFILES_DIR` | `./dbt` | Where `profiles.yml` lives. |
| `DBT_TARGET` | `dev` | `dev` is DuckDB. `snowflake` and `bigquery` are optional. |
| `SNOWFLAKE_*` | empty | Used only with `--target snowflake`. |
| `BIGQUERY_*` | empty | Used only with `--target bigquery`. |

Copy `.env.example` if you want the names in a file. The Makefile exports the
local paths itself. dbt variables in `dbt/dbt_project.yml`: lookbacks
`90, 180, 365`, half-lives `7, 14, 30`, as-of timestamp
`2026-10-15 23:59:59`, gross margin `0.78`.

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
docs/               architecture, dictionary, methodology, decisions, runbook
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

## Troubleshooting

**`dbt` says the credits parquet is missing.** `make generate` writes an empty
file so the first dbt pass can open it. `make score` fills it. `make demo`
does both in order.

**The dashboard says the warehouse is missing.** Run `make demo` first.

**I changed the seed and the README is wrong.** Re-run
`python -m forgepath.report` and update the table from that JSON. Do not
invent a figure.

**Snowflake or BigQuery fails on `read_parquet`.** Those targets do not build
raw views. Load the extracts yourself. See `docs/runbook.md`.

**Last-touch says paid search sourced $0.** That is the finding. The demo
request is a direct session.

## License

MIT. Copyright Subash S. See [LICENSE](LICENSE).
