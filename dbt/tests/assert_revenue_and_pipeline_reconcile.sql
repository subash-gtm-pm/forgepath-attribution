select
    reconciliation.model_name,
    reconciliation.scope_name,
    reconciliation.lookback_days,
    reconciliation.half_life_days,
    reconciliation.revenue_gap,
    reconciliation.pipeline_gap,
    reconciliation.won_opp_gap,
    reconciliation.opp_gap
from {{ ref('fct_reconciliation') }} as reconciliation
where
    abs(reconciliation.revenue_gap) > 0.05
    or abs(reconciliation.pipeline_gap) > 0.05
    or abs(reconciliation.won_opp_gap) > 0.05
    or abs(reconciliation.opp_gap) > 0.05
