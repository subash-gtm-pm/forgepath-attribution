"""Worked examples for the position and time-decay rules."""

from datetime import datetime, timedelta

from forgepath.weights import Touch, assign_weights, time_decay, u_shaped, w_shaped


def _touch(index: int, days: int, touch_type: str, channel: str = "content") -> Touch:
    anchor = datetime(2026, 6, 1, 12, 0, 0)
    return Touch(
        touch_id=f"t{index}",
        occurred_at=anchor - timedelta(days=days),
        days_before_anchor=days,
        touch_type=touch_type,
        channel=channel,
    )


def _weights(touches: list[Touch], model: str, half_life: int | None = None) -> list[float]:
    return assign_weights(touches)[(model, half_life)]


def test_single_touch_takes_full_credit_on_every_rule():
    touches = [_touch(1, 0, "demo_request", "direct")]
    assigned = assign_weights(touches)
    for key, weights in assigned.items():
        assert weights == [1.0], key


def test_two_touch_position_rules():
    touches = [
        _touch(1, 10, "ad_click", "paid_search"),
        _touch(2, 0, "meeting", "sdr"),
    ]
    assert _weights(touches, "first_touch") == [1.0, 0.0]
    assert _weights(touches, "last_touch") == [0.0, 1.0]
    assert _weights(touches, "linear") == [0.5, 0.5]
    assert _weights(touches, "u_shaped") == [0.5, 0.5]


def test_time_decay_half_life_splits_one_third_two_thirds():
    # 2^(-10/10) = 0.5 and 2^0 = 1, so the shares are 1/3 and 2/3.
    weights = time_decay([10, 0], half_life_days=10)
    assert abs(weights[0] - (1 / 3)) < 1e-9
    assert abs(weights[1] - (2 / 3)) < 1e-9
    assert abs(sum(weights) - 1) < 1e-12


def test_recent_touch_beats_an_older_touch_on_time_decay():
    older, newer = time_decay([40, 3], half_life_days=14)
    assert newer > older


def test_u_shape_four_touches():
    assert u_shaped(4) == [0.4, 0.1, 0.1, 0.4]


def test_w_shape_puts_ten_percent_on_the_non_milestone():
    touches = [
        _touch(1, 40, "ad_click", "paid_social"),
        _touch(2, 20, "email_reply", "outbound_email"),
        _touch(3, 10, "content_download", "content"),
        _touch(4, 0, "meeting", "sdr"),
    ]
    weights = w_shaped(touches)
    assert weights == [0.3, 0.3, 0.1, 0.3]


def test_w_shape_combines_milestones_that_are_the_same_touch():
    # First touch is already the earliest engagement, so it keeps 30% + 30%.
    touches = [
        _touch(1, 15, "email_reply", "outbound_email"),
        _touch(2, 8, "content_download", "content"),
        _touch(3, 1, "meeting", "sdr"),
    ]
    assert w_shaped(touches) == [0.6, 0.1, 0.3]


def test_weights_sum_to_one_and_follow_input_time_order():
    touches = [
        _touch(2, 0, "meeting", "sdr"),
        _touch(1, 12, "ad_click", "paid_search"),
    ]
    assigned = assign_weights(touches, half_lives=(14,))
    # Returned weights follow chronological order, not input order.
    assert assigned[("first_touch", None)][0] == 1.0
    for weights in assigned.values():
        assert abs(sum(weights) - 1) < 1e-12
        assert all(weight >= -1e-12 for weight in weights)
