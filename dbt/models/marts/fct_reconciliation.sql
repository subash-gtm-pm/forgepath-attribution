{{ config(tags=['needs_data_driven']) }}

with totals as (
    select
        sum(case when opportunities.stage = 'closed_won' then opportunities.amount else 0 end) as total_revenue,
        sum(opportunities.amount) as total_pipeline,
        sum(case when opportunities.stage = 'closed_won' then 1 else 0 end) as total_won_opps,
        count(*) as total_opps
    from {{ ref('fct_opportunities') }} as opportunities
),

rolled as (
    select
        channel_attribution.model_name,
        channel_attribution.scope_name,
        channel_attribution.lookback_days,
        channel_attribution.half_life_days,
        sum(channel_attribution.attributed_revenue) as attributed_revenue,
        sum(channel_attribution.attributed_pipeline) as attributed_pipeline,
        sum(channel_attribution.attributed_won_opps) as attributed_won_opps,
        sum(channel_attribution.attributed_opps) as attributed_opps
    from {{ ref('fct_channel_attribution') }} as channel_attribution
    group by
        channel_attribution.model_name,
        channel_attribution.scope_name,
        channel_attribution.lookback_days,
        channel_attribution.half_life_days
)

select
    rolled.model_name,
    rolled.scope_name,
    rolled.lookback_days,
    rolled.half_life_days,
    rolled.attributed_revenue,
    totals.total_revenue,
    rolled.attributed_revenue - totals.total_revenue as revenue_gap,
    rolled.attributed_pipeline,
    totals.total_pipeline,
    rolled.attributed_pipeline - totals.total_pipeline as pipeline_gap,
    rolled.attributed_won_opps,
    totals.total_won_opps,
    rolled.attributed_won_opps - totals.total_won_opps as won_opp_gap,
    rolled.attributed_opps,
    totals.total_opps,
    rolled.attributed_opps - totals.total_opps as opp_gap
from rolled
cross join totals
