# Build guide

This is the order the system was built in, written so you can follow it on a
fresh machine. Each step says what decision it locked and the command that
reproduces it. The dollars you will see are the seed-42 world described in
the README. They are synthetic.

You need Python 3.11 or newer. The commands assume you are at the repository
root.

## 0. Why this shape

A tutorial would stop at "assign 40% to the first touch" in a notebook. A CMO
will ask whether the column sums to the number finance already booked. So the
first constraint is reconciliation, and the second is that ads, web, and CRM
arrive as separate extracts. The model has to stitch them.

DuckDB is the warehouse because `make demo` has to run on a laptop with no
account and no network. dbt is the transform layer because the rules should
live in SQL a reviewer can diff. Markov and Shapley live in Python because
that math is awkward SQL and because pytest can lock the worked examples.
Streamlit is the CMO view because the model switcher is the product, not a
chart pasted into a slide.

Snowflake and BigQuery profiles exist so the SQL is not a DuckDB toy. The
non-portable pieces are macros. The demo never connects to either cloud.

## 1. Create the project skeleton

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

`pyproject.toml` pins dbt 1.10, DuckDB, pandas, Streamlit, pytest, ruff, and
sqlfluff. The package is `forgepath`. Installing it editable means dbt's
Python step and the dashboard import the same modules the tests import.

## 2. Write the credit rules before any data

It is tempting to start with a generator. The rules are easier to get wrong,
and they do not need a warehouse.

`forgepath/weights.py` implements first touch, last touch, linear, U-shaped,
W-shaped, and time decay. `tests/test_weights.py` locks the cases you can do
by hand:

- One touch gets 100% on every rule.
- Two touches: first and last are the obvious 0/1, U is 50/50.
- Time decay with a 10-day gap and a 10-day half-life is 1/3 and 2/3,
  because `2^(-1) = 1/2` and the raw weights `0.5` and `1` normalise to that.
- W-shaped on four touches with the lead on the second touch is
  `0.3, 0.3, 0.1, 0.3`.
- When the first touch is already the earliest engagement, it keeps both
  milestone weights: `0.6, 0.1, 0.3`.

```bash
pytest tests/test_weights.py
```

The same file is the specification for the dbt macro you will write in step 6.
If the macro and the Python function disagree, the fixture test fails. That
is the whole point of having both: SQL is what finance runs, Python is what
you can read in a unit test.

## 3. Markov, with a probability you can check

`forgepath/markov.py` builds an absorbing chain. `start` and the channels are
transient. `conversion` and `null` are absorbing.

