select
    opportunities.opportunity_id,
    opportunities.account_id,
    accounts.account_name,
    accounts.domain,
    accounts.industry,
    accounts.employee_band,
    accounts.region,
    accounts.simulation_cohort,
    opportunities.opportunity_name,
    opportunities.stage,
    opportunities.amount,
    opportunities.created_at,
    opportunities.close_date,
    opportunities.simulation_archetype,
    case
        when opportunities.stage = 'closed_won' then opportunities.amount
        else 0
    end as revenue,
    case
        when opportunities.stage not in ('closed_won', 'closed_lost') then opportunities.amount
        else 0
    end as open_pipeline,
    opportunities.is_synthetic
from {{ ref('stg_opportunities') }} as opportunities
inner join {{ ref('stg_accounts') }} as accounts
    on opportunities.account_id = accounts.account_id
