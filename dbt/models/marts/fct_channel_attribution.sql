{{ config(tags=['needs_data_driven']) }}

with rules as (
    select
        credits.model_name,
        credits.scope_name,
        credits.lookback_days,
        credits.half_life_days,
        credits.channel,
        sum(credits.attributed_revenue) as attributed_revenue,
        sum(credits.attributed_pipeline) as attributed_pipeline,
        sum(credits.attributed_open_pipeline) as attributed_open_pipeline,
        sum(credits.attributed_won_opps) as attributed_won_opps,
        sum(credits.attributed_opps) as attributed_opps,
        cast(null as double) as baseline_conversion_rate,
        cast(null as double) as removal_effect
    from {{ ref('fct_touch_credits') }} as credits
    group by
        credits.model_name,
        credits.scope_name,
        credits.lookback_days,
        credits.half_life_days,
        credits.channel
)

select
    rules.model_name,
    rules.scope_name,
    rules.lookback_days,
    rules.half_life_days,
    rules.channel,
    rules.attributed_revenue,
    rules.attributed_pipeline,
    rules.attributed_open_pipeline,
    rules.attributed_won_opps,
    rules.attributed_opps,
    rules.baseline_conversion_rate,
    rules.removal_effect,
    'rule' as model_family
from rules

union all

select
    driven.model_name,
    driven.scope_name,
    driven.lookback_days,
    driven.half_life_days,
    driven.channel,
    driven.attributed_revenue,
    driven.attributed_pipeline,
    driven.attributed_open_pipeline,
    driven.attributed_won_opps,
    driven.attributed_opps,
    driven.baseline_conversion_rate,
    driven.removal_effect,
    'data_driven' as model_family
from {{ ref('fct_data_driven_credits') }} as driven
