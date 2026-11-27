select
    sessions.session_id,
    sessions.cookie_id,
    cast(sessions.occurred_at as timestamp) as occurred_at,
    sessions.utm_source,
    sessions.utm_medium,
    sessions.utm_campaign,
    sessions.utm_content,
    sessions.utm_term,
    sessions.referrer,
    sessions.gclid,
    sessions.li_fat_id,
    sessions.landing_page,
    cast(sessions.page_count as integer) as page_count,
    sessions.content_download,
    sessions.content_title,
    lower(sessions.email_entered) as email_entered,
    sessions.is_demo_request,
    case
        when sessions.content_download then 'content'
        when sessions.utm_medium = 'cpc' and sessions.utm_source = 'google' then 'paid_search'
        when sessions.utm_medium = 'cpc' and sessions.utm_source = 'linkedin' then 'paid_social'
        when
            sessions.utm_medium = 'organic'
            or lower(coalesce(sessions.referrer, '')) like '%google.%'
            or lower(coalesce(sessions.referrer, '')) like '%bing.%'
            then 'organic_search'
        when
            sessions.utm_source = 'partner'
            or lower(coalesce(sessions.referrer, '')) like '%marketplace.%'
            then 'partner'
        when
            coalesce(sessions.utm_source, '') = ''
            and coalesce(sessions.referrer, '') = ''
            then 'direct'
        else 'direct'
    end as channel,
    case
        when sessions.content_download then 'content_download'
        when sessions.is_demo_request then 'demo_request'
        else 'session'
    end as touch_type,
    sessions.is_synthetic
from {{ source('raw', 'web_sessions') }} as sessions
