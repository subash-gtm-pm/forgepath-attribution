"""The what-if curve stays anchored at today's spend."""

from forgepath.scenarios import reallocate


def test_unit_multipliers_reproduce_the_operating_point():
    result = reallocate(
        ["paid_search", "paid_social"],
        [100.0, 50.0],
        [300.0, 80.0],
        [1.0, 1.0],
        alpha=0.65,
    )
    for row in result:
        assert abs(row.new_spend - row.spend) < 1e-9
        assert abs(row.new_revenue - row.revenue) < 1e-9


def test_total_spend_is_held_constant():
    result = reallocate(
        ["paid_search", "outbound_email", "content"],
        [200.0, 40.0, 60.0],
        [100.0, 90.0, 30.0],
        [2.0, 0.5, 1.0],
        alpha=0.7,
    )
    assert abs(sum(row.new_spend for row in result) - 300.0) < 1e-8


def test_shifting_budget_toward_higher_roas_raises_revenue_but_sublinearly():
    # Email ROAS is 5, search ROAS is 1. Alpha 1 is the linear case.
    linear = reallocate(
        ["paid_search", "outbound_email"],
        [100.0, 20.0],
        [100.0, 100.0],
        [0.5, 3.0],
        alpha=1.0,
    )
    concave = reallocate(
        ["paid_search", "outbound_email"],
        [100.0, 20.0],
        [100.0, 100.0],
        [0.5, 3.0],
        alpha=0.6,
    )
    linear_gain = sum(row.revenue_delta for row in linear)
    concave_gain = sum(row.revenue_delta for row in concave)
    assert linear_gain > 0
    assert concave_gain > 0
    assert concave_gain < linear_gain


def test_zero_spend_channel_is_not_invented():
    result = reallocate(
        ["direct", "paid_search"],
        [0.0, 80.0],
        [10.0, 40.0],
        [5.0, 1.0],
        alpha=0.5,
    )
    direct, paid = result
    assert direct.new_spend == 0
    assert abs(paid.new_spend - 80) < 1e-9
