{{ config(tags=['needs_data_driven']) }}

with cost as (
    select
        channel_cost.channel,
        sum(channel_cost.cost) as cost
    from {{ ref('fct_channel_cost') }} as channel_cost
    group by channel_cost.channel
)

select
    channel_attribution.model_name,
    channel_attribution.scope_name,
    channel_attribution.lookback_days,
    channel_attribution.half_life_days,
    channel_attribution.channel,
    channel_attribution.model_family,
    channel_attribution.attributed_revenue,
    channel_attribution.attributed_pipeline,
    channel_attribution.attributed_open_pipeline,
    channel_attribution.attributed_won_opps,
    channel_attribution.attributed_opps,
    coalesce(cost.cost, 0) as cost,
    channel_attribution.attributed_revenue / nullif(cost.cost, 0) as roas,
    cost.cost / nullif(channel_attribution.attributed_won_opps, 0) as cac,
    cost.cost / nullif(channel_attribution.attributed_opps, 0) as cost_per_opportunity,
    (cost.cost / nullif(channel_attribution.attributed_won_opps, 0)) / nullif(
        (channel_attribution.attributed_revenue / nullif(channel_attribution.attributed_won_opps, 0))
        * {{ var('gross_margin') }}
        / 12,
        0
    ) as payback_months,
    {{ var('gross_margin') }} as gross_margin
from {{ ref('fct_channel_attribution') }} as channel_attribution
left join cost
    on channel_attribution.channel = cost.channel
where channel_attribution.channel <> 'unattributed'
