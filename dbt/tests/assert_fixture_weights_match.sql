with expected as (
    select
        weight_case_expected.opportunity_id,
        weight_case_expected.touch_id,
        weight_case_expected.model_name,
        cast(weight_case_expected.half_life_key as integer) as half_life_key,
        cast(weight_case_expected.credit as double) as credit
    from {{ ref('weight_case_expected') }} as weight_case_expected
),

actual as (
    select
        fixture_touch_credits.opportunity_id,
        fixture_touch_credits.touch_id,
        fixture_touch_credits.model_name,
        coalesce(fixture_touch_credits.half_life_days, -1) as half_life_key,
        fixture_touch_credits.credit
    from {{ ref('fixture_touch_credits') }} as fixture_touch_credits
)

select
    expected.opportunity_id,
    expected.touch_id,
    expected.model_name,
    expected.half_life_key,
    expected.credit as expected_credit,
    actual.credit as actual_credit
from expected
left join actual
    on
        expected.opportunity_id = actual.opportunity_id
        and expected.touch_id = actual.touch_id
        and expected.model_name = actual.model_name
        and expected.half_life_key = actual.half_life_key
where
    actual.touch_id is null
    or abs(actual.credit - expected.credit) > 0.000001
