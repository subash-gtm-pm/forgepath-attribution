select
    webinars.attendance_id,
    webinars.platform,
    webinars.webinar_id,
    webinars.webinar_name,
    webinars.campaign_name,
    lower(webinars.email) as email,
    cast(webinars.registered_at as timestamp) as registered_at,
    webinars.attended,
    cast(webinars.attended_at as timestamp) as attended_at,
    cast(webinars.engagement_minutes as double) as engagement_minutes,
    webinars.is_synthetic
from {{ source('raw', 'webinar_attendance') }} as webinars
