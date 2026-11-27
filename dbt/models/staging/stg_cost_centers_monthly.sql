select
    cast(costs.month_start as date) as month_start,
    costs.channel,
    costs.cost_type,
    cast(costs.amount as double) as amount,
    costs.is_synthetic
from {{ source('raw', 'cost_centers_monthly') }} as costs
