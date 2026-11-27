select
    credits.simulation_archetype,
    credits.model_name,
    credits.scope_name,
    credits.lookback_days,
    credits.half_life_days,
    credits.channel,
    sum(credits.attributed_revenue) as attributed_revenue,
    sum(credits.attributed_pipeline) as attributed_pipeline,
    sum(credits.attributed_won_opps) as attributed_won_opps
from {{ ref('fct_touch_credits') }} as credits
where
    credits.model_name <> 'time_decay'
    or credits.half_life_days = {{ var('default_half_life_days') }}
group by
    credits.simulation_archetype,
    credits.model_name,
    credits.scope_name,
    credits.lookback_days,
    credits.half_life_days,
    credits.channel
