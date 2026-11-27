{{ config(tags=['needs_data_driven']) }}

select
    comparison.model_name,
    comparison.scope_name,
    comparison.lookback_days,
    comparison.channel,
    comparison.attributed_revenue,
    comparison.revenue_share,
    comparison.attributed_pipeline
from {{ ref('fct_model_comparison') }} as comparison
