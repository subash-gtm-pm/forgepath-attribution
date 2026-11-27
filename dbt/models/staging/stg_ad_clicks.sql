with ranked as (
    select
        clicks.click_id,
        clicks.platform,
        clicks.campaign_id,
        clicks.campaign_name,
        cast(clicks.occurred_at as timestamp) as occurred_at,
        cast(clicks.cost as double) as cost,
        clicks.gclid,
        clicks.li_fat_id,
        clicks.utm_source,
        clicks.utm_medium,
        clicks.utm_campaign,
        clicks.utm_content,
        clicks.utm_term,
        clicks.landing_page,
        clicks.is_synthetic,
        row_number() over (
            partition by clicks.click_id
            order by cast(clicks.occurred_at as timestamp), clicks.click_id
        ) as row_num
    from {{ source('raw', 'ad_clicks') }} as clicks
)

select
    ranked.click_id,
    ranked.platform,
    ranked.campaign_id,
    ranked.campaign_name,
    ranked.occurred_at,
    ranked.cost,
    ranked.gclid,
    ranked.li_fat_id,
    ranked.utm_source,
    ranked.utm_medium,
    ranked.utm_campaign,
    ranked.utm_content,
    ranked.utm_term,
    ranked.landing_page,
    case ranked.platform
        when 'google_ads' then 'paid_search'
        when 'linkedin_ads' then 'paid_social'
        else 'unattributed'
    end as channel,
    ranked.is_synthetic
from ranked
where ranked.row_num = 1
