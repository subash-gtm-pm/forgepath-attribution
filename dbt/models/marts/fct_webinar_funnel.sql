select
    webinars.webinar_id,
    webinars.webinar_name,
    count(*) as registrations,
    sum(case when webinars.attended then 1 else 0 end) as attendees
from {{ ref('stg_webinar_attendance') }} as webinars
group by webinars.webinar_id, webinars.webinar_name
