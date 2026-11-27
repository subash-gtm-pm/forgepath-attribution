with cookie_ranked as (
    select
        links.cookie_id,
        links.email,
        row_number() over (
            partition by links.cookie_id
            order by links.linked_at, links.link_id
        ) as row_num
    from {{ ref('stg_identity_links') }} as links
    where
        links.cookie_id is not null
        and links.email is not null
),

gclid_ranked as (
    select
        links.gclid,
        links.email,
        row_number() over (
            partition by links.gclid
            order by links.linked_at, links.link_id
        ) as row_num
    from {{ ref('stg_identity_links') }} as links
    where
        links.gclid is not null
        and links.email is not null
),

li_ranked as (
    select
        links.li_fat_id,
        links.email,
        row_number() over (
            partition by links.li_fat_id
            order by links.linked_at, links.link_id
        ) as row_num
    from {{ ref('stg_identity_links') }} as links
    where
        links.li_fat_id is not null
        and links.email is not null
)

select
    cast(null as varchar) as bridge_type,
    cast(null as varchar) as bridge_key,
    cast(null as varchar) as email
where false

union all

select
    'cookie' as bridge_type,
    cookie_ranked.cookie_id as bridge_key,
    cookie_ranked.email
from cookie_ranked
where cookie_ranked.row_num = 1

union all

select
    'gclid' as bridge_type,
    gclid_ranked.gclid as bridge_key,
    gclid_ranked.email
from gclid_ranked
where gclid_ranked.row_num = 1

union all

select
    'li_fat_id' as bridge_type,
    li_ranked.li_fat_id as bridge_key,
    li_ranked.email
from li_ranked
where li_ranked.row_num = 1
