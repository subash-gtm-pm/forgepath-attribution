select
    touches.opportunity_id,
    touches.touch_id,
    touches.occurred_at,
    touches.created_at
from {{ ref('int_opportunity_touches') }} as touches
where
    touches.scope_name = 'sourced'
    and touches.channel <> 'unattributed'
    and touches.occurred_at > touches.created_at
