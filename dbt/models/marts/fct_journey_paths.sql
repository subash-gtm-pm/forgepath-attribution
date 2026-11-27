select
    touches.opportunity_id,
    touches.scope_name,
    touches.lookback_days,
    touches.simulation_archetype,
    touches.stage,
    touches.amount,
    touches.industry,
    {{ path_agg('touches.channel', 'touches.occurred_at, touches.touch_id') }} as path,
    count(*) as n_touches
from {{ ref('int_opportunity_touches') }} as touches
where touches.channel <> 'unattributed'
group by
    touches.opportunity_id,
    touches.scope_name,
    touches.lookback_days,
    touches.simulation_archetype,
    touches.stage,
    touches.amount,
    touches.industry
