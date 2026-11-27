select
    (select count(*) from {{ ref('stg_ad_clicks') }}) as ad_clicks,
    (
        select count(*)
        from {{ ref('int_touches_resolved') }} as touches
        where
            touches.source_system = 'ad_platform'
            and touches.is_resolved
    ) as resolved_ad_clicks,
    (
        select coalesce(sum(touches.cost), 0)
        from {{ ref('int_touches_resolved') }} as touches
        where
            touches.source_system = 'ad_platform'
            and not touches.is_resolved
    ) as unresolved_click_cost,
    (select coalesce(sum(clicks.cost), 0) from {{ ref('stg_ad_clicks') }} as clicks) as click_cost,
    (select count(*) from {{ ref('stg_identity_links') }}) as identity_links,
    (
        select count(*)
        from {{ ref('stg_contacts') }} as contacts
        where contacts.email_domain in ('gmail.com', 'outlook.com', 'yahoo.com', 'hotmail.com')
    ) as freemail_contacts,
    (select count(*) from {{ ref('fct_opportunities') }}) as opportunities,
    (
        select count(distinct touches.opportunity_id)
        from {{ ref('int_opportunity_touches') }} as touches
        where
            touches.channel = 'unattributed'
            and touches.scope_name = 'sourced'
            and touches.lookback_days = {{ var('default_lookback_days') }}
    ) as sourced_opps_without_a_touch
