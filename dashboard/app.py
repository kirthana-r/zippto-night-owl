"""Zippto Night Owl Analytics Dashboard (Streamlit + Plotly)."""
from __future__ import annotations

from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    layout="wide",
)

OUTPUTS_DIR = Path(__file__).resolve().parents[1] / "outputs"


@st.cache_data
def load_data() -> dict[str, pd.DataFrame]:
    orders_agg = pd.read_csv(OUTPUTS_DIR / "dashboard_agg_orders.csv")
    sn_agg = pd.read_csv(OUTPUTS_DIR / "dashboard_agg_store_nights.csv")
    repeat_agg = pd.read_csv(OUTPUTS_DIR / "dashboard_repeat_summary.csv")
    dq = pd.read_csv(OUTPUTS_DIR / "data_quality_report.csv")
    answers = pd.read_csv(OUTPUTS_DIR / "business_answers.csv")
    exp_res = pd.read_csv(OUTPUTS_DIR / "experiment_results.csv")
    exp_wk = pd.read_csv(OUTPUTS_DIR / "experiment_weekly.csv")
    exp_srm = pd.read_csv(OUTPUTS_DIR / "experiment_srm.csv")
    exp_bal = pd.read_csv(OUTPUTS_DIR / "experiment_balance.csv")
    cust_comp = pd.read_csv(OUTPUTS_DIR / "customer_day_comparison.csv")
    forecast = pd.read_csv(OUTPUTS_DIR / "night_demand_forecast.csv")
    bt = pd.read_csv(OUTPUTS_DIR / "forecast_backtest_summary.csv")
    val_path = OUTPUTS_DIR / "validation_report.csv"
    val_df = pd.read_csv(val_path) if val_path.exists() else pd.DataFrame()
    return {
        "orders_agg": orders_agg,
        "sn_agg": sn_agg,
        "repeat_agg": repeat_agg,
        "dq": dq,
        "answers": answers,
        "exp_res": exp_res,
        "exp_wk": exp_wk,
        "exp_srm": exp_srm,
        "exp_bal": exp_bal,
        "cust_comp": cust_comp,
        "forecast": forecast,
        "bt": bt,
        "val": val_df,
    }


def assign_hour_band(h: int) -> str:
    if h < 4:
        return "Night (00-03)"
    if h < 6:
        return "Early Morning (04-05)"
    if h < 22:
        return "Day (06-21)"
    return "Late Evening (22-23)"


data = load_data()
df = data["orders_agg"].copy()
df["hour_band"] = df["hour_ist"].apply(assign_hour_band)
sn_df = data["sn_agg"].copy()
rep_df = data["repeat_agg"].copy()

# Sidebar Filters
st.sidebar.title("Zippto Night Owl")
st.sidebar.caption("Executive Analytics & Decision Support")

period_opt = st.sidebar.radio(
    "Analysis Period",
    ["Since Launch (W9–W16)", "All 16 Weeks (W1–W16)", "Pre-Launch (W1–W8)"],
    index=0,
)

all_cities = sorted(df["city_clean"].unique())
sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

all_bands = ["Night (00-03)", "Early Morning (04-05)", "Day (06-21)", "Late Evening (22-23)"]
sel_bands = st.sidebar.multiselect("Hour Band (IST)", all_bands, default=all_bands)

if period_opt == "Since Launch (W9–W16)":
    avail_weeks = sorted(df.loc[df["since_launch"], "week_num"].unique())
elif period_opt == "Pre-Launch (W1–W8)":
    avail_weeks = sorted(df.loc[~df["since_launch"], "week_num"].unique())
else:
    avail_weeks = sorted(df["week_num"].unique())

sel_weeks = st.sidebar.multiselect("Week Number", avail_weeks, default=avail_weeks)

all_groups = sorted(df["experiment_group"].unique())
sel_groups = st.sidebar.multiselect("Experiment Group", all_groups, default=all_groups)

# Apply filters
fdf = df[
    df["city_clean"].isin(sel_cities)
    & df["hour_band"].isin(sel_bands)
    & df["week_num"].isin(sel_weeks)
    & df["experiment_group"].isin(sel_groups)
].copy()

fsn = sn_df[sn_df["city"].isin(sel_cities) & sn_df["week_num"].isin(sel_weeks)].copy()
# Scale night store cost if filtering by experiment group? Keep full store-night cost when both groups selected,
# and note allocation when a single experiment group is selected.
group_share = len(sel_groups) / 2.0
night_store_cost_filtered = float(fsn["night_store_cost"].sum()) * group_share if "Night (00-03)" in sel_bands else 0.0

