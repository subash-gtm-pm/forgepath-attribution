select
    spend.channel,
    'media' as cost_type,
    sum(spend.spend) as cost
from {{ ref('stg_ad_spend_daily') }} as spend
group by spend.channel

union all

select
    costs.channel,
    costs.cost_type,
    sum(costs.amount) as cost
from {{ ref('stg_cost_centers_monthly') }} as costs
group by costs.channel, costs.cost_type
