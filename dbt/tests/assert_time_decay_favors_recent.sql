with ends as (
    select
        credits.opportunity_id,
        credits.scope_name,
        credits.lookback_days,
        credits.half_life_days,
        max(case when credits.pos = 1 then credits.credit end) as first_credit,
        max(case when credits.pos = credits.n_touches then credits.credit end) as last_credit,
        max(case when credits.pos = 1 then credits.days_before_anchor end) as first_days,
        max(case when credits.pos = credits.n_touches then credits.days_before_anchor end) as last_days
    from {{ ref('fct_touch_credits') }} as credits
    where
        credits.model_name = 'time_decay'
        and credits.n_touches > 1
    group by
        credits.opportunity_id,
        credits.scope_name,
        credits.lookback_days,
        credits.half_life_days
)

select
    ends.opportunity_id,
    ends.half_life_days,
    ends.first_days,
    ends.last_days,
    ends.first_credit,
    ends.last_credit
from ends
where
    ends.first_days > ends.last_days
    and ends.first_credit > ends.last_credit + 0.000001
