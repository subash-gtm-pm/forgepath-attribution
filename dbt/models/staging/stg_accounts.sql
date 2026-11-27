select
    accounts.account_id,
    accounts.account_name,
    accounts.domain,
    accounts.industry,
    accounts.employee_band,
    accounts.region,
    accounts.simulation_cohort,
    cast(accounts.created_at as timestamp) as created_at,
    accounts.is_synthetic
from {{ source('raw', 'accounts') }} as accounts
