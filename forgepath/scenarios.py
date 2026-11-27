"""Budget reallocation under a concave response curve.

The curve is anchored at the current operating point: ``revenue = k * spend ** alpha``
with ``k`` chosen so today's spend reproduces today's attributed revenue. Alpha
below 1 is diminishing returns. Moving a dollar toward a higher-ROAS channel
raises total revenue, but less than a linear ROAS extrapolation would claim.

This is a scenario tool, not a causal estimate.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Reallocation:
    channel: str
    spend: float
    revenue: float
    new_spend: float
    new_revenue: float

    @property
    def spend_delta(self) -> float:
        return self.new_spend - self.spend

    @property
    def revenue_delta(self) -> float:
        return self.new_revenue - self.revenue


def reallocate(
    channels: list[str],
    spend: list[float],
    revenue: list[float],
    multipliers: list[float],
    alpha: float,
) -> list[Reallocation]:
    """Rescale discretionary spend to the same total, then apply the curve.

    Channels with zero current spend stay at zero: the curve is not identified
    there. Multipliers are relative preferences (1 = leave it). After they are
    applied, active channels are rescaled so their spend still sums to today's
    discretionary total.
    """
    if alpha <= 0:
        raise ValueError("alpha must be positive")
    if not (len(channels) == len(spend) == len(revenue) == len(multipliers)):
        raise ValueError("channels, spend, revenue, and multipliers must align")

    base_spend = np.asarray(spend, dtype=float)
    base_revenue = np.asarray(revenue, dtype=float)
    prefs = np.asarray(multipliers, dtype=float)
    if np.any(base_spend < 0) or np.any(base_revenue < 0) or np.any(prefs < 0):
        raise ValueError("spend, revenue, and multipliers must be non-negative")

    active = base_spend > 0
    proposed = base_spend * prefs
    total = float(base_spend[active].sum())
    proposed_total = float(proposed[active].sum())
    new_spend = base_spend.copy()
    if total > 0 and proposed_total > 0:
        new_spend[active] = proposed[active] * (total / proposed_total)
    elif total > 0:
        new_spend[active] = base_spend[active]

    new_revenue = np.zeros_like(base_revenue)
    for i in range(len(channels)):
        if not active[i]:
            new_revenue[i] = base_revenue[i]
            continue
        k = base_revenue[i] / (base_spend[i] ** alpha)
        new_revenue[i] = k * (new_spend[i] ** alpha)

    return [
        Reallocation(
            channel=channels[i],
            spend=float(base_spend[i]),
            revenue=float(base_revenue[i]),
            new_spend=float(new_spend[i]),
            new_revenue=float(new_revenue[i]),
        )
        for i in range(len(channels))
    ]
