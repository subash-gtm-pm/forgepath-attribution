select
    credits.opportunity_id,
    credits.touch_id,
    credits.model_name,
    credits.pos,
    credits.credit
from {{ ref('fct_touch_credits') }} as credits
where
    credits.model_name = 'first_touch'
    and (
        (credits.pos = 1 and abs(credits.credit - 1) > 0.000001)
        or (credits.pos <> 1 and credits.credit > 0.000001)
    )

union all

select
    credits.opportunity_id,
    credits.touch_id,
    credits.model_name,
    credits.pos,
    credits.credit
from {{ ref('fct_touch_credits') }} as credits
where
    credits.model_name = 'last_touch'
    and (
        (credits.pos = credits.n_touches and abs(credits.credit - 1) > 0.000001)
        or (credits.pos <> credits.n_touches and credits.credit > 0.000001)
    )
