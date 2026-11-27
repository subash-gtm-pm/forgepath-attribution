"""Print the measured Forgepath results. Fails if reconciliation is off."""

from __future__ import annotations

import json
import sys

import duckdb

from forgepath.config import DATA_DIR, WAREHOUSE_PATH


def main() -> None:
    if not WAREHOUSE_PATH.exists():
        raise SystemExit(f"No warehouse at {WAREHOUSE_PATH}. Run make demo.")
    connection = duckdb.connect(str(WAREHOUSE_PATH), read_only=True)
    try:
        totals = (
            connection.execute(
                """
            select
                count(*) as opportunities,
                sum(amount) as pipeline,
                sum(revenue) as revenue,
                sum(case when stage = 'closed_won' then 1 else 0 end) as won_deals,
                sum(open_pipeline) as open_pipeline
            from marts.fct_opportunities
            """
            )
            .fetchdf()
            .iloc[0]
        )
        cost = float(
            connection.execute("select sum(cost) from marts.fct_channel_cost").fetchone()[0]
        )
        gaps = connection.execute(
            """
            select
                max(abs(revenue_gap)) as revenue_gap,
                max(abs(pipeline_gap)) as pipeline_gap,
                max(abs(won_opp_gap)) as won_opp_gap,
                max(abs(opp_gap)) as opp_gap
            from marts.fct_reconciliation
            """
        ).fetchone()
        quality = connection.execute("select * from marts.fct_data_quality").fetchdf().iloc[0]
        sourced = connection.execute(
            """
            select model_name, channel, attributed_revenue, revenue_share
            from marts.fct_model_comparison
            where scope_name = 'sourced' and lookback_days = 180
            """
        ).fetchdf()
    finally:
        connection.close()

    revenue = float(totals["revenue"])
    won = float(totals["won_deals"])
    roas = revenue / cost
    cac = cost / won
    acv = revenue / won
    payback = cac / (acv * 0.78 / 12)

    def share(model: str, channel: str) -> float:
        rows = sourced[(sourced["model_name"] == model) & (sourced["channel"] == channel)]
        return float(rows["revenue_share"].iloc[0]) if len(rows) else 0.0

    def dollars(model: str, channel: str) -> float:
        rows = sourced[(sourced["model_name"] == model) & (sourced["channel"] == channel)]
        return float(rows["attributed_revenue"].iloc[0]) if len(rows) else 0.0

    payload = {
        "synthetic": True,
        "company": "Lumenforge",
        "seed": 42,
        "closed_won_revenue": round(revenue, 2),
        "won_deals": int(won),
        "created_pipeline": round(float(totals["pipeline"]), 2),
        "open_pipeline": round(float(totals["open_pipeline"]), 2),
        "total_cost": round(cost, 2),
        "blended_roas": round(roas, 4),
        "blended_cac": round(cac, 2),
        "average_acv": round(acv, 2),
        "payback_months_at_78_percent_margin": round(payback, 2),
        "sourced_180": {
            "last_touch_direct_share": round(share("last_touch", "direct"), 4),
            "last_touch_direct_revenue": round(dollars("last_touch", "direct"), 2),
            "first_touch_paid_social_share": round(share("first_touch", "paid_social"), 4),
            "first_touch_paid_social_revenue": round(dollars("first_touch", "paid_social"), 2),
            "first_touch_paid_search_revenue": round(dollars("first_touch", "paid_search"), 2),
            "outbound_email_share_first_and_last": round(share("first_touch", "outbound_email"), 4),
            "unattributed_revenue": round(dollars("first_touch", "unattributed"), 2),
        },
        "unresolved_click_cost": round(float(quality["unresolved_click_cost"]), 2),
        "ad_clicks": int(quality["ad_clicks"]),
        "resolved_ad_clicks": int(quality["resolved_ad_clicks"]),
        "max_abs_revenue_gap": float(gaps[0]),
        "max_abs_pipeline_gap": float(gaps[1]),
        "max_abs_won_opp_gap": float(gaps[2]),
        "max_abs_opp_gap": float(gaps[3]),
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "results.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))
    if max(payload["max_abs_revenue_gap"], payload["max_abs_pipeline_gap"]) > 0.05:
        print("Reconciliation failed.", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
