select
    roles.opportunity_id,
    roles.contact_id,
    roles.role_name,
    roles.is_primary,
    roles.is_synthetic
from {{ source('raw', 'opportunity_contact_roles') }} as roles
