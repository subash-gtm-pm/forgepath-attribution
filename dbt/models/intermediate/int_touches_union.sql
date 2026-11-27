with sessions_kept as (
    select sessions.*
    from {{ ref('stg_web_sessions') }} as sessions
    where not exists (
        select 1 as matched
        from {{ ref('stg_ad_clicks') }} as clicks
        where (
            sessions.gclid is not null
            and sessions.gclid = clicks.gclid
        )
        or (
            sessions.li_fat_id is not null
            and sessions.li_fat_id = clicks.li_fat_id
        )
    )
),

first_sends as (
    select ranked.*
    from (
        select
            events.*,
            row_number() over (
                partition by events.email, events.sequence_name
                order by events.occurred_at, events.event_id
            ) as row_num
        from {{ ref('stg_email_events') }} as events
        where events.event_type = 'send'
    ) as ranked
    where ranked.row_num = 1
)

select
    clicks.click_id as touch_id,
    'ad_platform' as source_system,
    clicks.click_id as source_event_id,
    clicks.channel,
    clicks.campaign_id,
    clicks.campaign_name,
    'ad_click' as touch_type,
    clicks.occurred_at,
    cast(null as varchar) as email,
    cast(null as varchar) as cookie_id,
    clicks.gclid,
    clicks.li_fat_id,
    cast(null as varchar) as account_id_hint,
    clicks.cost
from {{ ref('stg_ad_clicks') }} as clicks

union all

select
    sessions_kept.session_id as touch_id,
    'web' as source_system,
    sessions_kept.session_id as source_event_id,
    sessions_kept.channel,
    sessions_kept.utm_campaign as campaign_id,
    coalesce(sessions_kept.content_title, sessions_kept.utm_campaign, sessions_kept.landing_page) as campaign_name,
    sessions_kept.touch_type,
    sessions_kept.occurred_at,
    sessions_kept.email_entered as email,
    sessions_kept.cookie_id,
    sessions_kept.gclid,
    sessions_kept.li_fat_id,
    cast(null as varchar) as account_id_hint,
    cast(null as double) as cost
from sessions_kept

union all

select
    webinars.attendance_id as touch_id,
    'webinar' as source_system,
    webinars.attendance_id as source_event_id,
    'webinar' as channel,
    webinars.webinar_id as campaign_id,
    webinars.campaign_name,
    'webinar_attend' as touch_type,
    webinars.attended_at as occurred_at,
    webinars.email,
    cast(null as varchar) as cookie_id,
    cast(null as varchar) as gclid,
    cast(null as varchar) as li_fat_id,
    cast(null as varchar) as account_id_hint,
    cast(null as double) as cost
from {{ ref('stg_webinar_attendance') }} as webinars
where webinars.attended

union all

select
    first_sends.event_id as touch_id,
    'sequencer' as source_system,
    first_sends.event_id as source_event_id,
    'outbound_email' as channel,
    first_sends.sequence_name as campaign_id,
    first_sends.campaign_name,
    'email_send' as touch_type,
    first_sends.occurred_at,
    first_sends.email,
    cast(null as varchar) as cookie_id,
    cast(null as varchar) as gclid,
    cast(null as varchar) as li_fat_id,
    cast(null as varchar) as account_id_hint,
    cast(null as double) as cost
from first_sends

union all

select
    replies.event_id as touch_id,
    'sequencer' as source_system,
    replies.event_id as source_event_id,
    'outbound_email' as channel,
    replies.sequence_name as campaign_id,
    replies.campaign_name,
    'email_reply' as touch_type,
    replies.occurred_at,
    replies.email,
    cast(null as varchar) as cookie_id,
    cast(null as varchar) as gclid,
    cast(null as varchar) as li_fat_id,
    cast(null as varchar) as account_id_hint,
    cast(null as double) as cost
from {{ ref('stg_email_events') }} as replies
where replies.event_type = 'reply'

union all

select
    meetings.meeting_id as touch_id,
    'crm_meeting' as source_system,
    meetings.meeting_id as source_event_id,
    'sdr' as channel,
    meetings.meeting_type as campaign_id,
    meetings.meeting_type as campaign_name,
    'meeting' as touch_type,
    meetings.occurred_at,
    meetings.email,
    cast(null as varchar) as cookie_id,
    cast(null as varchar) as gclid,
    cast(null as varchar) as li_fat_id,
    meetings.account_id as account_id_hint,
    cast(null as double) as cost
from {{ ref('stg_sdr_meetings') }} as meetings
where meetings.held
