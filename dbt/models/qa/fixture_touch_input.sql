select
    touches.opportunity_id,
    touches.account_id,
    touches.touch_id,
    cast(touches.occurred_at as timestamp) as occurred_at,
    cast(touches.days_before_anchor as integer) as days_before_anchor,
    touches.touch_type,
    touches.channel,
    touches.campaign_id,
    touches.campaign_name,
    cast(touches.amount as double) as amount,
    touches.stage,
    touches.scope_name,
    cast(touches.lookback_days as integer) as lookback_days,
    touches.simulation_archetype,
    touches.industry,
    cast(touches.anchor_at as timestamp) as anchor_at
from {{ ref('weight_case_touches') }} as touches
