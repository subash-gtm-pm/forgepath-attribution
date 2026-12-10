{# Warehouse implementation of forgepath.weights. The fixture seed locks the two together.
   Residue is added to the largest credit for the same reason as weights._finalize:
   attributed dollars have to equal the opportunity amount, not 0.999999 of it. #}
{% macro attribution_select(relation) %}
with base as (
    select
        opportunity_id,
        account_id,
        touch_id,
        occurred_at,
        days_before_anchor,
        touch_type,
        channel,
        campaign_id,
        campaign_name,
        amount,
        stage,
        scope_name,
        lookback_days,
        simulation_archetype,
        industry,
        anchor_at,
        row_number() over (
            partition by opportunity_id, scope_name, lookback_days
            order by occurred_at, touch_id
        ) as pos,
        count(*) over (
            partition by opportunity_id, scope_name, lookback_days
        ) as n_touches
    from {{ relation }}
),

flagged as (
    select
        base.*,
        min(
            case
                when base.touch_type in (
                    'content_download',
                    'webinar_attend',
                    'email_reply',
                    'demo_request',
                    'meeting'
                ) then base.pos
            end
        ) over (
            partition by base.opportunity_id, base.scope_name, base.lookback_days
        ) as first_engagement_pos
    from base
),

keyed as (
    select
        flagged.*,
        coalesce(
            flagged.first_engagement_pos,
            case
                when flagged.n_touches < 3 then 1
                else cast(floor((flagged.n_touches - 1) / 2.0) + 1 as integer)
            end
        ) as lead_pos
    from flagged
),

weighted as (
    select
        keyed.*,
        case when keyed.pos = 1 then 1.0 else 0.0 end as first_raw,
        case when keyed.pos = keyed.n_touches then 1.0 else 0.0 end as last_raw,
        1.0 / keyed.n_touches as linear_raw,
        case
            when keyed.n_touches = 1 then 1.0
            when keyed.n_touches = 2 then 0.5
            when keyed.pos = 1 or keyed.pos = keyed.n_touches then {{ var('u_shape_end') }}
            else {{ var('u_shape_middle') }} / (keyed.n_touches - 2)
        end as u_raw,
        (
            case when keyed.pos = 1 then {{ var('w_shape_key') }} else 0.0 end
            + case when keyed.pos = keyed.lead_pos then {{ var('w_shape_key') }} else 0.0 end
            + case when keyed.pos = keyed.n_touches then {{ var('w_shape_key') }} else 0.0 end
        ) as key_weight
    from keyed
),

w_ready as (
    select
        weighted.*,
        case when weighted.key_weight = 0 then 1 else 0 end as is_middle,
        sum(case when weighted.key_weight = 0 then 1 else 0 end) over (
            partition by weighted.opportunity_id, weighted.scope_name, weighted.lookback_days
        ) as middle_n,
        sum(weighted.key_weight) over (
            partition by weighted.opportunity_id, weighted.scope_name, weighted.lookback_days
        ) as key_sum
    from weighted
),

position_credits as (
    select
        w_ready.*,
        case
            when w_ready.n_touches = 1 then 1.0
            when w_ready.middle_n > 0 and w_ready.is_middle = 1
                then {{ var('w_shape_middle') }} / w_ready.middle_n
            when w_ready.middle_n > 0 then w_ready.key_weight
            else w_ready.key_weight / nullif(w_ready.key_sum, 0)
        end as w_raw
    from w_ready
),

decay as (
    select
        position_credits.*,
        half_lives.half_life_days,
        {{ power2('-position_credits.days_before_anchor * 1.0 / half_lives.half_life_days') }}
            as decay_raw
    from position_credits
    cross join (
        {% for half_life in var('half_life_days_list') %}
        select {{ half_life }} as half_life_days
        {% if not loop.last %}
        union all
        {% endif %}
        {% endfor %}
    ) as half_lives
),

long_credits as (
    select
        position_credits.opportunity_id,
        position_credits.account_id,
        position_credits.touch_id,
        position_credits.occurred_at,
        position_credits.days_before_anchor,
        position_credits.touch_type,
        position_credits.channel,
        position_credits.campaign_id,
        position_credits.campaign_name,
        position_credits.amount,
        position_credits.stage,
        position_credits.scope_name,
        position_credits.lookback_days,
        position_credits.simulation_archetype,
        position_credits.industry,
        position_credits.anchor_at,
        position_credits.pos,
        position_credits.n_touches,
        'first_touch' as model_name,
        cast(null as integer) as half_life_days,
        position_credits.first_raw as credit_raw
    from position_credits
    union all
    select
        position_credits.opportunity_id,
        position_credits.account_id,
        position_credits.touch_id,
        position_credits.occurred_at,
        position_credits.days_before_anchor,
        position_credits.touch_type,
        position_credits.channel,
        position_credits.campaign_id,
        position_credits.campaign_name,
        position_credits.amount,
        position_credits.stage,
        position_credits.scope_name,
        position_credits.lookback_days,
        position_credits.simulation_archetype,
        position_credits.industry,
        position_credits.anchor_at,
        position_credits.pos,
        position_credits.n_touches,
        'last_touch' as model_name,
        cast(null as integer) as half_life_days,
        position_credits.last_raw as credit_raw
    from position_credits
    union all
    select
        position_credits.opportunity_id,
        position_credits.account_id,
        position_credits.touch_id,
        position_credits.occurred_at,
        position_credits.days_before_anchor,
        position_credits.touch_type,
        position_credits.channel,
        position_credits.campaign_id,
        position_credits.campaign_name,
        position_credits.amount,
        position_credits.stage,
        position_credits.scope_name,
        position_credits.lookback_days,
        position_credits.simulation_archetype,
        position_credits.industry,
        position_credits.anchor_at,
        position_credits.pos,
        position_credits.n_touches,
        'linear' as model_name,
        cast(null as integer) as half_life_days,
        position_credits.linear_raw as credit_raw
    from position_credits
    union all
    select
        position_credits.opportunity_id,
        position_credits.account_id,
        position_credits.touch_id,
        position_credits.occurred_at,
        position_credits.days_before_anchor,
        position_credits.touch_type,
        position_credits.channel,
        position_credits.campaign_id,
        position_credits.campaign_name,
        position_credits.amount,
        position_credits.stage,
        position_credits.scope_name,
        position_credits.lookback_days,
        position_credits.simulation_archetype,
        position_credits.industry,
        position_credits.anchor_at,
        position_credits.pos,
        position_credits.n_touches,
        'u_shaped' as model_name,
        cast(null as integer) as half_life_days,
        position_credits.u_raw as credit_raw
    from position_credits
    union all
    select
        position_credits.opportunity_id,
        position_credits.account_id,
        position_credits.touch_id,
        position_credits.occurred_at,
        position_credits.days_before_anchor,
        position_credits.touch_type,
        position_credits.channel,
        position_credits.campaign_id,
        position_credits.campaign_name,
        position_credits.amount,
        position_credits.stage,
        position_credits.scope_name,
        position_credits.lookback_days,
        position_credits.simulation_archetype,
        position_credits.industry,
        position_credits.anchor_at,
        position_credits.pos,
        position_credits.n_touches,
        'w_shaped' as model_name,
        cast(null as integer) as half_life_days,
        position_credits.w_raw as credit_raw
    from position_credits
    union all
    select
        decay.opportunity_id,
        decay.account_id,
        decay.touch_id,
        decay.occurred_at,
        decay.days_before_anchor,
        decay.touch_type,
        decay.channel,
        decay.campaign_id,
        decay.campaign_name,
        decay.amount,
        decay.stage,
        decay.scope_name,
        decay.lookback_days,
        decay.simulation_archetype,
        decay.industry,
        decay.anchor_at,
        decay.pos,
        decay.n_touches,
        'time_decay' as model_name,
        decay.half_life_days,
        decay.decay_raw as credit_raw
    from decay
),

normalised as (
    select
        long_credits.*,
        long_credits.credit_raw / nullif(sum(long_credits.credit_raw) over (
            partition by
                long_credits.opportunity_id,
                long_credits.scope_name,
                long_credits.lookback_days,
                long_credits.model_name,
                long_credits.half_life_days
        ), 0) as credit_norm
    from long_credits
),

credited as (
    select
        normalised.*,
        normalised.credit_norm + case
            when row_number() over (
                partition by
                    normalised.opportunity_id,
                    normalised.scope_name,
                    normalised.lookback_days,
                    normalised.model_name,
                    normalised.half_life_days
                order by normalised.credit_norm desc, normalised.touch_id
            ) = 1
                then 1.0 - sum(normalised.credit_norm) over (
                    partition by
                        normalised.opportunity_id,
                        normalised.scope_name,
                        normalised.lookback_days,
                        normalised.model_name,
                        normalised.half_life_days
                )
            else 0.0
        end as credit
    from normalised
)

select
    credited.opportunity_id,
    credited.account_id,
    credited.touch_id,
    credited.occurred_at,
    credited.days_before_anchor,
    credited.touch_type,
    credited.channel,
    credited.campaign_id,
    credited.campaign_name,
    credited.amount,
    credited.stage,
    credited.scope_name,
    credited.lookback_days,
    credited.simulation_archetype,
    credited.industry,
    credited.anchor_at,
    credited.pos,
    credited.n_touches,
    credited.model_name,
    credited.half_life_days,
    credited.credit,
    credited.credit * credited.amount as attributed_pipeline,
    credited.credit * case
        when credited.stage = 'closed_won' then credited.amount else 0
    end as attributed_revenue,
    credited.credit * case
        when credited.stage not in ('closed_won', 'closed_lost') then credited.amount else 0
    end as attributed_open_pipeline,
    case when credited.stage = 'closed_won' then credited.credit else 0 end as attributed_won_opps,
    credited.credit as attributed_opps
from credited
{% endmacro %}
