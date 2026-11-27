"""Forgepath: the CMO view of Lumenforge's synthetic pipeline.

Numbers come from the DuckDB marts. Nothing on this screen is a real customer.
"""

from __future__ import annotations

import os
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from forgepath.scenarios import reallocate
from forgepath.taxonomy import DISCRETIONARY_CHANNELS, MODEL_LABELS, SCOPE_LABELS

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = Path(os.environ.get("DUCKDB_PATH", ROOT / "data" / "warehouse.duckdb"))

PAPER = "#F3EFE6"
INK = "#1C1915"
COPPER = "#9A3412"
CARD = "#FFFDF8"
LINE = "#E4DCCB"
GREEN = "#1F6B4A"
MUTED = "#6B645C"

CHANNEL_ORDER = [
    "paid_search",
    "paid_social",
    "organic_search",
    "content",
    "webinar",
    "outbound_email",
    "sdr",
    "direct",
    "partner",
    "unattributed",
]

CHANNEL_LABELS = {
    "paid_search": "Paid search",
    "paid_social": "Paid social",
    "organic_search": "Organic search",
    "content": "Content",
    "webinar": "Webinar",
    "outbound_email": "Outbound email",
    "sdr": "SDR",
    "direct": "Direct",
    "partner": "Partner",
    "unattributed": "Unattributed",
}


def money(value: float | None) -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"${value:,.0f}"


def pct(value: float | None) -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{value:.0%}"


def channel_label(name: str) -> str:
    return CHANNEL_LABELS.get(name, name.replace("_", " "))


@st.cache_data(show_spinner=False)
def load(warehouse: str) -> dict[str, pd.DataFrame]:
    connection = duckdb.connect(warehouse, read_only=True)
    try:
        names = [
            "fct_opportunities",
            "fct_model_comparison",
            "fct_unit_economics",
            "fct_campaign_attribution",
            "fct_sensitivity",
            "fct_reconciliation",
            "fct_data_quality",
            "fct_archetype_attribution",
            "fct_journey_paths",
            "fct_webinar_funnel",
            "fct_channel_cost",
        ]
        frames = {
            name: connection.execute(f"select * from marts.{name}").fetchdf() for name in names
        }
        frames["ad_spend"] = connection.execute(
            """
            select campaign_id, campaign_name, channel, sum(spend) as media_spend
            from staging.stg_ad_spend_daily
            group by 1, 2, 3
            """
        ).fetchdf()
    finally:
        connection.close()
    return frames


def slice_model(
    frame: pd.DataFrame, model: str, scope: str, lookback: int, half_life: int
) -> pd.DataFrame:
    part = frame[(frame["scope_name"] == scope) & (frame["lookback_days"] == lookback)].copy()
    if model == "time_decay":
        part = part[(part["model_name"] == "time_decay") & (part["half_life_days"] == half_life)]
    else:
        part = part[(part["model_name"] == model) & (part["half_life_days"].isna())]
    return part


def headline(comparison: pd.DataFrame, scope: str, lookback: int) -> str:
    view = comparison[
        (comparison["scope_name"] == scope) & (comparison["lookback_days"] == lookback)
    ]

    def share(model: str, channel: str) -> float:
        rows = view[(view["model_name"] == model) & (view["channel"] == channel)]
        if rows.empty:
            return 0.0
        return float(rows["revenue_share"].iloc[0])

    sentences = []
    direct_last = share("last_touch", "direct")
    social_first = share("first_touch", "paid_social")
    social_last = share("last_touch", "paid_social")
    email_first = share("first_touch", "outbound_email")
    email_last = share("last_touch", "outbound_email")
    scope_label = "sourced" if scope == "sourced" else "influenced"
    if direct_last >= 0.4:
        sentences.append(
            f"Last-touch gives direct {direct_last:.0%} of {scope_label} revenue "
            f"at a {lookback}-day lookback."
        )
    if social_first - social_last >= 0.1:
        sentences.append(
            f"First-touch still gives paid social {social_first:.0%}. "
            f"Last-touch gives it {social_last:.0%}."
        )
    if email_first > 0.05 and abs(email_first - email_last) < 0.03:
        sentences.append(
            f"Outbound email is {email_first:.0%} on both, so those two models agree on it."
        )
    if not sentences:
        gap = (
            view[view["model_name"].isin(["first_touch", "last_touch"])]
            .pivot_table(
                index="channel", columns="model_name", values="revenue_share", aggfunc="sum"
            )
            .fillna(0)
        )
        if {"first_touch", "last_touch"} <= set(gap.columns):
            gap["delta"] = gap["first_touch"] - gap["last_touch"]
            channel = gap["delta"].abs().idxmax()
            sentences.append(
                f"The widest first-versus-last gap is {channel_label(channel)} "
                f"({gap.loc[channel, 'delta']:+.0%} of revenue)."
            )
    return " ".join(sentences)


