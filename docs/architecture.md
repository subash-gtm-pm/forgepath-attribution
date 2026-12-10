# Architecture

The short version, with the file names, is in the README under "How it works".
This page is the grain, the identity order, and how the same SQL moves to
Snowflake or BigQuery.

Forgepath answers one finance question: of the closed-won dollars and the
created pipeline, which channels get the credit, under rules a CMO can argue
with and a reconciliation a controller can check.

Lumenforge is fictional. The pipeline below is the system you would run if the
extracts were real. The demo fills those extracts with a seeded simulator.

## What runs

```mermaid
flowchart LR
  subgraph batch [make demo]
    gen[forgepath.generate]
    dbt1[dbt run journeys]
    score[forgepath.run_data_driven]
    dbt2[dbt build]
    test[pytest and report]
  end
  gen --> dbt1 --> score --> dbt2 --> test
  dbt2 --> duck[(DuckDB file)]
  duck --> ui[Streamlit on port 8741]
```

1. The generator writes source-shaped parquet: ads, web, webinars, sequencer,
   meetings, CRM, identity links, and monthly program cost. Ad clicks do not
   carry an account id.
2. dbt staging dedupes, types, and classifies channels.
3. The identity models attach a cookie, gclid, or LinkedIn click id to an
   email, then to a CRM account.
4. Touches are unioned and sessionized to one touch per account, channel,
   campaign, and day.
5. Each opportunity is given a sourced window and an influenced window at
   three lookbacks. SQL assigns the six rule-based models.
6. Python reads account paths and writes Markov and Shapley credits.
7. Marts union every model, attach cost, and test that the dollars match CRM.

## Lineage

```mermaid
flowchart TD
  accounts[raw.accounts] --> stg_accounts
  contacts[raw.contacts] --> stg_contacts
  clicks[raw.ad_clicks] --> stg_ad_clicks
  sessions[raw.web_sessions] --> stg_web_sessions
  stg_contacts --> int_email_account
  stg_identity_links --> int_identity_bridges
  stg_ad_clicks --> int_touches_union
  stg_web_sessions --> int_touches_union
  stg_email_events --> int_touches_union
  stg_webinar_attendance --> int_touches_union
  stg_sdr_meetings --> int_touches_union
  int_touches_union --> int_touches_resolved
  int_email_account --> int_touches_resolved
  int_identity_bridges --> int_touches_resolved
  int_touches_resolved --> int_touches_sessionized
  int_touches_sessionized --> int_opportunity_touches
  int_touches_sessionized --> int_markov_paths
  int_opportunity_touches --> fct_touch_credits
  int_markov_paths --> channel_credits
  channel_credits --> fct_data_driven_credits
  fct_touch_credits --> fct_channel_attribution
  fct_data_driven_credits --> fct_channel_attribution
  fct_channel_attribution --> fct_unit_economics
  fct_channel_attribution --> fct_reconciliation
  fct_touch_credits --> fct_campaign_attribution
  fct_opportunities --> fct_reconciliation
```

## Grains

| Grain | Models | Why |
| --- | --- | --- |
| Opportunity x touch | Rule-based credits | Each deal's dollars sum to the deal. |
| Account path | Markov and Shapley | A buying committee is one journey. Counting each opportunity again would double-count the same meetings in the chain. |
| Channel | Comparison, economics, reconciliation | The CMO's budget line. |
| Campaign | Position-based only | Data-driven models are not stable at campaign grain on 87 wins. |

Both grains allocate the same company totals. An account with two
opportunities contributes both amounts once. A touch can receive credit on
more than one opportunity. That does not double-count dollars, because each
opportunity's credits sum to 1.

## Scopes

**Sourced.** Anchor is `opportunity.created_at`. Touches after create are out.
This is "who had a hand in opening the opportunity."

**Influenced.** Anchor is the close timestamp, or the as-of timestamp
(`2026-10-15 23:59:59`) when the deal is still open. Touches through close
count, including the SDR meeting and a webinar during evaluation.

Lookbacks are 90, 180, and 365 days, open on the old side and closed at the
anchor. A touch exactly 180 days earlier is outside a 180-day window.

## Identity

Resolution order on each touch:

1. CRM account id, used for meetings logged against the account.
2. Email on the event, joined to the contact.
3. Cookie joined through an identity link to an email.
4. gclid joined through an identity link.
5. LinkedIn click id joined the same way.
6. Email domain joined to `account.domain`, skipping gmail, outlook, yahoo,
   and hotmail.
7. Otherwise unresolved.

Links are retroactive. A form fill teaches the graph that a cookie was a
person, and earlier events on that cookie resolve. Anonymous clicks with no
later form fill stay unresolved. They remain in media cost.

Landing sessions that carry the same gclid or LinkedIn click id as a click are
not a second touch.

Sessionization keeps the highest-priority event when several of the same
channel and campaign land on one account-day: meeting, then demo or reply or
webinar, then content, then email send or ad click, then a plain session.

## Where the code lives

| Concern | Place |
| --- | --- |
| Simulated extracts | `forgepath/generate.py` |
| Position and decay rules, tested | `forgepath/weights.py` |
| The same rules in the warehouse | `dbt/macros/attribution_weights.sql` |
| Markov | `forgepath/markov.py` |
| Shapley | `forgepath/shapley.py` |
| Dollar allocation and the unattributed bucket | `forgepath/score.py` |
| What-if curve | `forgepath/scenarios.py` |
| Cross-warehouse functions | `dbt/macros/cross_db.sql` |

## Warehouses

`dev` is DuckDB. The on-run-start hook builds `raw.*` and
`derived.channel_credits` from parquet. Snowflake and BigQuery profiles are in
`dbt/profiles.yml`. Their hook is a no-op: you load `raw` and `derived`
yourself, then select the target. See the runbook.

Python scoring reads DuckDB. On another warehouse, export
`int_markov_paths` and run `python -m forgepath.run_data_driven` against a
local copy, then load the parquet back. The math does not change.

## What the dashboard reads

Streamlit opens the DuckDB file read-only, loads the marts into memory, and
closes the connection. Switching model, scope, or lookback does not recompute
SQL. The what-if recomputes in the browser process from the selected model's
channel cost and revenue. Half-life only filters time decay. Markov and
Shapley have no half-life.