The removal rule is redirect-to-null: traffic that would have entered the
removed channel exits without converting. It is not redistributed to the
other channels. Redistribution can make conversion go up when you delete a
low-intent channel, which is a different question ("what if we only kept our
best traffic") and produces negative credit. Redirect-to-null answers "what
dies if this channel is gone and nothing replaces it."

The test that keeps the implementation honest:

```text
30 converting paid-search paths
20 converting paid-social paths
10,000 dead paid-search paths
```

Baseline conversion is `50/10050`. Removing search drops 30 conversions.
Removing social drops 20. Shares are 0.6 and 0.4. If you accidentally
renormalise instead of redirecting to null, this test fails because deleting
the low-intent search traffic raises the rate.

```bash
pytest tests/test_markov.py tests/test_shapley.py tests/test_scenarios.py
```

Shapley uses the empirical conversion rate of accounts whose channels contain
a coalition, averaged over permutations. A constant rate falls back to an
even split, which is the "we learned nothing about order" case. A stronger
channel outranks a weaker one on a mixed journey. Empty-path revenue is
unattributed, and the dollars still sum to the total. The what-if test checks
that leaving the sliders at 1x does not move revenue, and that a concave
exponent gains less than a linear one when you shift budget toward a
higher-ROAS channel.

## 4. Simulate a year that makes the models disagree

`forgepath/generate.py` writes source extracts, not a touch table. If the
generator wrote "this opportunity was sourced by LinkedIn," the dbt project
would have nothing to prove.

Decisions baked into the journeys:

- Ad clicks have a gclid or LinkedIn id and no cookie and no account. The
  session has the cookie. A later form fill links them. If stitching is
  broken, paid revenue collapses and you will see it in
  `fct_data_quality`.
- The demo request is a direct session. Last-touch sourced will call the deal
  direct. That is the bug the business actually has.
- LinkedIn awareness sits about 130 days before opportunity create, with a
  retargeting click later. A 90-day window drops the awareness click. The
  retarget click is still paid social, so the **channel** first-touch does
  not move, but the partner journey does: its only early touch is 110 days
  out, and at 90 days that revenue is labeled direct.
- Outbound is an email reply before create and an SDR meeting after create.
  Sourced credit stays on email. Influenced last-touch moves to the meeting
  or to a late webinar. Scope is the disagreement, not the model.
- Three won deals have no digital events. They are the unattributed bucket.
  Reconciliation has to include them.
- Most of the media budget is anonymous clicks that never identify. They are
  cost without a path. ROAS feels that. The Markov chain does not, because
  training on tens of thousands of one-click cookies would zero out ads for a
  mechanical reason. That choice is documented in the methodology. It is the
  decision most likely to be argued with, which is why it is written down.

Spend is exact integer CPC times a target click count: $770,000 of media.
Program and SDR cost is $1,110,000 over twelve months. The generator raises
if the daily spend table does not match the budget.

```bash
python -m forgepath.generate
pytest tests/test_generate.py
```

Open `data/raw/MANIFEST.json`. You should see 87 closed-won deals and
$6,092,300 of revenue. If those two numbers move, you changed the simulator
and you owe the README an update.

## 5. Stage the extracts and stitch identity

dbt lives in `dbt/`. `profiles.yml` target `dev` is a DuckDB file.
`on-run-start` creates `raw.*` views over the parquet so models can
`source()` them.

Staging rules worth keeping:

- Dedup `click_id` and `event_id`, keeping the earliest row. The generator
  injects duplicates so this is not a no-op.
- Derive `paid_search` and `paid_social` from `platform`, not from a column
  the generator could set wrongly.
- Derive the session channel in one `case`. Gated content wins over organic
  referrer. A demo with no referrer is direct.
- Drop landing sessions that share a gclid or LinkedIn id with a click.

`int_identity_bridges` keeps the earliest email for each cookie, gclid, and
LinkedIn id. `int_touches_resolved` applies the order in the architecture
doc: CRM account, email, cookie, gclid, LinkedIn id, corporate domain.
Freemail domains do not match an account. The gmail economic buyers exist so
that rule has something to refuse.

```bash
export DBT_PROFILES_DIR="$PWD/dbt"
export DUCKDB_PATH="$PWD/data/warehouse.duckdb"
export RAW_DIR="$PWD/data/raw"
export CREDITS_PATH="$PWD/data/derived/channel_credits.parquet"
cd dbt && dbt run --select +int_touches_sessionized
```

Then, in DuckDB, unresolved ad clicks should be almost all of them, and a
few hundred should resolve by gclid or LinkedIn id. Seed 42 resolves 282 of
31,000. If you resolve zero, the link table is not joining.

## 6. Windows, then the SQL copy of the weights

`int_opportunity_touches` cross joins scopes and lookbacks. Sourced anchors
on `created_at`. Influenced anchors on `close_date`, or on the as-of
timestamp when the deal is open. The as-of value is end of day so a morning
touch on 15 Oct 2026 is inside the window. The generator's own clock stops
at noon that day, so nothing is created after the anchor.

`dbt/macros/attribution_weights.sql` is the SQL of step 2. The model
`fct_touch_credits` is a one-line call. A second model,
`qa.fixture_touch_credits`, calls the same macro on a 10-row seed. The
singular test `assert_fixture_weights_match` compares it to
`weight_case_expected.csv`, which was produced by the Python function.
Tolerance is one millionth.

Other singular tests, all cheap:

- credits sum to 1
- credits sit in `[0, 1]`
- first touch is 1 only on position 1, last touch only on the last position
- time decay does not prefer an older touch over a newer one when the day
  counts differ
- sourced touches are at or before create

```bash
cd dbt && dbt build --select +fct_touch_credits +fixture_touch_credits
```

## 7. Score paths, then reconcile

`int_markov_paths` is one row per account, scope, and lookback. Revenue on
the row does not depend on the window. The path does. Python reads that
table and writes `data/derived/channel_credits.parquet`.

Why account grain: the buying committee is one chain. Scoring each
opportunity separately would feed the same SDR meeting into the transition
matrix once per deal.

Why two outcomes: "created an opportunity" and "closed won" are different
conversions. The code fits both.

The empty-path dollars become channel `unattributed` instead of being spread
across channels that were not on the account. After that, a small lock puts
the floating-point residue on the largest channel so the sum matches CRM to
the cent. The test allows five cents and the seed-42 gap is far below that.

```bash
make score
cd dbt && dbt build
```

`make build` is those two steps plus the generate that score depends on.
`marts.fct_reconciliation` is the table to open when a test fails. A gap on
one half-life means time decay was summed across 7, 14, and 30 into a single
comparison row. `fct_model_comparison` keeps only the 14-day half-life so the
dashboard can sum it. The reconciliation mart does not. It checks each
half-life on its own.

## 8. Put cost next to credit

`fct_channel_cost` unions daily media spend with the monthly program and SDR
costs. Paid channels are not also given a program row. `fct_unit_economics`
divides. ROAS uses the full fiscal invoice even when the lookback is 90 days.
Say that out loud when you present it. Otherwise a short lookback looks like
the ads got more expensive.

Campaign ROAS is position-based only. Thought-leadership and competitor
search have invoices and no resolved journey, so their attributed revenue is
zero on every position model. That is a pause recommendation only under the
models that can see campaigns. Markov will not confirm it at campaign grain,
because we did not fit Markov there.

## 9. The CMO screen

`dashboard/app.py` reads the marts and closes DuckDB. The sidebar is scope,
model, lookback, half-life, and gross margin. The heatmap is the product:
same dollars, eight splits. The what-if calls `forgepath.scenarios.reallocate`
so the slider and the unit test cannot drift.

The banner stays on screen. Archetype labels are marked as simulator fields.

```bash
make dashboard
```

http://127.0.0.1:8741

Click last-touch, sourced, 180 days. Direct should dominate. Switch to
first-touch. Paid social and paid search should appear. Switch scope to
influenced. The SDR and late webinars pick up credit last-touch would not
give them on the sourced view. Move the partner story by switching lookback
from 180 to 90 on first-touch.

## 10. Quality gates and the offline command

```bash
make lint
make lint-sql
make demo
```

`make demo` is the command a reviewer should run. It regenerates, rebuilds,
tests, and prints the JSON the README was copied from. `make ci` adds ruff
and sqlfluff around it. GitHub Actions runs `make ci` on 3.12.

sqlfluff uses the dbt templater, lowercase keywords, and DuckDB. Macro files
are skipped by that templater; their SQL is linted when a model compiles
them. `fct_touch_credits` is how the weight macro gets linted.

## 11. What not to "improve" casually

- Do not drop `unattributed` to make ROAS prettier.
- Do not train Markov on anonymous clicks unless you also change the
  methodology and the tests.
- Do not sum `fct_channel_attribution` across half-lives and call it time decay.
- Do not treat the what-if as an experiment.
- Do not replace the seed-42 README numbers with rounder ones.

If you change a rule, change the Python, the macro, the seed, and the
methodology in the same commit. The fixture test is there so that commit
cannot be half done.
