{{ config(tags=['needs_data_driven']) }}

select
    credits.model_name,
    credits.scope_name,
    cast(credits.lookback_days as integer) as lookback_days,
    cast(null as integer) as half_life_days,
    credits.channel,
    sum(case when credits.outcome = 'revenue' then credits.attributed_amount else 0 end) as attributed_revenue,
    sum(case when credits.outcome = 'pipeline' then credits.attributed_amount else 0 end) as attributed_pipeline,
    cast(null as double) as attributed_open_pipeline,
    sum(case when credits.outcome = 'revenue' then credits.attributed_units else 0 end) as attributed_won_opps,
    sum(case when credits.outcome = 'pipeline' then credits.attributed_units else 0 end) as attributed_opps,
    max(case when credits.outcome = 'revenue' then credits.baseline_conversion_rate end) as baseline_conversion_rate,
    max(case when credits.outcome = 'revenue' then credits.removal_effect end) as removal_effect
from {{ source('derived', 'channel_credits') }} as credits
group by
    credits.model_name,
    credits.scope_name,
    credits.lookback_days,
    credits.channel
