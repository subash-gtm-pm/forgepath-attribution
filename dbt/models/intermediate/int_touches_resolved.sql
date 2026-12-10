with freemail as (
    select 'gmail.com' as email_domain
    union all
    select 'outlook.com' as email_domain
    union all
    select 'yahoo.com' as email_domain
    union all
    select 'hotmail.com' as email_domain
),

bridges as (
    select
        bridges.bridge_type,
        bridges.bridge_key,
        bridges.email
    from {{ ref('int_identity_bridges') }} as bridges
),

{# CRM account wins over email, then cookie, then click ids, then corporate
   domain. Freemail is excluded from the domain step because gmail.com is not
   a company. A meeting already logged in the CRM does not need a stitch. #}
resolved as (
    select
        touches.touch_id,
        touches.source_system,
        touches.source_event_id,
        touches.channel,
        touches.campaign_id,
        touches.campaign_name,
        touches.touch_type,
        touches.occurred_at,
        touches.cost,
        coalesce(
            touches.email,
            cookie_bridge.email,
            gclid_bridge.email,
            li_bridge.email
        ) as resolved_email,
        coalesce(
            touches.account_id_hint,
            direct_contact.account_id,
            cookie_contact.account_id,
            gclid_contact.account_id,
            li_contact.account_id,
            domain_account.account_id
        ) as account_id,
        coalesce(
            direct_contact.contact_id,
            cookie_contact.contact_id,
            gclid_contact.contact_id,
            li_contact.contact_id,
            domain_contact.contact_id
        ) as contact_id,
        case
            when touches.account_id_hint is not null then 'crm_account'
            when direct_contact.account_id is not null then 'email'
            when cookie_contact.account_id is not null then 'cookie'
            when gclid_contact.account_id is not null then 'gclid'
            when li_contact.account_id is not null then 'li_fat_id'
            when domain_account.account_id is not null then 'email_domain'
            else 'unresolved'
        end as identity_method
    from {{ ref('int_touches_union') }} as touches
    left join bridges as cookie_bridge
        on
            touches.cookie_id is not null
            and cookie_bridge.bridge_type = 'cookie'
            and touches.cookie_id = cookie_bridge.bridge_key
    left join bridges as gclid_bridge
        on
            touches.gclid is not null
            and gclid_bridge.bridge_type = 'gclid'
            and touches.gclid = gclid_bridge.bridge_key
    left join bridges as li_bridge
        on
            touches.li_fat_id is not null
            and li_bridge.bridge_type = 'li_fat_id'
            and touches.li_fat_id = li_bridge.bridge_key
    left join {{ ref('int_email_account') }} as direct_contact
        on touches.email = direct_contact.email
    left join {{ ref('int_email_account') }} as cookie_contact
        on cookie_bridge.email = cookie_contact.email
    left join {{ ref('int_email_account') }} as gclid_contact
        on gclid_bridge.email = gclid_contact.email
    left join {{ ref('int_email_account') }} as li_contact
        on li_bridge.email = li_contact.email
    left join {{ ref('stg_accounts') }} as domain_account
        on
            {{ email_domain("coalesce(touches.email, cookie_bridge.email, gclid_bridge.email, li_bridge.email)") }} = domain_account.domain
            and {{ email_domain("coalesce(touches.email, cookie_bridge.email, gclid_bridge.email, li_bridge.email)") }} not in (
                select freemail.email_domain from freemail
            )
    left join {{ ref('int_email_account') }} as domain_contact
        on
            domain_account.account_id = domain_contact.account_id
            and coalesce(
                touches.email,
                cookie_bridge.email,
                gclid_bridge.email,
                li_bridge.email
            ) = domain_contact.email
)

select
    resolved.touch_id,
    resolved.source_system,
    resolved.source_event_id,
    resolved.channel,
    resolved.campaign_id,
    resolved.campaign_name,
    resolved.touch_type,
    resolved.occurred_at,
    resolved.cost,
    resolved.resolved_email,
    resolved.account_id,
    resolved.contact_id,
    resolved.identity_method,
    resolved.account_id is not null as is_resolved
from resolved
