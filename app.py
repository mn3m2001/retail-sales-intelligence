"""Retail Demand & Sales Intelligence — Interactive Streamlit Application."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "sales.db"
ARTIFACTS_DIR = BASE_DIR / "artifacts"

st.set_page_config(
    page_title="Retail Demand & Sales Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    .block-container {
        padding-top: 24px;
        padding-bottom: 32px;
    }
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.10);
        border-radius: 12px;
        padding: 16px 20px;
    }
    .kpi-label {
        font-size: 0.82rem;
        font-weight: 500;
        color: #78716C;
        margin-bottom: 4px;
    }
    .kpi-value {
        font-size: 1.65rem;
        font-weight: 600;
        color: #1C1917;
        font-variant-numeric: tabular-nums;
        line-height: 1.2;
    }
    .kpi-sub {
        font-size: 0.78rem;
        color: #57534E;
        margin-top: 4px;
    }
    .insight-box {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.10);
        border-left: 3px solid #1D4ED8;
        border-radius: 8px;
        padding: 12px 16px;
        color: #1C1917;
        font-size: 0.92rem;
        margin: 12px 0 20px 0;
    }
    .warn-box {
        background: #FFFFFF;
        border: 1px solid rgba(28, 25, 23, 0.10);
        border-left: 3px solid #B45309;
        border-radius: 8px;
        padding: 12px 16px;
        color: #57534E;
        font-size: 0.90rem;
        margin: 12px 0;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

MONTH_NAMES = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
}


@st.cache_data(show_spinner="Loading retail sales database...")
def load_sales_data() -> pd.DataFrame:
    with closing(sqlite3.connect(DB_PATH)) as con:
        df = pd.read_sql(
            """
            SELECT w.week_start AS date, s.store_id, st.state_id,
                   s.item_id, i.dept_id, i.cat_id,
                   s.units_sold, s.sell_price, s.revenue, w.event_days,
                   CASE st.state_id
                       WHEN 'CA' THEN w.snap_ca
                       WHEN 'TX' THEN w.snap_tx
                       ELSE w.snap_wi
                   END AS snap_days
            FROM sales s
            JOIN stores st ON st.store_id = s.store_id
            JOIN items i ON i.item_id = s.item_id
            JOIN weeks w ON w.wm_yr_wk = s.wm_yr_wk
            """,
            con,
            parse_dates=["date"],
        )
    df["month"] = df["date"].dt.month
    df["year"] = df["date"].dt.year
    return df


@st.cache_data
def load_artifacts_data() -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    metrics = json.loads((ARTIFACTS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    latest_state = pd.read_csv(ARTIFACTS_DIR / "latest_item_store_state.csv")
    with closing(sqlite3.connect(DB_PATH)) as con:
        calendar = pd.read_sql("SELECT week_start, event_days, snap_ca, snap_tx, snap_wi FROM weeks",
                               con, index_col="week_start")
    dates = (pd.to_datetime(latest_state["last_date"]) + pd.Timedelta(weeks=1)).dt.strftime("%Y-%m-%d")
    target = calendar.reindex(dates).reset_index(drop=True)
    latest_state["target_events"] = target["event_days"]
    latest_state["target_snap"] = [target.at[i, "snap_" + state.lower()]
                                   for i, state in enumerate(latest_state["state_id"])]
    weekly_eval = pd.read_csv(ARTIFACTS_DIR / "test_weekly_actual_vs_pred.csv", parse_dates=["date"])
    return metrics, latest_state, weekly_eval


@st.cache_resource
def load_model_bundle() -> dict:
    return joblib.load(ARTIFACTS_DIR / "gb_model.joblib")


def predict_single_row(bundle: dict, row_dict: dict) -> float:
    """Encode categorical IDs and return a non-negative unit prediction."""
    encoded = dict(row_dict)
    for col in bundle["id_cols"]:
        encoded[col] = bundle["id_codes"][col][str(row_dict[col])]
    X = pd.DataFrame([encoded])[bundle["feature_cols"]]
    pred = float(bundle["model"].predict(X)[0])
    return max(0.0, pred)


def render_kpi(label: str, value: str, sub: str = "") -> None:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    df = load_sales_data()
    metrics, latest_state, weekly_eval = load_artifacts_data()
    missing = latest_state[["next_lag52", "target_events", "target_snap"]].isna().any(axis=1)
    if missing.any():
        st.warning(f"{missing.sum()} forecasts unavailable: missing prior-year sales or target calendar.")
        latest_state = latest_state.loc[~missing]
    if latest_state.empty:
        st.stop()
    bundle = load_model_bundle()

    # Header
    st.title("Retail Demand & Sales Intelligence")
    st.caption(
        "Walmart M5 Top 105 Best-Selling Items | 10 Stores | 3 States (CA, TX, WI) | "
        "277 Full Weeks (Jan 2011 – May 2016)"
    )

    # Sidebar
    with st.sidebar:
        st.header("Dashboard Filters")
        states = sorted(df["state_id"].unique())
        sel_states = st.multiselect("State", states, default=states)

        avail_stores = sorted(df[df["state_id"].isin(sel_states)]["store_id"].unique())
        sel_stores = st.multiselect("Store", avail_stores, default=avail_stores)

        cats = sorted(df["cat_id"].unique())
        sel_cats = st.multiselect("Category", cats, default=cats)

        avail_depts = sorted(df[df["cat_id"].isin(sel_cats)]["dept_id"].unique())
        sel_depts = st.multiselect("Department", avail_depts, default=avail_depts)

        min_d = df["date"].min().date()
        max_d = df["date"].max().date()
        date_range = st.date_input("Date Range", value=(min_d, max_d), min_value=min_d, max_value=max_d)

        st.divider()
        st.markdown("**Project Snapshot**")
        st.write(
            "- **Database:** `sales.db` (SQLite, 4 tables)\n"
            "- **Best Model:** `HistGradientBoostingRegressor`\n"
            f"- **Test MAE:** `{metrics['metadata']['mae_improvement_pct']}%` lower than {metrics['metadata']['baseline']}"
        )

    start_d, end_d = (date_range if isinstance(date_range, tuple) and len(date_range) == 2 else (min_d, max_d))
    fdf = df[
        df["state_id"].isin(sel_states)
        & df["store_id"].isin(sel_stores)
        & df["cat_id"].isin(sel_cats)
        & df["dept_id"].isin(sel_depts)
        & (df["date"].dt.date >= start_d)
        & (df["date"].dt.date <= end_d)
    ]

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "Executive Dashboard",
            "Live Next-Week Forecast",
            "Price & Promotion Simulator",
            "Model Evaluation",
        ]
    )

    # ------------------------------------------------------------------
    # TAB 1: EXECUTIVE DASHBOARD
    # ------------------------------------------------------------------
    with tab1:
        if fdf.empty:
            st.warning("No records match the current sidebar filters. Please widen your selection.")
        else:
            total_rev = float(fdf["revenue"].sum())
            total_units = float(fdf["units_sold"].sum())
            priced_units = float(fdf.loc[fdf["sell_price"].notna(), "units_sold"].sum())
            avg_price = (total_rev / priced_units) if priced_units > 0 else 0.0
            avg_weekly_units = float(fdf["units_sold"].mean())
            active_pairs = int(fdf[["store_id", "item_id"]].drop_duplicates().shape[0])

            c1, c2, c3, c4, c5 = st.columns(5)
            with c1:
                render_kpi("Total Revenue", f"${total_rev / 1e6:,.2f}M", f"{fdf['date'].nunique()} weeks selected")
            with c2:
                render_kpi("Units Sold", f"{total_units / 1e6:,.2f}M", "Total unit volume")
            with c3:
                render_kpi("Avg Unit Price", f"${avg_price:,.2f}", "Weighted by priced units")
            with c4:
                render_kpi("Avg Units / Week", f"{avg_weekly_units:,.1f}", "Per item-store-week")
            with c5:
                render_kpi("Active Pairs", f"{active_pairs:,}", f"{fdf['item_id'].nunique()} items x {fdf['store_id'].nunique()} stores")

            top_cat = fdf.groupby("cat_id")["revenue"].sum().idxmax()
            top_store = fdf.groupby("store_id")["revenue"].sum().idxmax()
            peak_month_num = int(fdf.groupby("month")["units_sold"].mean().idxmax())
            st.markdown(
                f'<div class="insight-box"><b>Key Takeaway:</b> Under the current filters, '
                f'<b>{top_cat}</b> leads category revenue, <b>{top_store}</b> is the top-performing store, '
                f'and average weekly unit demand peaks in <b>{MONTH_NAMES[peak_month_num]}</b>.</div>',
                unsafe_allow_html=True,
            )

            col_a, col_b = st.columns((1.5, 1))
            with col_a:
                weekly_rev = fdf.groupby("date", as_index=False)["revenue"].sum()
                fig_rev = px.area(
                    weekly_rev,
                    x="date",
                    y="revenue",
                    title="Weekly Revenue Trend ($)",
                    labels={"date": "Week", "revenue": "Revenue ($)"},
                    color_discrete_sequence=["#2563EB"],
                )
                fig_rev.update_layout(margin=dict(l=10, r=10, t=45, b=10), height=340)
                st.plotly_chart(fig_rev, width="stretch")

            with col_b:
                monthly_pat = fdf.groupby("month", as_index=False)["units_sold"].mean()
                monthly_pat["month_name"] = monthly_pat["month"].map(MONTH_NAMES)
                fig_mon = px.bar(
                    monthly_pat,
                    x="month_name",
                    y="units_sold",
                    title="Monthly Seasonality (Avg Units / Item-Store-Week)",
                    labels={"month_name": "Month", "units_sold": "Avg Units"},
                    color_discrete_sequence=["#0EA5E9"],
                )
                fig_mon.update_layout(margin=dict(l=10, r=10, t=45, b=10), height=340)
                st.plotly_chart(fig_mon, width="stretch")

            col_c, col_d = st.columns((1, 1.5))
            with col_c:
                cat_rev = fdf.groupby("cat_id", as_index=False)["revenue"].sum()
                fig_cat = px.pie(
                    cat_rev,
                    names="cat_id",
                    values="revenue",
                    hole=0.52,
                    title="Revenue Share by Category",
                    color_discrete_sequence=["#2563EB", "#10B981", "#F59E0B"],
                )
                fig_cat.update_layout(margin=dict(l=10, r=10, t=45, b=10), height=340)
                st.plotly_chart(fig_cat, width="stretch")

            with col_d:
                store_rev = (
                    fdf.groupby(["store_id", "state_id"], as_index=False)["revenue"]
                    .sum()
                    .sort_values("revenue", ascending=False)
                )
                fig_store = px.bar(
                    store_rev,
                    x="store_id",
                    y="revenue",
                    color="state_id",
                    title="Revenue by Store & State ($)",
                    labels={"store_id": "Store", "revenue": "Revenue ($)", "state_id": "State"},
                )
                fig_store.update_layout(margin=dict(l=10, r=10, t=45, b=10), height=340)
                st.plotly_chart(fig_store, width="stretch")

            col_e, col_f = st.columns(2)
            item_rev = fdf.groupby("item_id", as_index=False)["revenue"].sum()
            with col_e:
                top10 = item_rev.sort_values("revenue", ascending=False).head(10).sort_values("revenue")
                fig_top = px.bar(
                    top10,
                    x="revenue",
                    y="item_id",
                    orientation="h",
                    title="Top 10 Items by Revenue ($)",
                    labels={"revenue": "Revenue ($)", "item_id": "Item ID"},
                    color_discrete_sequence=["#16A34A"],
                )
                fig_top.update_layout(margin=dict(l=10, r=10, t=45, b=10), height=340)
                st.plotly_chart(fig_top, width="stretch")

            with col_f:
                bot10 = item_rev.sort_values("revenue", ascending=True).head(10).sort_values("revenue", ascending=False)
                fig_bot = px.bar(
                    bot10,
                    x="revenue",
                    y="item_id",
                    orientation="h",
                    title="Bottom 10 Items by Revenue ($)",
                    labels={"revenue": "Revenue ($)", "item_id": "Item ID"},
                    color_discrete_sequence=["#EF4444"],
                )
                fig_bot.update_layout(margin=dict(l=10, r=10, t=45, b=10), height=340)
                st.plotly_chart(fig_bot, width="stretch")

    # ------------------------------------------------------------------
    # TAB 2: LIVE NEXT-WEEK FORECAST
    # ------------------------------------------------------------------
    with tab2:
        st.subheader("Live Next-Week Demand Forecast")
        st.write(
            "Select a store and item to auto-load its latest real sales history, adjust next week's "
            "planned price and calendar conditions, and run the trained Gradient Boosting model live."
        )

        sel_col1, sel_col2, sel_col3 = st.columns(3)
        with sel_col1:
            fc_store = st.selectbox("Store", sorted(latest_state["store_id"].unique()), key="fc_store")
        with sel_col2:
            fc_cat = st.selectbox("Category", sorted(latest_state.loc[latest_state.store_id == fc_store, "cat_id"].unique()), key="fc_cat")
        with sel_col3:
            cat_items = sorted(
                latest_state[
                    (latest_state["store_id"] == fc_store) & (latest_state["cat_id"] == fc_cat)
                ]["item_id"].unique()
            )
            fc_item = st.selectbox("Item ID", cat_items, key="fc_item")

        pair_row = latest_state[
            (latest_state["store_id"] == fc_store) & (latest_state["item_id"] == fc_item)
        ].iloc[0]

        # Shift lags forward by 1 week to represent "next week" after last_date
        last_date = pd.to_datetime(pair_row["last_date"])
        next_week_date = last_date + pd.Timedelta(weeks=1)
        default_lag1 = float(pair_row["last_units_sold"])
        default_lag2 = float(pair_row["lag1"])
        default_lag3 = float(pair_row["lag2"])
        default_lag4 = float(pair_row["lag3"])
        default_lag52 = float(pair_row["next_lag52"])

        p_col1, p_col2, p_col3, p_col4, p_col5 = st.columns(5)
        with p_col1:
            planned_price = st.number_input(
                "Planned Sell Price ($)",
                min_value=0.10,
                max_value=100.0,
                value=float(round(pair_row["sell_price"], 2)),
                step=0.05,
            )
        target_month = next_week_date.month
        target_week = next_week_date.isocalendar().week
        p_col2.metric("Target Month", target_month)
        p_col3.metric("Week of Year", target_week)
        with p_col4:
            event_days = st.slider("Event Days (0–7)", 0, 7, int(pair_row["target_events"]), key=f"fc_event_{fc_store}_{fc_item}")
        with p_col5:
            snap_days = st.slider("SNAP Days (0–7)", 0, 7, int(pair_row["target_snap"]), key=f"fc_snap_{fc_store}_{fc_item}")

        with st.expander("Override Historical Lag Inputs (Optional)"):
            lc1, lc2, lc3, lc4, lc5 = st.columns(5)
            lag1_in = lc1.number_input("Last Week (lag1)", min_value=0.0, value=default_lag1, step=1.0)
            lag2_in = lc2.number_input("2 Weeks Ago (lag2)", min_value=0.0, value=default_lag2, step=1.0)
            lag3_in = lc3.number_input("3 Weeks Ago (lag3)", min_value=0.0, value=default_lag3, step=1.0)
            lag4_in = lc4.number_input("4 Weeks Ago (lag4)", min_value=0.0, value=default_lag4, step=1.0)
            lag52_in = lc5.number_input("Same Week Last Year (lag52)", min_value=0.0, value=default_lag52, step=1.0)

        mean4_in = (lag1_in + lag2_in + lag3_in + lag4_in) / 4.0

        feature_payload = {
            "store_id": fc_store,
            "state_id": str(pair_row["state_id"]),
            "item_id": fc_item,
            "dept_id": str(pair_row["dept_id"]),
            "cat_id": fc_cat,
            "week_of_year": int(target_week),
            "month": int(target_month),
            "event_days": int(event_days),
            "snap_days": int(snap_days),
            "sell_price": float(planned_price),
            "lag1": float(lag1_in),
            "lag2": float(lag2_in),
            "lag3": float(lag3_in),
            "lag52": float(lag52_in),
            "mean4": float(mean4_in),
        }
        pred_units = predict_single_row(bundle, feature_payload)
        pred_rev = pred_units * planned_price
        delta_lag1 = pred_units - lag1_in
        delta_mean4 = pred_units - mean4_in

        r1, r2, r3, r4 = st.columns(4)
        with r1:
            render_kpi(
                "Predicted Next-Week Units",
                f"{pred_units:,.1f}",
                f"Target week: {next_week_date.strftime('%Y-%m-%d')}",
            )
        with r2:
            render_kpi("Projected Revenue", f"${pred_rev:,.2f}", f"At ${planned_price:,.2f} / unit")
        with r3:
            render_kpi(
                "vs Last Week",
                f"{delta_lag1:+.1f} units",
                f"Last week actual: {lag1_in:,.0f}",
            )
        with r4:
            render_kpi(
                "vs 4-Week Avg",
                f"{delta_mean4:+.1f} units",
                f"4-week mean: {mean4_in:,.1f}",
            )

        hist_pair = (
            df[(df["store_id"] == fc_store) & (df["item_id"] == fc_item)]
            .sort_values("date")
            .tail(16)
        )
        fig_fc = go.Figure()
        fig_fc.add_trace(
            go.Scatter(
                x=hist_pair["date"],
                y=hist_pair["units_sold"],
                mode="lines+markers",
                name="Actual Weekly Sales (Last 16 Weeks)",
                line=dict(color="#2563EB", width=2.5),
            )
        )
        fig_fc.add_trace(
            go.Scatter(
                x=[hist_pair["date"].iloc[-1], next_week_date],
                y=[hist_pair["units_sold"].iloc[-1], pred_units],
                mode="lines+markers",
                name="Next-Week Forecast",
                line=dict(color="#16A34A", width=2.5, dash="dash"),
                marker=dict(size=10, symbol="diamond"),
            )
        )
        fig_fc.update_layout(
            title=f"Recent Sales & Next-Week Forecast — {fc_store} | {fc_item}",
            xaxis_title="Week",
            yaxis_title="Units Sold",
            height=380,
            margin=dict(l=10, r=10, t=50, b=10),
        )
        st.plotly_chart(fig_fc, width="stretch")

    # ------------------------------------------------------------------
    # TAB 3: PRICE & PROMOTION SIMULATOR
    # ------------------------------------------------------------------
    with tab3:
        st.subheader("Price & Promotion Simulator")
        st.write(
            "Test how different planned prices and calendar events affect next week's predicted "
            "demand and projected revenue for a selected item and store."
        )

        s1, s2, s3, s4 = st.columns(4)
        with s1:
            sim_store = st.selectbox("Store", sorted(latest_state["store_id"].unique()), key="sim_store")
        with s2:
            sim_items = sorted(latest_state[latest_state["store_id"] == sim_store]["item_id"].unique())
            sim_item = st.selectbox("Item ID", sim_items, key="sim_item")
        with s3:
            price_pct = st.slider("Simulated Price Change (%)", -30, 20, 0, step=5)


        sim_row = latest_state[
            (latest_state["store_id"] == sim_store) & (latest_state["item_id"] == sim_item)
        ].iloc[0]
        with s4:
            sim_event = st.slider("Event Days", 0, 7, int(sim_row["target_events"]), key=f"sim_event_{sim_store}_{sim_item}")
        base_price = float(sim_row["sell_price"])
        sim_next_date = pd.to_datetime(sim_row["last_date"]) + pd.Timedelta(weeks=1)
        sim_mean4 = (
            float(sim_row["last_units_sold"])
            + float(sim_row["lag1"])
            + float(sim_row["lag2"])
            + float(sim_row["lag3"])
        ) / 4.0

        pct_grid = list(range(-30, 25, 5))
        sim_records = []
        for pct in pct_grid:
            p = round(base_price * (1.0 + pct / 100.0), 2)
            payload = {
                "store_id": sim_store,
                "state_id": str(sim_row["state_id"]),
                "item_id": sim_item,
                "dept_id": str(sim_row["dept_id"]),
                "cat_id": str(sim_row["cat_id"]),
                "week_of_year": int(sim_next_date.isocalendar().week),
                "month": int(sim_next_date.month),
                "event_days": int(sim_event),
                "snap_days": int(sim_row["target_snap"]),
                "sell_price": p,
                "lag1": float(sim_row["last_units_sold"]),
                "lag2": float(sim_row["lag1"]),
                "lag3": float(sim_row["lag2"]),
                "lag52": float(sim_row["next_lag52"]),
                "mean4": sim_mean4,
            }
            u = predict_single_row(bundle, payload)
            sim_records.append(
                {
                    "Price Change (%)": pct,
                    "Price ($)": p,
                    "Predicted Units": round(u, 1),
                    "Projected Revenue ($)": round(u * p, 2),
                }
            )
        sim_df = pd.DataFrame(sim_records)
        selected_pt = sim_df[sim_df["Price Change (%)"] == price_pct].iloc[0]
        baseline_pt = sim_df[sim_df["Price Change (%)"] == 0].iloc[0]

        k1, k2, k3 = st.columns(3)
        with k1:
            render_kpi(
                "Simulated Price",
                f"${selected_pt['Price ($)']:.2f}",
                f"Baseline: ${base_price:.2f} ({price_pct:+d}%)",
            )
        with k2:
            render_kpi(
                "Predicted Units",
                f"{selected_pt['Predicted Units']:.1f}",
                f"vs baseline: {selected_pt['Predicted Units'] - baseline_pt['Predicted Units']:+.1f} units",
            )
        with k3:
            render_kpi(
                "Projected Revenue",
                f"${selected_pt['Projected Revenue ($)']:.2f}",
                f"vs baseline: ${selected_pt['Projected Revenue ($)'] - baseline_pt['Projected Revenue ($)']:+.2f}",
            )

        ch1, ch2 = st.columns(2)
        with ch1:
            fig_u = px.line(
                sim_df,
                x="Price ($)",
                y="Predicted Units",
                markers=True,
                title="Predicted Demand Across Price Levels",
                color_discrete_sequence=["#2563EB"],
            )
            fig_u.add_vline(x=float(selected_pt["Price ($)"]), line_dash="dash", line_color="#16A34A")
            fig_u.update_layout(height=350, margin=dict(l=10, r=10, t=45, b=10))
            st.plotly_chart(fig_u, width="stretch")

        with ch2:
            fig_r = px.line(
                sim_df,
                x="Price ($)",
                y="Projected Revenue ($)",
                markers=True,
                title="Projected Revenue Across Price Levels",
                color_discrete_sequence=["#0EA5E9"],
            )
            fig_r.add_vline(x=float(selected_pt["Price ($)"]), line_dash="dash", line_color="#16A34A")
            fig_r.update_layout(height=350, margin=dict(l=10, r=10, t=45, b=10))
            st.plotly_chart(fig_r, width="stretch")

        st.markdown(
            '<div class="warn-box"><b>Honest Interpretation Note:</b> This simulator reflects '
            'historical price-sales patterns learned from the dataset, not causal price elasticity. '
            'Use it as a directional planning aid alongside inventory and margin constraints.</div>',
            unsafe_allow_html=True,
        )

    # ------------------------------------------------------------------
    # TAB 4: MODEL EVALUATION
    # ------------------------------------------------------------------
    with tab4:
        st.subheader("Model Evaluation & Benchmark Comparison")
        meta = metrics["metadata"]
        st.write(
            f"All models and baseline rules were evaluated on the exact same holdout period: "
            f"**{meta['test_rows']:,} rows** across {meta['test_weeks']} weeks (`{meta['test_start']}` to `{meta['test_end']}`), "
            f"after training on **{meta['train_rows']:,} rows** (`{meta['train_start']}` to `{meta['train_end']}`)."
        )

        models_df = pd.DataFrame(metrics["models"])
        gb_metrics = models_df[models_df["model"] == "Gradient Boosting"].iloc[0]

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_kpi("Best Model", "Gradient Boosting", "Lowest RMSE on test set")
        with m2:
            render_kpi("Test MAE", f"{gb_metrics['MAE']:.2f}", f"{meta['mae_improvement_pct']}% lower than {meta['baseline']}")
        with m3:
            render_kpi("Test RMSE", f"{gb_metrics['RMSE']:.2f}", f"{meta['rmse_improvement_pct']}% lower than {meta['baseline']}")
        with m4:
            render_kpi("Test R2", f"{gb_metrics['R2']:.3f}", f"Avg test units: {meta['test_mean_units']}")

        st.markdown("#### Benchmark Table (3 Baseline Rules vs 3 ML Models)")
        st.dataframe(models_df, width="stretch", hide_index=True)

        ev1, ev2 = st.columns(2)
        with ev1:
            melted = models_df.melt(id_vars=["model", "type"], value_vars=["MAE", "RMSE"], var_name="Metric", value_name="Error")
            fig_err = px.bar(
                melted,
                x="model",
                y="Error",
                color="Metric",
                barmode="group",
                title="Error Comparison Across Models (Lower is Better)",
                color_discrete_sequence=["#2563EB", "#94A3B8"],
            )
            fig_err.update_layout(height=360, margin=dict(l=10, r=10, t=45, b=10), xaxis_title="")
            st.plotly_chart(fig_err, width="stretch")

        with ev2:
            cat_df = pd.DataFrame(metrics["category_mae"]).rename(
                columns={"gb_abs_err": "Gradient Boosting MAE", "rule_abs_err": meta["baseline"] + " MAE"}
            )
            cat_melt = cat_df.melt(id_vars="cat_id", var_name="Method", value_name="MAE")
            fig_cat_err = px.bar(
                cat_melt,
                x="cat_id",
                y="MAE",
                color="Method",
                barmode="group",
                title="MAE Improvement by Product Category",
                labels={"cat_id": "Category"},
                color_discrete_sequence=["#16A34A", "#F59E0B"],
            )
            fig_cat_err.update_layout(height=360, margin=dict(l=10, r=10, t=45, b=10))
            st.plotly_chart(fig_cat_err, width="stretch")

        st.markdown(f"#### {meta['test_weeks']}-Week Test Period: Actual vs Predicted Weekly Units")
        flt1, flt2 = st.columns(2)
        eval_state = flt1.selectbox("Filter State", ["All"] + sorted(weekly_eval["state_id"].unique()))
        eval_cat = flt2.selectbox("Filter Category", ["All"] + sorted(weekly_eval["cat_id"].unique()))

        we = weekly_eval.copy()
        if eval_state != "All":
            we = we[we["state_id"] == eval_state]
        if eval_cat != "All":
            we = we[we["cat_id"] == eval_cat]
        we_agg = we.groupby("date", as_index=False)[["units_sold", "predicted_gb", "predicted_rule"]].sum()

        fig_ts = go.Figure()
        fig_ts.add_trace(go.Scatter(x=we_agg["date"], y=we_agg["units_sold"], name="Actual Units", line=dict(color="#0F172A", width=2.5)))
        fig_ts.add_trace(go.Scatter(x=we_agg["date"], y=we_agg["predicted_gb"], name="Gradient Boosting", line=dict(color="#2563EB", width=2.2)))
        fig_ts.add_trace(go.Scatter(x=we_agg["date"], y=we_agg["predicted_rule"], name=meta["baseline"], line=dict(color="#94A3B8", width=1.8, dash="dot")))
        fig_ts.update_layout(
            xaxis_title="Test Week",
            yaxis_title="Total Weekly Units",
            height=380,
            margin=dict(l=10, r=10, t=20, b=10),
        )
        st.plotly_chart(fig_ts, width="stretch")

        st.markdown(
            '<div class="warn-box"><b>Scope & Limitations:</b> '
            'The dataset covers 105 top-selling items across 10 stores from one retailer (Walmart M5), '
            f'evaluated on a single {meta["test_weeks"]}-week chronological holdout split without exhaustive hyperparameter tuning. '
            f'While Gradient Boosting improves MAE by {meta["mae_improvement_pct"]}% and RMSE by {meta["rmse_improvement_pct"]}% over {meta["baseline"]}, '
            'an average error of ~12 units per item-store-week remains, so human review is recommended for volatile items.</div>',
            unsafe_allow_html=True,
        )


if __name__ == "__main__":
    main()
