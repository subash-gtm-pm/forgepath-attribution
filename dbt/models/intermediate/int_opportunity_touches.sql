with lookbacks as (
    {% for days in var('lookback_days_list') %}
        select {{ days }} as lookback_days
        {% if not loop.last %}
            union all
        {% endif %}
    {% endfor %}
),

scopes as (
    select 'sourced' as scope_name
    union all
    select 'influenced' as scope_name
),

opportunities as (
    select
        opportunities.opportunity_id,
        opportunities.account_id,
        opportunities.stage,
        opportunities.amount,
        opportunities.created_at,
        opportunities.close_date,
        opportunities.simulation_archetype,
        accounts.industry
    from {{ ref('stg_opportunities') }} as opportunities
    inner join {{ ref('stg_accounts') }} as accounts
        on opportunities.account_id = accounts.account_id
),

anchors as (
    select
        opportunities.opportunity_id,
        opportunities.account_id,
        opportunities.stage,
        opportunities.amount,
        opportunities.created_at,
        opportunities.close_date,
        opportunities.simulation_archetype,
        opportunities.industry,
        scopes.scope_name,
        lookbacks.lookback_days,
        {# Sourced stops at create, so a meeting booked afterwards cannot
           "source" the deal. Open deals have no close, so influenced uses
           end-of-day as-of rather than dropping them from pipeline. #}
        case
            when scopes.scope_name = 'sourced' then opportunities.created_at
            when opportunities.close_date is not null then opportunities.close_date
            else cast('{{ var("as_of_timestamp") }}' as timestamp)
        end as anchor_at
    from opportunities
    cross join scopes
    cross join lookbacks
),

joined as (
    select
        anchors.opportunity_id,
        anchors.account_id,
        anchors.stage,
        anchors.amount,
        anchors.created_at,
        anchors.close_date,
        anchors.simulation_archetype,
        anchors.industry,
        anchors.scope_name,
        anchors.lookback_days,
        anchors.anchor_at,
        touches.touch_id,
        touches.channel,
        touches.campaign_id,
        touches.campaign_name,
        touches.touch_type,
        touches.occurred_at,
        {{ days_between('touches.occurred_at', 'anchors.anchor_at') }} as days_before_anchor
    from anchors
    inner join {{ ref('int_touches_sessionized') }} as touches
        on
            anchors.account_id = touches.account_id
            and anchors.anchor_at >= touches.occurred_at
            and anchors.anchor_at
            < {{ add_days('touches.occurred_at', 'anchors.lookback_days') }}
),

missing as (
    select
        anchors.opportunity_id,
        anchors.account_id,
        anchors.stage,
        anchors.amount,
        anchors.created_at,
        anchors.close_date,
        anchors.simulation_archetype,
        anchors.industry,
        anchors.scope_name,
        anchors.lookback_days,
        anchors.anchor_at,
        'unattributed' as touch_id,
        'unattributed' as channel,
        cast(null as varchar) as campaign_id,
        '(unattributed)' as campaign_name,
        'unattributed' as touch_type,
        anchors.anchor_at as occurred_at,
        0 as days_before_anchor
    from anchors
    where not exists (
        select 1 as found_touch
        from joined
        where
            joined.opportunity_id = anchors.opportunity_id
            and joined.scope_name = anchors.scope_name
            and joined.lookback_days = anchors.lookback_days
    )
)

select * from joined
union all
select * from missing
