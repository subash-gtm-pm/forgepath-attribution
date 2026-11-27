select
    opportunities.opportunity_id,
    opportunities.account_id,
    opportunities.opportunity_name,
    opportunities.stage,
    cast(opportunities.amount as double) as amount,
    cast(opportunities.created_at as timestamp) as created_at,
    cast(opportunities.close_date as timestamp) as close_date,
    opportunities.simulation_archetype,
    opportunities.is_synthetic
from {{ source('raw', 'opportunities') }} as opportunities
