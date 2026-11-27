with media as (
    select
        spend.campaign_id,
        sum(spend.spend) as media_spend
    from {{ ref('stg_ad_spend_daily') }} as spend
    group by spend.campaign_id
)

select
    credits.model_name,
    credits.scope_name,
    credits.lookback_days,
    credits.half_life_days,
    credits.channel,
    credits.campaign_id,
    credits.campaign_name,
    sum(credits.attributed_revenue) as attributed_revenue,
    sum(credits.attributed_pipeline) as attributed_pipeline,
    sum(credits.attributed_won_opps) as attributed_won_opps,
    sum(credits.attributed_opps) as attributed_opps,
    max(media.media_spend) as media_spend,
    sum(credits.attributed_revenue) / nullif(max(media.media_spend), 0) as roas
from {{ ref('fct_touch_credits') }} as credits
left join media
    on credits.campaign_id = media.campaign_id
group by
    credits.model_name,
    credits.scope_name,
    credits.lookback_days,
    credits.half_life_days,
    credits.channel,
    credits.campaign_id,
    credits.campaign_name