frep = rep_df[rep_df["city_clean"].isin(sel_cities) & rep_df["experiment_group"].isin(sel_groups)].copy()

# Header
st.title("Zippto Night Owl — Delivery Analytics & Decision Dashboard")
st.caption(
    "Cleaned delivered orders across 16 weeks (2026-08-03 to 2026-11-22 IST). "
    "Night = 00:00–04:00 IST; Launch = 2026-09-28 00:00 IST (Week 9)."
)
st.divider()

if fdf.empty:
    st.warning("No data matches the current filter selection. Please adjust sidebar filters.")
    st.stop()

# Top KPIs
tot_orders = int(fdf["orders"].sum())
tot_gmv = float(fdf["gmv"].sum())
tot_net_gmv = float(fdf["net_gmv"].sum())
tot_ref_gmv = float(fdf["refund_gmv"].sum())
tot_net_rev = float(fdf["net_revenue"].sum())
tot_rider = float(fdf["rider_cost"].sum())
tot_pkg = float(fdf["packaging_cost"].sum())
tot_cm = tot_net_rev - tot_rider - tot_pkg - night_store_cost_filtered
aov = tot_gmv / tot_orders if tot_orders else 0.0
cm_per_ord = tot_cm / tot_orders if tot_orders else 0.0
ontime_pct = 100.0 * float(fdf["on_time_orders"].sum()) / tot_orders if tot_orders else 0.0
refund_pct = 100.0 * tot_ref_gmv / tot_gmv if tot_gmv else 0.0

tot_night_cust = int(frep["customers"].sum())
rep_night_cust = int(frep.loc[frep["order_bucket"] != "1 order", "customers"].sum())
repeat_rate_pct = 100.0 * rep_night_cust / tot_night_cust if tot_night_cust else 0.0

r1_c1, r1_c2, r1_c3, r1_c4 = st.columns(4)
r1_c1.metric("Delivered Orders", f"{tot_orders:,}")
r1_c2.metric("Gross GMV", f"Rs.{tot_gmv/1e6:,.2f}M")
r1_c3.metric("Net GMV", f"Rs.{tot_net_gmv/1e6:,.2f}M")
r1_c4.metric("AOV (GMV)", f"Rs.{aov:,.2f}")

r2_c1, r2_c2, r2_c3 = st.columns(3)
r2_c1.metric("Contribution Margin", f"Rs.{tot_cm/1e6:,.2f}M", f"Rs.{cm_per_ord:,.2f} / order")
r2_c2.metric("On-Time Delivery %", f"{ontime_pct:.2f}%")
r2_c3.metric("Refund Rate", f"{refund_pct:.2f}%", f"Night Repeat: {repeat_rate_pct:.1f}%")

tabs = st.tabs([
    "Executive Overview",
    "Night vs Day",
    "City Performance",
    "Hourly Margin",
    "Customer Repeat",
    "Delivery Reliability",
    "Experiment Results",
    "4-Week Forecast",
    "Data Quality & Validation",
    "Ask the Data",
])

# 1. Executive Overview
with tabs[0]:
    st.subheader("Weekly Order Volume & Net GMV")
    wk_df = fdf.groupby(["week_num", "week_start_ist", "day_part"], as_index=False).agg(
        orders=("orders", "sum"),
        net_gmv=("net_gmv", "sum"),
    )
    c1, c2 = st.columns(2)
    with c1:
        fig_wk = px.bar(
            wk_df, x="week_start_ist", y="orders", color="day_part",
            title="Weekly Delivered Orders (Night vs Day)",
            labels={"week_start_ist": "Week Start (IST)", "orders": "Delivered Orders", "day_part": "Day Part"},
            color_discrete_map={"Night": "#1f4e78", "Day": "#7fb3d5"},
        )
        st.plotly_chart(fig_wk, use_container_width=True)
    with c2:
        fig_gmv = px.line(
            wk_df.groupby("week_start_ist", as_index=False)["net_gmv"].sum(),
            x="week_start_ist", y="net_gmv", markers=True,
            title="Weekly Net GMV (INR)",
            labels={"week_start_ist": "Week Start (IST)", "net_gmv": "Net GMV (INR)"},
        )
        st.plotly_chart(fig_gmv, use_container_width=True)

    st.subheader("12 Business Questions & SQL Queries")
    answers_disp = data["answers"].copy()
    answers_disp["sql_query"] = answers_disp["sql_query"].apply(
        lambda q: "\n".join(line for line in str(q).splitlines() if not line.lstrip().startswith("--")).strip()
    )
    st.dataframe(
        answers_disp[["question_number", "business_question", "final_numerical_answer", "sql_query", "relevant_assumptions", "validation_status"]],
        use_container_width=True,
        hide_index=True,
    )
    with st.expander("View Formatted SQL Query by Question"):
        q_sel = st.selectbox(
            "Select Question",
            answers_disp["question_number"].tolist(),
            format_func=lambda q: f"Q{q}: {answers_disp.loc[answers_disp['question_number']==q, 'business_question'].iloc[0]}",
        )
        q_row = answers_disp[answers_disp["question_number"] == q_sel].iloc[0]
        st.markdown(f"**Answer:** {q_row['final_numerical_answer']}")
        st.markdown(f"**Assumptions:** {q_row['relevant_assumptions']}")
        st.code(q_row["sql_query"], language="sql")

