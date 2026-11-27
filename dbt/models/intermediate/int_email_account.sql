select
    contacts.email,
    contacts.contact_id,
    contacts.account_id,
    contacts.email_domain
from {{ ref('stg_contacts') }} as contacts
