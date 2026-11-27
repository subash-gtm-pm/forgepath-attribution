with ranked as (
    select
        events.event_id,
        events.sequencer,
        events.sequence_name,
        events.campaign_name,
        lower(events.email) as email,
        events.event_type,
        cast(events.occurred_at as timestamp) as occurred_at,
        events.is_synthetic,
        row_number() over (
            partition by events.event_id
            order by cast(events.occurred_at as timestamp), events.event_id
        ) as row_num
    from {{ source('raw', 'email_events') }} as events
)

select
    ranked.event_id,
    ranked.sequencer,
    ranked.sequence_name,
    ranked.campaign_name,
    ranked.email,
    ranked.event_type,
    ranked.occurred_at,
    ranked.is_synthetic
from ranked
where ranked.row_num = 1
