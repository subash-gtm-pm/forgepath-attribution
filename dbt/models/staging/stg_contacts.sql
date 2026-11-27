select
    contacts.contact_id,
    contacts.account_id,
    lower(contacts.email) as email,
    contacts.full_name,
    contacts.title,
    contacts.persona,
    cast(contacts.created_at as timestamp) as created_at,
    {{ email_domain('contacts.email') }} as email_domain,
    contacts.is_synthetic
from {{ source('raw', 'contacts') }} as contacts
