"""Shapley efficiency, symmetry, and the fallback when marginals vanish."""

import pandas as pd
from forgepath.score import score_journeys
from forgepath.shapley import make_rate, shapley_for_set


def _frame(rows: list[dict]) -> pd.DataFrame:
    for row in rows:
        row.setdefault("scope_name", "sourced")
        row.setdefault("lookback_days", 180)
        row.setdefault("pipeline", row.get("revenue", 0))
        row.setdefault("won_opps", 1 if row.get("revenue", 0) > 0 else 0)
        row.setdefault("opp_count", 1 if row.get("pipeline", 0) > 0 else 0)
    return pd.DataFrame(rows)


def test_constant_rate_falls_back_to_an_even_split():
    shares = shapley_for_set(frozenset({"paid_search", "sdr"}), lambda _coalition: 0.2)
    assert abs(shares["paid_search"] - 0.5) < 1e-12
    assert abs(shares["sdr"] - 0.5) < 1e-12


def test_single_channel_set_takes_the_whole_account():
    shares = shapley_for_set(frozenset({"webinar"}), make_rate([]))
    assert shares == {"webinar": 1.0}


def test_stronger_channel_wins_the_mixed_journey():
    records = (
        [(frozenset({"A"}), True)] * 30
        + [(frozenset({"A"}), False)] * 10
        + [(frozenset({"B"}), True)] * 5
        + [(frozenset({"B"}), False)] * 40
        + [(frozenset({"A", "B"}), True)] * 10
        + [(frozenset({"A", "B"}), False)] * 10
    )
    shares = shapley_for_set(frozenset({"A", "B"}), make_rate(records))
    assert shares["A"] > shares["B"]
    assert abs(sum(shares.values()) - 1) < 1e-9


def test_symmetric_channels_receive_equal_revenue_and_reconcile():
    rows = []
    counter = 0

    def add(path: str, converted: bool, n: int) -> None:
        nonlocal counter
        for _ in range(n):
            counter += 1
            rows.append(
                {
                    "entity_id": f"acc_{counter}",
                    "path": path,
                    "revenue": 100.0 if converted else 0.0,
                }
            )

    add("a", True, 10)
    add("b", True, 10)
    add("a", False, 10)
    add("b", False, 10)
    add("a > b", True, 20)
    add("a > b", False, 20)
    scored = score_journeys(_frame(rows))
    revenue = scored[
        (scored["model_name"] == "shapley")
        & (scored["outcome"] == "revenue")
        & (scored["channel"] != "unattributed")
    ]
    by_channel = dict(zip(revenue["channel"], revenue["attributed_amount"], strict=True))
    assert abs(by_channel["a"] - by_channel["b"]) < 1e-6
    assert abs(sum(by_channel.values()) - 4000) < 1e-6


def test_empty_path_revenue_is_unattributed_and_total_reconciles():
    rows = [
        {
            "entity_id": "won",
            "path": "paid_search > sdr",
            "revenue": 80.0,
            "pipeline": 80.0,
            "won_opps": 1,
            "opp_count": 1,
        },
        {
            "entity_id": "dark",
            "path": "",
            "revenue": 20.0,
            "pipeline": 20.0,
            "won_opps": 1,
            "opp_count": 1,
        },
        {
            "entity_id": "quiet",
            "path": "content",
            "revenue": 0.0,
            "pipeline": 0.0,
            "won_opps": 0,
            "opp_count": 0,
        },
    ]
    scored = score_journeys(_frame(rows))
    for model in ("markov", "shapley"):
        part = scored[(scored["model_name"] == model) & (scored["outcome"] == "revenue")]
        assert abs(part["attributed_amount"].sum() - 100) < 1e-6
        dark = part.loc[part["channel"] == "unattributed", "attributed_amount"].sum()
        assert abs(dark - 20) < 1e-6
        assert abs(part["credit_share"].sum() - 1) < 1e-6
