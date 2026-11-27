select
    links.link_id,
    links.cookie_id,
    lower(links.email) as email,
    links.gclid,
    links.li_fat_id,
    cast(links.linked_at as timestamp) as linked_at,
    links.method,
    links.is_synthetic
from {{ source('raw', 'identity_links') }} as links
