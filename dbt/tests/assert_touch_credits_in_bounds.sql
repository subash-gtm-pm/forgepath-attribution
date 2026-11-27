select
    credits.opportunity_id,
    credits.touch_id,
    credits.model_name,
    credits.credit
from {{ ref('fct_touch_credits') }} as credits
where
    credits.credit < -0.0000001
    or credits.credit > 1.0000001
