-- Portfolio guard. Remove this test before loading a real CRM extract.
select accounts.account_id
from {{ ref('stg_accounts') }} as accounts
where not accounts.is_synthetic
