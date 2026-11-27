with prioritized as (
    select
        touches.*,
        case touches.touch_type
            when 'meeting' then 6
            when 'demo_request' then 5
            when 'email_reply' then 5
            when 'webinar_attend' then 5
            when 'content_download' then 4
            when 'email_send' then 3
            when 'ad_click' then 2
            else 1
        end as touch_priority
    from {{ ref('int_touches_resolved') }} as touches
    where touches.account_id is not null
),

ranked as (
    select
        prioritized.*,
        row_number() over (
            partition by
                prioritized.account_id,
                prioritized.channel,
                coalesce(prioritized.campaign_name, ''),
                cast(prioritized.occurred_at as date)
            order by
                prioritized.touch_priority desc,
                prioritized.occurred_at asc,
                prioritized.touch_id asc
        ) as row_num
    from prioritized
)

select
    ranked.touch_id,
    ranked.source_system,
    ranked.source_event_id,
    ranked.channel,
    ranked.campaign_id,
    ranked.campaign_name,
    ranked.touch_type,
    ranked.occurred_at,
    ranked.cost,
    ranked.resolved_email,
    ranked.account_id,
    ranked.contact_id,
    ranked.identity_method
from ranked
where ranked.row_num = 1
