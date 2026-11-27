select
    meetings.meeting_id,
    lower(meetings.email) as email,
    meetings.account_id,
    meetings.sdr_name,
    meetings.meeting_type,
    cast(meetings.occurred_at as timestamp) as occurred_at,
    meetings.held,
    meetings.is_synthetic
from {{ source('raw', 'sdr_meetings') }} as meetings
