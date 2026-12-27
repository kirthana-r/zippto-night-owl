"""Build safe, non-PII aggregated datasets in outputs/ for the public Streamlit dashboard."""
from __future__ import annotations

import pandas as pd

from src.config import PROCESSED_DIR, OUTPUTS_DIR


def build_dashboard_data() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    delivered = pd.read_parquet(PROCESSED_DIR / "delivered_orders.parquet")
    store_nights = pd.read_parquet(PROCESSED_DIR / "store_nights.parquet")

    # 1. Multi-dimensional aggregated fact table (no customer_id / order_id / PII)
    group_cols = [
        "week_num",
        "week_start_ist",
        "city_clean",
        "hour_ist",
        "day_part",
        "since_launch",
        "experiment_group",
        "is_night",
    ]
    agg_fact = (
        delivered.groupby(group_cols, as_index=False)
        .agg(
            orders=("order_id", "count"),
            on_time_orders=("is_on_time", "sum"),
            refunded_orders=("is_refunded", "sum"),
            gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
        )
    )
    agg_fact.to_csv(OUTPUTS_DIR / "dashboard_agg_orders.csv", index=False)

    # 2. Store-nights aggregated by week_num and city (for dynamic store-night cost allocation)
    sn = store_nights.copy()
    dt = pd.to_datetime(sn["date_ist"])
    wk_start = (dt - pd.to_timedelta(dt.dt.day_of_week, unit="D")).dt.normalize()
    # Week 9 starts 2026-09-28
    sn["week_start_ist"] = wk_start.dt.strftime("%Y-%m-%d")
    sn["week_num"] = ((wk_start - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
    sn_agg = (
        sn.groupby(["week_num", "week_start_ist", "city"], as_index=False)
        .agg(
            store_nights=("date_ist", "count"),
            zero_order_nights=("is_zero_order_night", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            night_orders=("night_orders", "sum"),
        )
    )
    sn_agg.to_csv(OUTPUTS_DIR / "dashboard_agg_store_nights.csv", index=False)

    # 3. Customer repeat behaviour summary (aggregated by city & experiment_group, no PII)
    sl_night = delivered[delivered["since_launch"] & delivered["is_night"]].copy()
    cust_freq = (
        sl_night.groupby(["customer_id", "city_clean", "experiment_group"], as_index=False)
        .agg(night_orders=("order_id", "count"), night_net_gmv=("net_gmv", "sum"))
    )
    cust_freq["order_bucket"] = cust_freq["night_orders"].apply(
        lambda x: "1 order" if x == 1 else ("2 orders" if x == 2 else ("3-4 orders" if x <= 4 else "5+ orders"))
    )
    repeat_agg = (
        cust_freq.groupby(["city_clean", "experiment_group", "order_bucket"], as_index=False)
        .agg(
            customers=("customer_id", "count"),
            total_night_orders=("night_orders", "sum"),
            total_night_net_gmv=("night_net_gmv", "sum"),
        )
    )
    repeat_agg.to_csv(OUTPUTS_DIR / "dashboard_repeat_summary.csv", index=False)

    print("Dashboard aggregated files written:")
    print(f"  dashboard_agg_orders.csv: {len(agg_fact):,} rows, sum(orders)={int(agg_fact['orders'].sum()):,}")
    print(f"  dashboard_agg_store_nights.csv: {len(sn_agg):,} rows, sum(cost)=Rs.{sn_agg['night_store_cost'].sum():,.0f}")
    print(f"  dashboard_repeat_summary.csv: {len(repeat_agg):,} rows")


if __name__ == "__main__":
    build_dashboard_data()
