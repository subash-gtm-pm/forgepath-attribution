# Data dictionary

All of these tables are synthetic when you run `make demo`. Column
`is_synthetic` is true on every source row. `simulation_cohort` and
`simulation_archetype` are simulator labels. A real CRM extract would not have
them. The attribution SQL does not group by them except in
`fct_archetype_attribution`, which is a teaching mart.

Fiscal window: 2025-10-01 through 2026-10-15. As-of timestamp used as an
anchor for open deals: `2026-10-15 23:59:59`.

## Source extracts

Written to `data/raw/*.parquet` and exposed as `raw.*` views.

### accounts

| Column | Meaning |
| --- | --- |
| account_id | CRM account key. |
| account_name | Fictional legal name. |
| domain | Email domain, always `*.example`. |
| industry | One of eight industries. |
| employee_band | `200-499`, `500-1999`, `2000-9999`, `10000+`. |
| region | North America, EMEA, APAC. |
| simulation_cohort | `buyer`, `untracked`, `outbound_silence`, `engaged_ad`, `webinar_no_opp`, `organic_known`. |
| created_at | When the account entered CRM. |
| is_synthetic | Portfolio guard. |

### contacts

| Column | Meaning |
| --- | --- |
| contact_id | Person key. |
| account_id | Parent account. |
| email | Person key used for stitching. A few economic buyers are `@gmail.com`. |
| full_name, title, persona | `champion`, `economic_buyer`, or `user`. |
| created_at | |

### opportunities

| Column | Meaning |
| --- | --- |
| opportunity_id | Deal key. |
| account_id | |
| opportunity_name | |
| stage | `discovery`, `evaluation`, `negotiation`, `closed_won`, `closed_lost`. |
| amount | Created pipeline dollars. Won revenue is this amount only when stage is closed_won. |
| created_at | Sourced anchor. |
| close_date | Null while open. Influenced anchor when closed. |
| simulation_archetype | `inbound_nonbrand`, `linkedin_assist`, `outbound`, `webinar`, `organic`, `partner_direct`, `long_enterprise`, `untracked`. |

### opportunity_contact_roles

`opportunity_id`, `contact_id`, `role_name`, `is_primary`. The champion is primary.

### ad_clicks

No account id. That is deliberate.

| Column | Meaning |
| --- | --- |
| click_id | Deduped in staging. The generator appends duplicate ids so the dedupe is tested. |
| platform | `google_ads` or `linkedin_ads`. |
| campaign_id, campaign_name | |
| occurred_at, cost | Cost is the click CPC. Daily spend is the sum of these costs, before duplicates. |
| gclid | Present for Google. The stitch key. |
| li_fat_id | Present for LinkedIn. The stitch key. |
| cookie_id | Always null on the ad export. The site session holds the cookie. |
| utm_source, utm_medium, utm_campaign, utm_content, utm_term | |
| landing_page | |

### ad_spend_daily

`spend_date`, `platform`, `campaign_id`, `campaign_name`, `spend`, `impressions`, `clicks`.
Impressions are `clicks * 60` and are not used in attribution. Spend is the invoice.

Campaign budgets in the seed-42 world:

| Campaign | Spend |
| --- | --- |
| Search \| Nonbrand workflow | $280,000 |
| LinkedIn \| VP Ops awareness | $220,000 |
| Search \| Brand | $90,000 |
| LinkedIn \| Demo retargeting | $80,000 |
| Search \| Competitor | $70,000 |
| LinkedIn \| Thought leadership | $30,000 |

### web_sessions

`session_id`, `cookie_id`, `occurred_at`, UTMs, `referrer`, `gclid`, `li_fat_id`,
`landing_page`, `page_count`, `content_download`, `content_title`,
`email_entered`, `is_demo_request`.

Channel is derived in staging, not stored on the extract. A gated download
becomes `content` even if the referrer is Google. A demo with an empty
referrer becomes `direct`. A landing session that shares a gclid or LinkedIn
id with a click is dropped in the touch union so the click is the touch.

### webinar_attendance

Platform value `hallway` (fictional). `attended = false` rows are
registrations only and are not touches. `attended_at` is the touch time.

### email_events

Sequencer value `northstar` (fictional). `event_type` is `send`, `open`, or
`reply`. Opens are not touches. Staging keeps the first send per email and
sequence, plus every reply. Duplicate event ids are deduped.

### sdr_meetings

`meeting_id`, `email`, `account_id`, `sdr_name`, `meeting_type`
(`inbound_demo` or `outbound_discovery`), `occurred_at`, `held`.
Meetings with `held = false` are not touches. The account id is trusted
because the meeting was logged in CRM.

### identity_links

`link_id`, `cookie_id`, `email`, `gclid`, `li_fat_id`, `linked_at`, `method`
(`content_form`, `demo_form`, `known_user`). A link applies to events before
`linked_at`. That matches a CDP graph, not a "we only knew after the form"
causal claim. The methodology says so.

### cost_centers_monthly

Twelve months starting 2025-10-01.

