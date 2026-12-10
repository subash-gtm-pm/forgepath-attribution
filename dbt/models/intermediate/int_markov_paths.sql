{# One row per account, not per opportunity. A buying committee is one chain.
   Scoring each deal would count the same meeting once per opportunity. #}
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

account_value as (
    select
        opportunities.account_id,
        min(opportunities.created_at) as first_created,
        min(case when opportunities.stage = 'closed_won' then opportunities.close_date end) as first_won_close,
        min(case when opportunities.stage = 'closed_lost' then opportunities.close_date end) as first_lost_close,
        sum(opportunities.amount) as pipeline,
        sum(case when opportunities.stage = 'closed_won' then opportunities.amount else 0 end) as revenue,
        sum(case when opportunities.stage = 'closed_won' then 1 else 0 end) as won_opps,
        count(*) as opp_count
    from {{ ref('stg_opportunities') }} as opportunities
    group by opportunities.account_id
),

anchors as (
    select
        accounts.account_id,
        scopes.scope_name,
        lookbacks.lookback_days,
        case
            when scopes.scope_name = 'sourced'
                then coalesce(account_value.first_created, cast('{{ var("as_of_timestamp") }}' as timestamp))
            else coalesce(
                account_value.first_won_close,
                account_value.first_lost_close,
                cast('{{ var("as_of_timestamp") }}' as timestamp)
            )
        end as anchor_at,
        coalesce(account_value.revenue, 0) as revenue,
        coalesce(account_value.pipeline, 0) as pipeline,
        coalesce(account_value.won_opps, 0) as won_opps,
        coalesce(account_value.opp_count, 0) as opp_count
    from {{ ref('stg_accounts') }} as accounts
    cross join scopes
    cross join lookbacks
    left join account_value
        on accounts.account_id = account_value.account_id
),

windowed as (
    select
        anchors.account_id,
        anchors.scope_name,
        anchors.lookback_days,
        anchors.revenue,
        anchors.pipeline,
        anchors.won_opps,
        anchors.opp_count,
        touches.channel,
        touches.occurred_at,
        touches.touch_id
    from anchors
    left join {{ ref('int_touches_sessionized') }} as touches
        on
            anchors.account_id = touches.account_id
            and anchors.anchor_at >= touches.occurred_at
            and anchors.anchor_at
            < {{ add_days('touches.occurred_at', 'anchors.lookback_days') }}
)

select
    windowed.account_id as entity_id,
    windowed.scope_name,
    windowed.lookback_days,
    coalesce(
        {{ path_agg('windowed.channel', 'windowed.occurred_at, windowed.touch_id') }},
        ''
    ) as path,
    windowed.revenue,
    windowed.pipeline,
    windowed.won_opps,
    windowed.opp_count
from windowed
group by
    windowed.account_id,
    windowed.scope_name,
    windowed.lookback_days,
    windowed.revenue,
    windowed.pipeline,
    windowed.won_opps,
    windowed.opp_count