# 2. Night vs Day Performance
with tabs[1]:
    st.subheader("Night vs Day Unit Economics & KPIs (Filtered)")
    dp_grp = fdf.groupby("day_part", as_index=False).agg(
        orders=("orders", "sum"),
        gmv=("gmv", "sum"),
        net_gmv=("net_gmv", "sum"),
        refund_gmv=("refund_gmv", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        on_time_orders=("on_time_orders", "sum"),
    )
    dp_grp["night_store_cost"] = np.where(dp_grp["day_part"] == "Night", night_store_cost_filtered, 0.0)
    dp_grp["cm_total"] = dp_grp["net_revenue"] - dp_grp["rider_cost"] - dp_grp["packaging_cost"] - dp_grp["night_store_cost"]
    dp_grp["aov"] = dp_grp["gmv"] / dp_grp["orders"]
    dp_grp["cm_per_order"] = dp_grp["cm_total"] / dp_grp["orders"]
    dp_grp["on_time_pct"] = 100.0 * dp_grp["on_time_orders"] / dp_grp["orders"]
    dp_grp["refund_rate_pct"] = 100.0 * dp_grp["refund_gmv"] / dp_grp["gmv"]

    st.dataframe(
        dp_grp[["day_part", "orders", "aov", "net_gmv", "cm_total", "cm_per_order", "on_time_pct", "refund_rate_pct"]].round(2),
        use_container_width=True,
        hide_index=True,
    )
    fig_dp = px.bar(
        dp_grp, x="day_part", y="cm_per_order", color="day_part", text_auto=".2f",
        title="Contribution Margin per Order: Night vs Day (INR)",
        color_discrete_map={"Night": "#c0392b", "Day": "#27ae60"},
    )
    st.plotly_chart(fig_dp, use_container_width=True)

# 3. City Performance
with tabs[2]:
    st.subheader("City Performance & Night Unit Economics (Filtered)")
    c_grp = fdf.groupby(["city_clean", "day_part"], as_index=False).agg(
        orders=("orders", "sum"),
        gmv=("gmv", "sum"),
        net_gmv=("net_gmv", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        on_time_orders=("on_time_orders", "sum"),
    )
    sn_city = fsn.groupby("city", as_index=False)["night_store_cost"].sum().rename(columns={"city": "city_clean"})
    sn_city["night_store_cost"] = sn_city["night_store_cost"] * group_share
    c_grp = c_grp.merge(sn_city, on="city_clean", how="left")
    c_grp["night_store_cost"] = np.where(c_grp["day_part"] == "Night", c_grp["night_store_cost"].fillna(0.0), 0.0)
    c_grp["cm_total"] = c_grp["net_revenue"] - c_grp["rider_cost"] - c_grp["packaging_cost"] - c_grp["night_store_cost"]
    c_grp["cm_per_order"] = c_grp["cm_total"] / c_grp["orders"]
    c_grp["on_time_pct"] = 100.0 * c_grp["on_time_orders"] / c_grp["orders"]

    c1, c2 = st.columns(2)
    with c1:
        city_tot = c_grp.groupby("city_clean", as_index=False)["net_gmv"].sum().sort_values("net_gmv", ascending=False)
        fig_c1 = px.bar(city_tot, x="city_clean", y="net_gmv", text_auto=".2s", title="Net GMV by City (INR)")
        st.plotly_chart(fig_c1, use_container_width=True)
    with c2:
        fig_c2 = px.bar(
            c_grp, x="city_clean", y="cm_per_order", color="day_part", barmode="group", text_auto=".2f",
            title="Contribution Margin per Order by City & Day Part (INR)",
            color_discrete_map={"Night": "#c0392b", "Day": "#27ae60"},
        )
        st.plotly_chart(fig_c2, use_container_width=True)

    with st.expander("Drill-down: City x Day-Part Aggregated Table"):
        st.dataframe(c_grp.round(2), use_container_width=True, hide_index=True)

# 4. Hourly Contribution Margin
with tabs[3]:
    st.subheader("Hourly Order Volume & Contribution Margin (IST)")
    h_grp = fdf.groupby(["hour_ist", "day_part"], as_index=False).agg(
        orders=("orders", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
    ).sort_values("hour_ist")
    night_ord_filt = float(h_grp.loc[h_grp["day_part"] == "Night", "orders"].sum())
    h_grp["night_store_cost_alloc"] = np.where(
        (h_grp["day_part"] == "Night") & (night_ord_filt > 0),
        night_store_cost_filtered * (h_grp["orders"] / night_ord_filt),
        0.0,
    )
    h_grp["cm_total"] = h_grp["net_revenue"] - h_grp["rider_cost"] - h_grp["packaging_cost"] - h_grp["night_store_cost_alloc"]
    h_grp["cm_per_order"] = h_grp["cm_total"] / h_grp["orders"]

    fig_hr = px.bar(
        h_grp, x="hour_ist", y="cm_per_order", color="day_part",
        title="Contribution Margin per Order by Hour of Day (IST)",
        labels={"hour_ist": "Hour (IST)", "cm_per_order": "CM per Order (INR)"},
        color_discrete_map={"Night": "#c0392b", "Day": "#27ae60"},
    )
    st.plotly_chart(fig_hr, use_container_width=True)
    with st.expander("Drill-down: Hourly Economics Table"):
        st.dataframe(h_grp.round(2), use_container_width=True, hide_index=True)

# 5. Customer Repeat Behaviour
with tabs[4]:
    st.subheader("Night Customer Repeat Behaviour (Since Launch)")
    b_grp = frep.groupby("order_bucket", as_index=False).agg(
        customers=("customers", "sum"),
        total_night_orders=("total_night_orders", "sum"),
    )
    c1, c2 = st.columns(2)
    with c1:
        st.metric("Night Repeat Rate (2+ Night Orders)", f"{repeat_rate_pct:.2f}%", f"{rep_night_cust:,} / {tot_night_cust:,} customers")
        fig_rep = px.bar(b_grp, x="order_bucket", y="customers", text_auto=True, title="Night Buyers by Order Frequency Bucket")
        st.plotly_chart(fig_rep, use_container_width=True)
    with c2:
        st.markdown("**Descriptive Comparison: Night-Ordering vs Day-Only Customers (Non-Causal)**")
        st.dataframe(data["cust_comp"].drop(columns=["note"]), use_container_width=True, hide_index=True)
        st.info("Note: This is a descriptive comparison of self-selected cohorts, not a causal estimate.")

# 6. Delivery Reliability
with tabs[5]:
    st.subheader("Delivery Reliability (On-Time %)")
    rel_hr = fdf.groupby(["hour_ist", "day_part"], as_index=False).agg(
        orders=("orders", "sum"),
        on_time_orders=("on_time_orders", "sum"),
        refund_gmv=("refund_gmv", "sum"),
        gmv=("gmv", "sum"),
    )
    rel_hr["on_time_pct"] = 100.0 * rel_hr["on_time_orders"] / rel_hr["orders"]
    rel_hr["refund_rate_pct"] = 100.0 * rel_hr["refund_gmv"] / rel_hr["gmv"]
    c1, c2 = st.columns(2)
    with c1:
        fig_ot = px.line(rel_hr, x="hour_ist", y="on_time_pct", markers=True, title="On-Time Delivery % by Hour (IST)")
        st.plotly_chart(fig_ot, use_container_width=True)
    with c2:
        fig_rf = px.bar(rel_hr, x="hour_ist", y="refund_rate_pct", color="day_part", title="Refund Rate % by Hour (IST)")
        st.plotly_chart(fig_rf, use_container_width=True)

# 7. Experiment Results
with tabs[6]:
    st.subheader("Free-Delivery Experiment Analysis (Assigned-User ITT, N=42,000)")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Sample Ratio Mismatch (SRM) Check**")
        st.dataframe(data["exp_srm"], use_container_width=True, hide_index=True)
    with c2:
        st.markdown("**Randomization Balance (Pre-Launch W1–W8 & City)**")
        st.dataframe(data["exp_bal"], use_container_width=True, hide_index=True)

    st.markdown("**User-Level Treatment Effects (95% Bootstrap CIs & Welch t-test)**")
    st.dataframe(data["exp_res"].round(4), use_container_width=True, hide_index=True)

    fig_exp_wk = go.Figure()
    ew = data["exp_wk"]
    fig_exp_wk.add_trace(go.Scatter(
        x=ew["week_start_ist"], y=ew["rel_lift_pct"], mode="lines+markers",
        name="Weekly Lift (%)", line=dict(color="#1f4e78", width=3),
    ))
    fig_exp_wk.add_hline(y=0, line_dash="dash", line_color="red")
    fig_exp_wk.update_layout(
        title="Weekly Treatment Lift in Night Orders per Assigned User (Novelty Decay W9 → W16)",
        xaxis_title="Week Start (IST)", yaxis_title="Lift vs Control (%)",
    )
    st.plotly_chart(fig_exp_wk, use_container_width=True)

# 8. 4-Week Forecast
with tabs[7]:
    st.subheader("4-Week Night Demand Forecast (Weeks 17–20) & Historical Backtest")
    st.dataframe(data["bt"], use_container_width=True, hide_index=True)
    fc = data["forecast"]
    fig_fc = go.Figure()
    act = fc[fc["period_type"] == "Actual"]
    fut = fc[fc["period_type"] == "Forecast"]
    fig_fc.add_trace(go.Scatter(x=act["date_ist"], y=act["actual_orders"], mode="lines+markers", name="Actual Night Orders"))
    fig_fc.add_trace(go.Scatter(x=fut["date_ist"], y=fut["forecast_orders"], mode="lines+markers", name="Forecast (W17–W20)", line=dict(dash="dot")))
    fig_fc.add_trace(go.Scatter(
        x=pd.concat([fut["date_ist"], fut["date_ist"][::-1]]),
        y=pd.concat([fut["pi_95_high"], fut["pi_95_low"][::-1]]),
        fill="toself", fillcolor="rgba(31,78,120,0.15)", line=dict(color="rgba(255,255,255,0)"),
        name="95% Prediction Interval",
    ))
    fig_fc.update_layout(title="Daily Night Orders: Actuals (W9–W16) & 4-Week Forecast (W17–W20)", xaxis_title="Date (IST)", yaxis_title="Night Orders")
    st.plotly_chart(fig_fc, use_container_width=True)

# 9. Data Quality & Validation
with tabs[8]:
    st.subheader("Data Quality Audit (Before & After Counts)")
    st.dataframe(data["dq"], use_container_width=True, hide_index=True)
    if not data["val"].empty:
        st.subheader("Automated Validation Report")
        st.dataframe(data["val"], use_container_width=True, hide_index=True)

# 10. Ask the Data (Bonus)
with tabs[9]:
    st.subheader("Ask the Data (Interactive DuckDB Explorer)")
    st.caption("Run preset analytical queries or write custom DuckDB SQL against `orders_agg` and `store_nights_agg`.")
    presets = {
        "City Night vs Day Summary": "SELECT city_clean, day_part, SUM(orders) AS orders, ROUND(SUM(net_gmv), 2) AS net_gmv FROM orders_agg WHERE since_launch = TRUE GROUP BY 1, 2 ORDER BY 1, 2",
        "Weekly Night Orders Trend": "SELECT week_num, week_start_ist, SUM(orders) AS night_orders, ROUND(SUM(gmv)/SUM(orders), 2) AS aov FROM orders_agg WHERE since_launch = TRUE AND is_night = TRUE GROUP BY 1, 2 ORDER BY 1",
        "Experiment Group Summary": "SELECT experiment_group, day_part, SUM(orders) AS orders, ROUND(SUM(net_revenue), 2) AS net_revenue FROM orders_agg WHERE since_launch = TRUE GROUP BY 1, 2 ORDER BY 1, 2",
    }
    choice = st.selectbox("Preset Queries", list(presets.keys()))
    sql_input = st.text_area("SQL Query (read-only)", value=presets[choice], height=110)
    if st.button("Run Query"):
        try:
            con = duckdb.connect(":memory:")
            con.register("orders_agg", fdf)
            con.register("store_nights_agg", fsn)
            res = con.execute(sql_input).fetchdf()
            st.dataframe(res, use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Query error: {exc}")
