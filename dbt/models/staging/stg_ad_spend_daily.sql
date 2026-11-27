select
    cast(spend.spend_date as date) as spend_date,
    spend.platform,
    spend.campaign_id,
    spend.campaign_name,
    case spend.platform
        when 'google_ads' then 'paid_search'
        when 'linkedin_ads' then 'paid_social'
        else 'unattributed'
    end as channel,
    cast(spend.spend as double) as spend,
    cast(spend.impressions as integer) as impressions,
    cast(spend.clicks as integer) as clicks,
    spend.is_synthetic
from {{ source('raw', 'ad_spend_daily') }} as spend
