"""Score account journeys with Markov removal and Shapley.

Input is one row per account, scope, and lookback. Dollar pools do not depend
on the window; the path does. Revenue and pipeline are scored as two outcomes
because the channels that open pipeline are not always the channels on deals
that close.

Every outcome reconciles: channel dollars plus the unattributed bucket equal
the company total.
"""

from __future__ import annotations

import math

import pandas as pd

from forgepath.markov import parse_path, removal_effects, removal_shares
from forgepath.shapley import shapley_shares_by_set

OUTPUT_COLUMNS = [
    "model_name",
    "scope_name",
    "lookback_days",
    "outcome",
    "channel",
    "credit_share",
    "attributed_amount",
    "attributed_units",
    "baseline_conversion_rate",
    "removal_effect",
]


def _lock(amounts: dict[str, float], total: float) -> dict[str, float]:
    """Scale channel dollars so they sum to ``total`` exactly.

    The shares are probabilities. Multiplying them by money leaves a
    fraction of a cent. That cent is added to the largest channel so the
    reconciliation test can use a five-cent tolerance instead of a fuzzy one.
    """
    if not amounts:
        return {}
    current = sum(amounts.values())
    if current <= 0 or total <= 0:
        return {key: 0.0 for key in amounts}
    scaled = {key: value / current * total for key, value in amounts.items()}
    top = max(scaled, key=lambda key: (scaled[key], key))
    scaled[top] += total - sum(scaled.values())
    return scaled


def _entities(frame: pd.DataFrame) -> list[dict]:
    entities = []
    for row in frame.itertuples(index=False):
        channels = parse_path(row.path)
        entities.append(
            {
                "channels": channels,
                "channel_set": frozenset(channels),
                "revenue": float(row.revenue or 0),
                "pipeline": float(row.pipeline or 0),
                "won_opps": float(row.won_opps or 0),
                "opp_count": float(row.opp_count or 0),
            }
        )
    return entities


def _outcome_spec(outcome: str) -> tuple[str, str]:
    if outcome == "revenue":
        return "revenue", "won_opps"
    if outcome == "pipeline":
        return "pipeline", "opp_count"
    raise ValueError(f"unknown outcome {outcome}")


def _converted(entity: dict, outcome: str) -> bool:
    amount_key, _ = _outcome_spec(outcome)
    return entity[amount_key] > 0


def _allocate_markov(entities: list[dict], outcome: str) -> list[dict]:
    amount_key, unit_key = _outcome_spec(outcome)
    sequences = [(e["channels"], _converted(e, outcome)) for e in entities]
    shares, baseline = removal_shares(sequences)
    effects, _ = removal_effects(sequences)
    grand = sum(e[amount_key] for e in entities)
    grand_units = sum(e[unit_key] for e in entities)
    attributed = [e for e in entities if e["channels"] and e[amount_key] > 0]
    pool = sum(e[amount_key] for e in attributed)
    pool_units = sum(e[unit_key] for e in attributed)

    if not shares or pool <= 0:
        return _unattributed_only(outcome, grand, grand_units, baseline)

    raw_amounts = {channel: share * pool for channel, share in shares.items()}
    raw_units = {channel: share * pool_units for channel, share in shares.items()}
    amounts = _lock(raw_amounts, pool)
    units = _lock(raw_units, pool_units)
    rows = []
    for channel, amount in amounts.items():
        rows.append(
            {
                "channel": channel,
                "attributed_amount": amount,
                "attributed_units": units.get(channel, 0.0),
                "baseline_conversion_rate": baseline,
                "removal_effect": effects.get(channel),
            }
        )
    rows.append(
        {
            "channel": "unattributed",
            "attributed_amount": grand - sum(amounts.values()),
            "attributed_units": grand_units - sum(units.values()),
            "baseline_conversion_rate": baseline,
            "removal_effect": None,
        }
    )
    return rows


def _allocate_shapley(entities: list[dict], outcome: str) -> list[dict]:
    amount_key, unit_key = _outcome_spec(outcome)
    records = [(e["channel_set"], _converted(e, outcome)) for e in entities]
    share_map = shapley_shares_by_set(records)
    # Baseline is the empty-coalition conversion rate, for the dashboard.
    converted = sum(1 for _, flag in records if flag)
    baseline = (converted / len(records)) if records else 0.0
    grand = sum(e[amount_key] for e in entities)
    grand_units = sum(e[unit_key] for e in entities)

    amounts: dict[str, float] = {}
    units: dict[str, float] = {}
    pool = 0.0
    pool_units = 0.0
    for entity in entities:
        if not entity["channels"] or entity[amount_key] <= 0:
            continue
        shares = share_map.get(entity["channel_set"])
        if not shares:
            continue
        pool += entity[amount_key]
        pool_units += entity[unit_key]
        for channel, share in shares.items():
            amounts[channel] = amounts.get(channel, 0.0) + share * entity[amount_key]
            units[channel] = units.get(channel, 0.0) + share * entity[unit_key]

    if pool <= 0 or not amounts:
        return _unattributed_only(outcome, grand, grand_units, baseline)

    amounts = _lock(amounts, pool)
    units = _lock(units, pool_units)
    rows = [
        {
            "channel": channel,
            "attributed_amount": amount,
            "attributed_units": units.get(channel, 0.0),
            "baseline_conversion_rate": baseline,
            "removal_effect": None,
        }
        for channel, amount in amounts.items()
    ]
    rows.append(
        {
            "channel": "unattributed",
            "attributed_amount": grand - sum(amounts.values()),
            "attributed_units": grand_units - sum(units.values()),
            "baseline_conversion_rate": baseline,
            "removal_effect": None,
        }
    )
    return rows


def _unattributed_only(
    outcome: str,
    grand: float,
    grand_units: float,
    baseline: float,
) -> list[dict]:
    del outcome
    return [
        {
            "channel": "unattributed",
            "attributed_amount": grand,
            "attributed_units": grand_units,
            "baseline_conversion_rate": baseline,
            "removal_effect": None,
        }
    ]


def score_journeys(frame: pd.DataFrame) -> pd.DataFrame:
    """Score every scope and lookback present in ``frame``."""
    required = {
        "entity_id",
        "scope_name",
        "lookback_days",
        "path",
        "revenue",
        "pipeline",
        "won_opps",
        "opp_count",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"journey frame is missing columns: {sorted(missing)}")

    rows: list[dict] = []
    if frame.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    grouped = frame.groupby(["scope_name", "lookback_days"], sort=False, dropna=False)
    for (scope_name, lookback_days), group in grouped:
        entities = _entities(group)
        for model_name, allocator in (
            ("markov", _allocate_markov),
            ("shapley", _allocate_shapley),
        ):
            for outcome in ("revenue", "pipeline"):
                allocated = allocator(entities, outcome)
                grand = sum(item["attributed_amount"] for item in allocated)
                for item in allocated:
                    share = 0.0 if grand <= 0 else item["attributed_amount"] / grand
                    if item["channel"] == "unattributed" and math.isclose(
                        item["attributed_amount"], 0
                    ):
                        share = 0.0
                    rows.append(
                        {
                            "model_name": model_name,
                            "scope_name": scope_name,
                            "lookback_days": int(lookback_days),
                            "outcome": outcome,
                            "channel": item["channel"],
                            "credit_share": float(share),
                            "attributed_amount": float(item["attributed_amount"]),
                            "attributed_units": float(item["attributed_units"]),
                            "baseline_conversion_rate": item["baseline_conversion_rate"],
                            "removal_effect": item["removal_effect"],
                        }
                    )
    return pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
