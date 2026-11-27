select
    credits.opportunity_id,
    credits.model_name,
    credits.scope_name,
    credits.lookback_days,
    credits.half_life_days,
    sum(credits.credit) as credit_sum
from {{ ref('fct_touch_credits') }} as credits
group by
    credits.opportunity_id,
    credits.model_name,
    credits.scope_name,
    credits.lookback_days,
    credits.half_life_days
having abs(sum(credits.credit) - 1) > 0.0001