| Channel | Type | Monthly | Annual |
| --- | --- | --- | --- |
| sdr | people | $58,000 | $696,000 |
| content | program | $15,000 | $180,000 |
| webinar | program | $12,000 | $144,000 |
| outbound_email | program | $4,500 | $54,000 |
| partner | program | $3,000 | $36,000 |

Paid channels have media cost and no row here. Adding them again would
double-count.

## Intermediate

### int_email_account

One row per contact email: `email`, `contact_id`, `account_id`, `email_domain`.

### int_identity_bridges

`bridge_type` is `cookie`, `gclid`, or `li_fat_id`. `bridge_key` is that id.
`email` is the earliest link for that key.

### int_touches_union

One row per candidate touch before identity. `touch_type` is `ad_click`,
`session`, `content_download`, `demo_request`, `webinar_attend`, `email_send`,
`email_reply`, or `meeting`.

### int_touches_resolved

Adds `account_id`, `contact_id`, `resolved_email`, `identity_method`,
`is_resolved`. Unresolved rows stay here for the data-quality mart and are
dropped before sessionization.

### int_touches_sessionized

Resolved touches, one per account, channel, campaign, and calendar day.

### int_opportunity_touches

One row per opportunity, scope (`sourced` or `influenced`), lookback
(`90`, `180`, `365`), and in-window touch. Opportunities with no touch get a
single `unattributed` row so later credits still sum to 1.
`days_before_anchor` is a whole-day difference.

### int_markov_paths

One row per **account**, scope, and lookback.

| Column | Meaning |
| --- | --- |
| entity_id | Account id. |
| path | Channels in time order, separated by ` > `. Empty when nothing fell in the window. Consecutive repeats are collapsed in Python. |
| revenue | Sum of closed-won amount on the account. Same value at every lookback. |
| pipeline | Sum of opportunity amount on the account. |
| won_opps, opp_count | Counts on the account. |

Sourced anchor is the account's first opportunity create, or as-of if there is
no opportunity. Influenced anchor is the first won close, else the first lost
close, else as-of.

## Marts

### fct_opportunities

CRM deal plus account attributes. `revenue` is amount when won, else 0.
`open_pipeline` is amount when the stage is still open.

### fct_touch_credits

Rule-based only. Grain: opportunity, touch, scope, lookback, model, half-life.
`half_life_days` is null except for `time_decay`.

`credit` sums to 1 in that grain. `attributed_revenue = credit * amount` when
the stage is closed_won, else 0. `attributed_pipeline = credit * amount` for
every stage. `attributed_open_pipeline` is the open-stage slice.
`attributed_won_opps` and `attributed_opps` are fractional counts.

### fct_data_driven_credits

Markov (`markov`) and Shapley (`shapley`) at channel grain, from the parquet
scored by Python. `half_life_days` is null. `attributed_open_pipeline` is null:
those models allocate created pipeline and closed-won revenue, not an
open-only outcome.

### fct_channel_attribution

Union of the rule rollup and the data-driven credits. Includes channel
`unattributed`. `model_family` is `rule` or `data_driven`.

### fct_model_comparison

The same mart with time decay restricted to the 14-day half-life, plus
`revenue_share`. Use this when you sum revenue by model. Summing
`fct_channel_attribution` without filtering half-life will triple time decay.

### fct_unit_economics

Channel rows except `unattributed`, with `cost`, `roas`, `cac`,
`cost_per_opportunity`, `payback_months`. Cost is fiscal-year media plus
program cost and does not change with lookback. Credit does. Payback uses
gross margin 0.78:

```text
payback_months = CAC / ((attributed revenue / attributed won deals) * 0.78 / 12)
```

The dashboard recomputes payback when you move the margin slider.

### fct_campaign_attribution

Position-based models only, by campaign. `media_spend` is the campaign's
annual media cost, repeated on every model row. Do not sum it across models.
`roas` is null when the campaign has no media line (webinars, email, SDR).

### fct_monthly_attribution

Closed-won revenue by close month, channel, and rule-based model.

### fct_reconciliation

One row per model, scope, lookback, and half-life. `revenue_gap`,
`pipeline_gap`, `won_opp_gap`, and `opp_gap` are attributed minus CRM total.
The build fails when any absolute gap exceeds 0.05.

### fct_sensitivity

`fct_model_comparison` narrowed to the columns the lookback chart needs.

### fct_archetype_attribution

Rule-based revenue by `simulation_archetype`. Teaching only.

### fct_webinar_funnel

`registrations` and `attendees` by webinar. Attendance is the touch.
Registration alone is not.

### fct_data_quality

One row: click counts, resolved clicks, unresolved click cost, identity-link
count, freemail contacts, and sourced opportunities with no touch at 180 days.

### fct_channel_cost

`channel`, `cost_type` (`media`, `people`, `program`), `cost`.

## Derived

`derived.channel_credits` is the parquet from `forgepath.score`. Columns:
`model_name`, `scope_name`, `lookback_days`, `outcome` (`revenue` or
`pipeline`), `channel`, `credit_share`, `attributed_amount`,
`attributed_units`, `baseline_conversion_rate`, `removal_effect`.

`credit_share` includes the unattributed bucket and sums to 1 within
model, scope, lookback, and outcome. `removal_effect` is populated for Markov
revenue rows and null for Shapley.