def lookback_note(sensitivity: pd.DataFrame, scope: str) -> str | None:
    part = sensitivity[
        (sensitivity["model_name"] == "first_touch")
        & (sensitivity["scope_name"] == scope)
        & (sensitivity["channel"] == "partner")
    ]
    by_window = {int(row.lookback_days): float(row.attributed_revenue) for row in part.itertuples()}
    short = by_window.get(90, 0.0)
    long = by_window.get(180, 0.0)
    if long - short >= 50_000:
        return (
            f"Partner revenue on first-touch is {money(short)} inside 90 days and "
            f"{money(long)} inside 180. The shorter window files that money as direct."
        )
    return None


def chart_layout(fig: go.Figure, height: int = 420) -> go.Figure:
    fig.update_layout(
        height=height,
        paper_bgcolor=PAPER,
        plot_bgcolor=PAPER,
        font={"family": "Georgia, serif", "color": INK, "size": 13},
        margin={"l": 10, "r": 10, "t": 30, "b": 10},
        legend={"orientation": "h", "y": -0.2},
        colorway=[COPPER, INK, GREEN, "#A16207", "#44403C", "#0F766E", "#7C2D12", "#57534E"],
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=LINE, zeroline=False)
    return fig


def main() -> None:
    st.set_page_config(page_title="Forgepath", layout="wide", initial_sidebar_state="expanded")
    st.markdown(
        f"""
        <style>
          .stApp {{ background: {PAPER}; color: {INK}; }}
          h1, h2, h3 {{ font-family: Georgia, 'Iowan Old Style', serif; letter-spacing: -0.02em; }}
          div[data-testid="stMetric"] {{
            background: {CARD};
            border: 1px solid {LINE};
            padding: 0.6rem 0.8rem;
          }}
          @media (max-width: 900px) {{
            section.main div[data-testid="stHorizontalBlock"] {{
              flex-wrap: wrap;
            }}
            section.main div[data-testid="column"] {{
              width: 100% !important;
              flex: 1 1 100% !important;
              min-width: 100% !important;
            }}
          }}
          .banner {{
            background: {INK};
            color: {PAPER};
            padding: 0.55rem 0.8rem;
            font-family: ui-sans-serif, system-ui, sans-serif;
            font-size: 0.82rem;
            letter-spacing: 0.04em;
            text-transform: uppercase;
          }}
          .note {{
            background: {CARD};
            border-left: 3px solid {COPPER};
            padding: 0.8rem 1rem;
            margin: 0.4rem 0 1rem;
          }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="banner">Synthetic data · Lumenforge is fictional · not a customer extract</div>',
        unsafe_allow_html=True,
    )
    st.title("Forgepath")
    st.caption(
        "Which programs actually touch closed-won revenue, once you stop trusting last-touch."
    )

    if not WAREHOUSE.exists():
        st.error(
            "The warehouse is not built yet. From the repo root run `make demo`, then reload. "
            "Demo data is generated offline. No API key is required."
        )
        st.stop()

    data = load(str(WAREHOUSE))
    opportunities = data["fct_opportunities"]
    comparison = data["fct_model_comparison"]
    economics = data["fct_unit_economics"]
    quality = data["fct_data_quality"].iloc[0]
    reconciliation = data["fct_reconciliation"]

    with st.sidebar:
        st.header("View")
        scope = st.radio(
            "Question",
            ["sourced", "influenced"],
            format_func=lambda key: SCOPE_LABELS[key],
        )
        model = st.selectbox(
            "Model",
            list(MODEL_LABELS),
            index=0,
            format_func=lambda key: MODEL_LABELS[key],
        )
        lookback = st.selectbox(
            "Lookback", [90, 180, 365], index=1, format_func=lambda days: f"{days} days"
        )
        half_life = st.select_slider("Time-decay half-life (days)", options=[7, 14, 30], value=14)
        margin = st.slider("Gross margin for payback", 0.50, 0.90, 0.78, 0.01)
        st.caption(
            "Sourced uses touches before the opportunity was created. "
            "Influenced keeps touches through close. Half-life only changes time decay."
        )

    selected = slice_model(economics, model, scope, int(lookback), int(half_life))
    if selected.empty:
        st.warning("This model has no rows for that window. Rebuild with `make demo`.")
        st.stop()

    total_revenue = float(
        opportunities.loc[opportunities["stage"] == "closed_won", "revenue"].sum()
    )
    total_pipeline = float(opportunities["amount"].sum())
    open_pipeline = float(opportunities["open_pipeline"].sum())
    won = int((opportunities["stage"] == "closed_won").sum())
    total_cost = float(data["fct_channel_cost"]["cost"].sum())
    credited = float(selected["attributed_revenue"].sum())
    # Unattributed sits on the comparison mart, not on unit economics.
    unattributed = comparison[
        (comparison["model_name"] == model)
        & (comparison["scope_name"] == scope)
        & (comparison["lookback_days"] == lookback)
        & (comparison["channel"] == "unattributed")
    ]
    if model == "time_decay":
        unattributed = comparison[
            (comparison["model_name"] == "time_decay")
            & (comparison["scope_name"] == scope)
            & (comparison["lookback_days"] == lookback)
            & (comparison["channel"] == "unattributed")
        ]
    # fct_model_comparison keeps only the default half-life, so time decay's
    # unattributed bucket is the 14-day one. Other half-lives share the same deals.
    unattributed_revenue = (
        float(unattributed["attributed_revenue"].sum()) if len(unattributed) else 0.0
    )
    reconciled_revenue = credited + unattributed_revenue
    blended_roas = total_revenue / total_cost
    blended_cac = total_cost / won

    left, mid, right, far = st.columns(4)
    left.metric("Closed-won revenue", money(total_revenue), f"{won} deals")
    mid.metric("Created pipeline", money(total_pipeline), f"Open {money(open_pipeline)}")
    right.metric("Fully loaded cost", money(total_cost), f"ROAS {blended_roas:.2f}x")
    far.metric("Blended CAC", money(blended_cac), "cost / won deals")

    st.markdown(
        f'<div class="note">{headline(comparison, scope, int(lookback))}</div>',
        unsafe_allow_html=True,
    )
    note = lookback_note(data["fct_sensitivity"], scope)
    if note:
        st.caption(note)

    gap_rows = reconciliation[
        (reconciliation["model_name"] == ("time_decay" if model == "time_decay" else model))
        & (reconciliation["scope_name"] == scope)
        & (reconciliation["lookback_days"] == lookback)
    ]
    if model != "time_decay":
        gap_rows = gap_rows[gap_rows["half_life_days"].isna()]
    else:
        gap_rows = gap_rows[gap_rows["half_life_days"] == half_life]
    if gap_rows.empty and model == "time_decay":
        gap_rows = reconciliation[
            (reconciliation["model_name"] == "time_decay")
            & (reconciliation["scope_name"] == scope)
            & (reconciliation["lookback_days"] == lookback)
            & (reconciliation["half_life_days"] == half_life)
        ]
    revenue_gap = (
        float(gap_rows["revenue_gap"].iloc[0])
        if len(gap_rows)
        else reconciled_revenue - total_revenue
    )
    if abs(revenue_gap) <= 0.05:
        st.success(
            f"Reconciled. {MODEL_LABELS[model]} accounts for {money(total_revenue)} of closed-won revenue, "
            f"including {money(unattributed_revenue)} with no in-window touch."
        )
    else:
        st.error(
            f"Reconciliation gap of {money(revenue_gap)}. Do not use this slice for a budget decision."
        )

    ordered = selected.copy()
    ordered["label"] = ordered["channel"].map(channel_label)
    ordered["sort"] = ordered["channel"].map({name: i for i, name in enumerate(CHANNEL_ORDER)})
    ordered = ordered.sort_values("sort")
    st.subheader(f"{MODEL_LABELS[model]} revenue")
    figure = go.Figure(
        go.Bar(
            x=ordered["label"],
            y=ordered["attributed_revenue"],
            marker_color=COPPER,
            hovertemplate="%{x}<br>%{y:$,.0f}<extra></extra>",
        )
    )
    chart_layout(figure, 380)
    st.plotly_chart(figure, width="stretch")
    st.subheader("Unit economics")
    display = ordered[
        [
            "label",
            "cost",
            "attributed_revenue",
            "attributed_won_opps",
            "roas",
            "cac",
            "cost_per_opportunity",
            "payback_months",
        ]
    ].copy()
    acv = display["attributed_revenue"] / display["attributed_won_opps"].replace(0, pd.NA)
    display["payback_months"] = display["cac"] / (acv * margin / 12)
    display.columns = [
        "Channel",
        "Cost",
        "Revenue",
        "Won deals",
        "ROAS",
        "CAC",
        "Cost / opp",
        "Payback (mo)",
    ]
    st.dataframe(
        display,
        hide_index=True,
        width="stretch",
        column_config={
            "Cost": st.column_config.NumberColumn(format="$%.0f"),
            "Revenue": st.column_config.NumberColumn(format="$%.0f"),
            "Won deals": st.column_config.NumberColumn(format="%.1f"),
            "ROAS": st.column_config.NumberColumn(format="%.2f"),
            "CAC": st.column_config.NumberColumn(format="$%.0f"),
            "Cost / opp": st.column_config.NumberColumn(format="$%.0f"),
            "Payback (mo)": st.column_config.NumberColumn(format="%.1f"),
        },
    )
    st.caption("Payback uses the margin in the sidebar. Channels with no cost have no CAC.")

    st.subheader("Same dollars, eight answers")
    heat = comparison[
        (comparison["scope_name"] == scope) & (comparison["lookback_days"] == lookback)
    ].copy()
    heat = heat[heat["channel"] != "unattributed"]
    heat["model"] = heat["model_name"].map(MODEL_LABELS)
    heat["label"] = heat["channel"].map(channel_label)
    pivot = heat.pivot_table(
        index="label", columns="model", values="revenue_share", aggfunc="sum"
    ).fillna(0)
    column_order = [
        MODEL_LABELS[name] for name in MODEL_LABELS if MODEL_LABELS[name] in pivot.columns
    ]
    row_order = [
        channel_label(name) for name in CHANNEL_ORDER if channel_label(name) in pivot.index
    ]
    pivot = pivot.reindex(index=row_order, columns=column_order)
    heatmap = go.Figure(
        go.Heatmap(
            z=pivot.values,
            x=list(pivot.columns),
            y=list(pivot.index),
            colorscale=[[0, PAPER], [0.5, "#FDBA74"], [1, COPPER]],
            hovertemplate="%{y} · %{x}<br>%{z:.0%} of revenue<extra></extra>",
            colorbar={"tickformat": ".0%"},
        )
    )
    chart_layout(heatmap, 460)
    st.plotly_chart(heatmap, width="stretch")
    st.caption("Share of closed-won revenue. Time decay in this grid uses a 14-day half-life.")

    st.subheader("Budget reallocation")
    st.markdown(
        "Move discretionary program dollars without changing the total. "
        "The curve is `revenue = k × spend ^ alpha`, anchored so today's spend reproduces today's attributed revenue. "
        "Alpha below 1 is diminishing returns. SDR headcount stays put. "
        "This is a scenario, not a causal estimate, and the company is fictional."
    )
    alpha = st.slider("Response exponent", 0.40, 1.00, 0.65, 0.05)
    pool = selected[
        selected["channel"].isin(DISCRETIONARY_CHANNELS) & (selected["cost"] > 0)
    ].copy()
    if pool.empty:
        st.info("This model assigns no discretionary spend to reallocate.")
    else:
        multipliers = []
        slider_cols = st.columns(len(pool))
        for column, row in zip(slider_cols, pool.itertuples(), strict=False):
            with column:
                multipliers.append(
                    st.slider(
                        channel_label(row.channel),
                        0.0,
                        2.0,
                        1.0,
                        0.1,
                        key=f"mult-{scope}-{model}-{lookback}-{row.channel}",
                    )
                )
        result = reallocate(
            pool["channel"].tolist(),
            pool["cost"].astype(float).tolist(),
            pool["attributed_revenue"].astype(float).tolist(),
            multipliers,
            alpha,
        )
        scenario = pd.DataFrame(
            {
                "Channel": [channel_label(row.channel) for row in result],
                "Spend now": [row.spend for row in result],
                "Spend scenario": [row.new_spend for row in result],
                "Revenue now": [row.revenue for row in result],
                "Revenue scenario": [row.new_revenue for row in result],
            }
        )
        delta = scenario["Revenue scenario"].sum() - scenario["Revenue now"].sum()
        st.metric("Scenario revenue change", money(delta), "discretionary channels only")
        before_after = go.Figure()
        before_after.add_bar(
            name="Now", x=scenario["Channel"], y=scenario["Revenue now"], marker_color=INK
        )
        before_after.add_bar(
            name="Scenario",
            x=scenario["Channel"],
            y=scenario["Revenue scenario"],
            marker_color=COPPER,
        )
        before_after.update_layout(barmode="group")
        chart_layout(before_after, 360)
        st.plotly_chart(before_after, width="stretch")
        st.dataframe(
            scenario,
            hide_index=True,
            width="stretch",
            column_config={
                "Spend now": st.column_config.NumberColumn(format="$%.0f"),
                "Spend scenario": st.column_config.NumberColumn(format="$%.0f"),
                "Revenue now": st.column_config.NumberColumn(format="$%.0f"),
                "Revenue scenario": st.column_config.NumberColumn(format="$%.0f"),
            },
        )

    st.subheader("Campaigns")
    campaign_model = model if model not in {"markov", "shapley"} else "u_shaped"
    if campaign_model != model:
        st.info(
            "Markov and Shapley stop at the channel. The campaign table is U-shaped, "
            "the position model that still gives the middle of the journey a share."
        )
    campaigns = data["fct_campaign_attribution"]
    camp = slice_model(campaigns, campaign_model, scope, int(lookback), int(half_life))
    spend = data["ad_spend"].rename(columns={"media_spend": "invoice"})
    merged = spend.merge(
        camp.groupby(["campaign_id"], as_index=False)["attributed_revenue"].sum(),
        on="campaign_id",
        how="left",
    )
    merged["attributed_revenue"] = merged["attributed_revenue"].fillna(0)
    merged["roas"] = merged["attributed_revenue"] / merged["invoice"]
    merged = merged.sort_values("invoice", ascending=False)
    merged["Channel"] = merged["channel"].map(channel_label)
    st.dataframe(
        merged[["campaign_name", "Channel", "invoice", "attributed_revenue", "roas"]].rename(
            columns={
                "campaign_name": "Campaign",
                "invoice": "Media spend",
                "attributed_revenue": "Attributed revenue",
                "roas": "ROAS",
            }
        ),
        hide_index=True,
        width="stretch",
        column_config={
            "Media spend": st.column_config.NumberColumn(format="$%.0f"),
            "Attributed revenue": st.column_config.NumberColumn(format="$%.0f"),
            "ROAS": st.column_config.NumberColumn(format="%.2f"),
        },
    )
    st.caption(
        "A campaign with spend and no attributed revenue never showed up on a resolved account. "
        "Thought-leadership and competitor search are in the invoice for that reason."
    )

    st.subheader("Lookback")
    trend = data["fct_sensitivity"]
    trend = trend[(trend["model_name"] == model) & (trend["scope_name"] == scope)]
    if model == "time_decay":
        trend = comparison[
            (comparison["model_name"] == "time_decay") & (comparison["scope_name"] == scope)
        ]
    lines = go.Figure()
    for channel in CHANNEL_ORDER:
        series = trend[trend["channel"] == channel].sort_values("lookback_days")
        if series.empty or series["attributed_revenue"].sum() == 0:
            continue
        lines.add_scatter(
            x=series["lookback_days"],
            y=series["attributed_revenue"],
            mode="lines+markers",
            name=channel_label(channel),
        )
    chart_layout(lines, 380)
    st.plotly_chart(lines, width="stretch")

    st.subheader("Why the scripted journeys disagree")
    st.caption(
        "Archetype is a simulator label, not a CRM field. It exists so you can see which story each model tells."
    )
    archetype = data["fct_archetype_attribution"]
    arch = archetype[
        (archetype["scope_name"] == scope)
        & (archetype["lookback_days"] == lookback)
        & (archetype["model_name"] == model)
        & (archetype["attributed_revenue"] > 1)
    ]
    if model == "time_decay":
        arch = arch[arch["half_life_days"] == 14]
    if arch.empty:
        st.write(
            "No archetype split for this model. Position-based models carry the scenario label."
        )
    else:
        arch = arch.copy()
        arch["Channel"] = arch["channel"].map(channel_label)
        arch_pivot = arch.pivot_table(
            index="simulation_archetype",
            columns="Channel",
            values="attributed_revenue",
            aggfunc="sum",
        ).fillna(0)
        st.dataframe(
            arch_pivot,
            width="stretch",
            column_config={
                col: st.column_config.NumberColumn(format="$%.0f") for col in arch_pivot.columns
            },
        )

    paths = data["fct_journey_paths"]
    paths = paths[(paths["scope_name"] == scope) & (paths["lookback_days"] == lookback)]
    if not paths.empty:
        st.subheader("One journey per scenario")
        sample = (
            paths.sort_values("opportunity_id")
            .groupby("simulation_archetype", as_index=False)
            .first()
        )
        st.dataframe(
            sample[["simulation_archetype", "stage", "amount", "path"]].rename(
                columns={
                    "simulation_archetype": "Scenario",
                    "stage": "Stage",
                    "amount": "Amount",
                    "path": "Channel path",
                }
            ),
            hide_index=True,
            width="stretch",
            column_config={"Amount": st.column_config.NumberColumn(format="$%.0f")},
        )

    st.subheader("Can you trust the stitch?")
    clicks = int(quality["ad_clicks"])
    resolved = int(quality["resolved_ad_clicks"])
    unresolved_cost = float(quality["unresolved_click_cost"])
    click_cost = float(quality["click_cost"])
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Ad clicks", f"{clicks:,}")
    q2.metric("Clicks stitched to an account", f"{resolved:,}", f"{resolved / clicks:.1%}")
    q3.metric(
        "Unresolved click cost",
        money(unresolved_cost),
        f"{unresolved_cost / click_cost:.1%} of media",
    )
    q4.metric(
        "Sourced opps with no touch",
        f"{int(quality['sourced_opps_without_a_touch'])}",
        "180-day window",
    )
    st.caption(
        "Anonymous clicks stay in the cost and out of the journey graph. "
        "That is why a channel can look efficient on first-touch and still carry a large unresolved invoice. "
        f"Freemail contacts: {int(quality['freemail_contacts'])}. Identity links: {int(quality['identity_links']):,}."
    )
    st.dataframe(data["fct_webinar_funnel"], hide_index=True, width="stretch")


if __name__ == "__main__":
    main()
