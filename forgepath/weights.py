"""Position-based and time-decay credit.

This module is the specification. The dbt macro ``attribution_weights`` is the
warehouse implementation of the same rules. Tests lock the worked examples in
``docs/attribution-methodology.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from forgepath.config import DEFAULT_HALF_LIFE_DAYS, HALF_LIFE_DAYS
from forgepath.taxonomy import (
    ENGAGEMENT_TOUCH_TYPES,
    U_SHAPE_END,
    U_SHAPE_MIDDLE,
    W_SHAPE_KEY,
    W_SHAPE_MIDDLE,
)


@dataclass(frozen=True)
class Touch:
    touch_id: str
    occurred_at: datetime
    days_before_anchor: int
    touch_type: str
    channel: str = ""


def _finalize(raw: list[float]) -> list[float]:
    """Force the weights to sum to 1.

    A controller checks that attributed dollars equal booked revenue. A
    leftover 1e-16 would fail that check, so the floating-point residue is
    parked on the largest weight. Ties go to the earlier touch (the ``-i``
    in the key) so the same journey does not move a penny when the input
    order changes.
    """
    if not raw:
        raise ValueError("an opportunity with an empty touch list has no weights")
    total = sum(raw)
    if total <= 0:
        vals = [1.0 / len(raw)] * len(raw)
    else:
        vals = [v / total for v in raw]
    idx = max(range(len(vals)), key=lambda i: (vals[i], -i))
    vals[idx] += 1.0 - sum(vals)
    return vals


def _ordered(touches: list[Touch]) -> list[Touch]:
    # touch_id breaks same-timestamp ties. Without it, first and last touch
    # would depend on the order the extract happened to arrive in.
    return sorted(touches, key=lambda t: (t.occurred_at, t.touch_id))


def first_touch(n: int) -> list[float]:
    raw = [0.0] * n
    raw[0] = 1.0
    return _finalize(raw)


def last_touch(n: int) -> list[float]:
    raw = [0.0] * n
    raw[-1] = 1.0
    return _finalize(raw)


def linear(n: int) -> list[float]:
    return _finalize([1.0 / n] * n)


def u_shaped(n: int) -> list[float]:
    """40% first, 40% last, 20% shared by the middle. Two touches split 50/50."""
    if n == 1:
        return [1.0]
    if n == 2:
        return _finalize([0.5, 0.5])
    raw = [0.0] * n
    raw[0] = U_SHAPE_END
    raw[-1] = U_SHAPE_END
    middle = U_SHAPE_MIDDLE / (n - 2)
    for i in range(1, n - 1):
        raw[i] = middle
    return _finalize(raw)


def _lead_index(touches: list[Touch]) -> int:
    """Earliest engagement, or a stand-in when the journey has none.

    W-shape needs a middle milestone. If nobody downloaded, replied, or
    booked, using the middle touch keeps the 30% from collapsing onto the
    first click. Journeys of one or two touches have no middle, so the
    stand-in is the first touch and the weights combine.
    """
    for i, touch in enumerate(touches):
        if touch.touch_type in ENGAGEMENT_TOUCH_TYPES:
            return i
    n = len(touches)
    if n < 3:
        return 0
    return (n - 1) // 2


def w_shaped(touches: list[Touch]) -> list[float]:
    """30% first, 30% lead milestone, 30% last. The remaining 10% is shared.

    The lead milestone is the earliest engagement touch (content download,
    webinar attendance, email reply, demo request, or meeting). When two
    milestones are the same touch, that touch keeps both weights. If nothing
    sits outside the milestones, the 10% is folded back into them.
    """
    n = len(touches)
    if n == 1:
        return [1.0]
    key = [0.0] * n
    key[0] += W_SHAPE_KEY
    key[_lead_index(touches)] += W_SHAPE_KEY
    key[-1] += W_SHAPE_KEY
    middle = [i for i, weight in enumerate(key) if weight == 0.0]
    if middle:
        share = W_SHAPE_MIDDLE / len(middle)
        raw = [key[i] + (share if i in middle else 0.0) for i in range(n)]
    else:
        raw = key
    return _finalize(raw)


def time_decay(days_before_anchor: list[int], half_life_days: float) -> list[float]:
    """Exponential decay with a configurable half-life, in whole days.

    A touch on the anchor day has weight 1 before normalisation. A touch one
    half-life earlier has weight 1/2. Same-day touches share a raw weight and
    are separated only by the position models.
    """
    if half_life_days <= 0:
        raise ValueError("half_life_days must be positive")
    raw = [2.0 ** (-day / float(half_life_days)) for day in days_before_anchor]
    return _finalize(raw)


def assign_weights(
    touches: list[Touch],
    half_lives: tuple[int, ...] = HALF_LIFE_DAYS,
) -> dict[tuple[str, int | None], list[float]]:
    """Return ``(model_name, half_life_or_none) -> weights`` aligned to time order."""
    ordered = _ordered(touches)
    n = len(ordered)
    if n == 0:
        raise ValueError("an opportunity with an empty touch list has no weights")
    days = [t.days_before_anchor for t in ordered]
    out: dict[tuple[str, int | None], list[float]] = {
        ("first_touch", None): first_touch(n),
        ("last_touch", None): last_touch(n),
        ("linear", None): linear(n),
        ("u_shaped", None): u_shaped(n),
        ("w_shaped", None): w_shaped(ordered),
    }
    for half_life in half_lives:
        out[("time_decay", half_life)] = time_decay(days, half_life)
    return out


def default_time_decay(touches: list[Touch]) -> list[float]:
    ordered = _ordered(touches)
    return time_decay([t.days_before_anchor for t in ordered], DEFAULT_HALF_LIFE_DAYS)
