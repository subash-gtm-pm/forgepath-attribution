{{ config(tags=['needs_data_driven']) }}

select
    channel_attribution.model_name,
    channel_attribution.scope_name,
    channel_attribution.lookback_days,
    channel_attribution.half_life_days,
    channel_attribution.channel,
    channel_attribution.attributed_revenue,
    channel_attribution.attributed_pipeline,
    channel_attribution.attributed_open_pipeline,
    channel_attribution.attributed_won_opps,
    channel_attribution.attributed_opps,
    channel_attribution.baseline_conversion_rate,
    channel_attribution.removal_effect,
    channel_attribution.model_family,
    channel_attribution.attributed_revenue / nullif(sum(channel_attribution.attributed_revenue) over (
        partition by
            channel_attribution.model_name,
            channel_attribution.scope_name,
            channel_attribution.lookback_days,
            channel_attribution.half_life_days
    ), 0) as revenue_share
from {{ ref('fct_channel_attribution') }} as channel_attribution
where
    channel_attribution.model_name <> 'time_decay'
    or channel_attribution.half_life_days = {{ var('default_half_life_days') }}
