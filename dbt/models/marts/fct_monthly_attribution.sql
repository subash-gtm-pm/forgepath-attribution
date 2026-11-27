select
    credits.model_name,
    credits.scope_name,
    credits.lookback_days,
    credits.half_life_days,
    credits.channel,
    {{ month_bucket('opportunities.close_date') }} as close_month,
    sum(credits.attributed_revenue) as attributed_revenue
from {{ ref('fct_touch_credits') }} as credits
inner join {{ ref('fct_opportunities') }} as opportunities
    on credits.opportunity_id = opportunities.opportunity_id
where
    opportunities.stage = 'closed_won'
    and opportunities.close_date is not null
group by
    credits.model_name,
    credits.scope_name,
    credits.lookback_days,
    credits.half_life_days,
    credits.channel,
    {{ month_bucket('opportunities.close_date') }}
