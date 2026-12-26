"""Unit economics analysis for Zippto Night Owl."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import PROCESSED_DIR, OUTPUTS_DIR, load_cost_sheet


def run_unit_economics() -> dict[str, pd.DataFrame]:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    delivered = pd.read_parquet(PROCESSED_DIR / "delivered_orders.parquet")
    store_nights = pd.read_parquet(PROCESSED_DIR / "store_nights.parquet")
    cost_sheet = load_cost_sheet()

    sl = delivered[delivered["since_launch"]].copy()

    # Verify store_nights integrity
    assert len(store_nights) == 16 * 56, f"Expected 896 store-nights, got {len(store_nights)}"
    assert not store_nights.duplicated(subset=["store_id", "date_ist"]).any()
    total_night_store_cost = float(store_nights["night_store_cost"].sum())

    # 1. By day_part (Night vs Day since launch)
    dp_rows = []
    for dp in ["Night", "Day"]:
        sub = sl[sl["day_part"] == dp]
        n = len(sub)
        gmv = float(sub["gmv"].sum())
        disc = float(sub["discount"].sum())
        ref = float(sub["refund_gmv"].sum())
        net_gmv = float(sub["net_gmv"].sum())
        deliv_fee = float(sub["delivery_fee"].sum())
        net_rev = float(sub["net_revenue"].sum())
        net_rev_full_ref = float(sub["net_revenue_full_ref"].sum())
        rider = float(sub["rider_cost"].sum())
        pkg = float(sub["packaging_cost"].sum())
        store_c = total_night_store_cost if dp == "Night" else 0.0
        var_cm = net_rev - rider - pkg
        cm = var_cm - store_c
        cm_full_ref = net_rev_full_ref - rider - pkg - store_c
        dp_rows.append({
            "day_part": dp,
            "orders": n,
            "gmv_total": round(gmv, 2),
            "discount_total": round(disc, 2),
            "refund_total": round(ref, 2),
            "net_gmv_total": round(net_gmv, 2),
            "delivery_fee_total": round(deliv_fee, 2),
            "net_revenue_total": round(net_rev, 2),
            "rider_cost_total": round(rider, 2),
            "packaging_cost_total": round(pkg, 2),
            "night_store_cost_total": round(store_c, 2),
            "variable_cm_total": round(var_cm, 2),
            "cm_total": round(cm, 2),
            "cm_full_ref_sensitivity_total": round(cm_full_ref, 2),
            "gmv_per_order": round(gmv / n, 2),
            "net_revenue_per_order": round(net_rev / n, 2),
            "rider_cost_per_order": round(rider / n, 2),
            "packaging_cost_per_order": round(pkg / n, 2),
            "night_store_cost_per_order": round(store_c / n, 2),
            "variable_cm_per_order": round(var_cm / n, 2),
            "cm_per_order": round(cm / n, 2),
            "cm_full_ref_per_order": round(cm_full_ref / n, 2),
        })
    ue_daypart = pd.DataFrame(dp_rows)

    # 2. By city & day_part
    city_sn = store_nights.groupby("city", as_index=False).agg(
        store_nights=("date_ist", "count"),
        zero_order_nights=("is_zero_order_night", "sum"),
        night_store_cost_total=("night_store_cost", "sum"),
        avg_orders_per_store_night=("night_orders", "mean"),
    )
    city_rows = []
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        for dp in ["Night", "Day"]:
            sub = sl[(sl["city_clean"] == city) & (sl["day_part"] == dp)]
            n = len(sub)
            net_rev = float(sub["net_revenue"].sum())
            rider = float(sub["rider_cost"].sum())
            pkg = float(sub["packaging_cost"].sum())
            store_c = float(city_sn.loc[city_sn["city"] == city, "night_store_cost_total"].iloc[0]) if dp == "Night" else 0.0
            var_cm = net_rev - rider - pkg
            cm = var_cm - store_c
            city_rows.append({
                "city": city,
                "day_part": dp,
                "orders": n,
                "gmv_total": round(float(sub["gmv"].sum()), 2),
                "net_gmv_total": round(float(sub["net_gmv"].sum()), 2),
                "net_revenue_total": round(net_rev, 2),
                "rider_cost_total": round(rider, 2),
                "packaging_cost_total": round(pkg, 2),
                "night_store_cost_total": round(store_c, 2),
                "variable_cm_per_order": round(var_cm / n, 2),
                "cm_total": round(cm, 2),
                "cm_per_order": round(cm / n, 2),
                "breakeven_orders_per_store_night": round(
                    float(cost_sheet["night_store_cost_per_store_per_night_inr"]) / (var_cm / n), 1
                ) if dp == "Night" and var_cm > 0 else np.nan,
            })
    ue_city = pd.DataFrame(city_rows)

    # 3. By hour band (0..23 IST) since launch
    # Allocate night_store_cost proportionally across night hours (0..3) by order share
    night_orders_total = len(sl[sl["is_night"]])
    hour_rows = []
    for hr in range(24):
        sub = sl[sl["hour_ist"] == hr]
        n = len(sub)
        is_n = hr < 4
        net_rev = float(sub["net_revenue"].sum())
        rider = float(sub["rider_cost"].sum())
        pkg = float(sub["packaging_cost"].sum())
        store_c = total_night_store_cost * (n / night_orders_total) if (is_n and night_orders_total > 0) else 0.0
        var_cm = net_rev - rider - pkg
        cm = var_cm - store_c
        hour_rows.append({
            "hour_ist": hr,
            "day_part": "Night" if is_n else "Day",
            "orders": n,
            "gmv_total": round(float(sub["gmv"].sum()), 2),
            "net_revenue_total": round(net_rev, 2),
            "rider_cost_total": round(rider, 2),
            "packaging_cost_total": round(pkg, 2),
            "night_store_cost_allocated": round(store_c, 2),
            "variable_cm_per_order": round(var_cm / n, 2) if n > 0 else 0.0,
            "cm_total": round(cm, 2),
            "cm_per_order": round(cm / n, 2) if n > 0 else 0.0,
        })
    ue_hour = pd.DataFrame(hour_rows)

    ue_daypart.to_csv(OUTPUTS_DIR / "ue_by_daypart.csv", index=False)
    ue_city.to_csv(OUTPUTS_DIR / "ue_by_city.csv", index=False)
    ue_hour.to_csv(OUTPUTS_DIR / "ue_by_hour.csv", index=False)
    city_sn.to_csv(OUTPUTS_DIR / "ue_store_nights_by_city.csv", index=False)

    print("=== UNIT ECONOMICS BY DAY PART (SINCE LAUNCH) ===")
    print(ue_daypart[["day_part", "orders", "net_revenue_per_order", "rider_cost_per_order",
                       "packaging_cost_per_order", "night_store_cost_per_order",
                       "variable_cm_per_order", "cm_per_order", "cm_total"]].to_string(index=False))
    print("\n=== NIGHT UNIT ECONOMICS BY CITY ===")
    print(ue_city[ue_city["day_part"] == "Night"][
        ["city", "orders", "variable_cm_per_order", "cm_per_order", "cm_total", "breakeven_orders_per_store_night"]
    ].to_string(index=False))
    print("\n=== STORE-NIGHTS SUMMARY BY CITY ===")
    print(city_sn.to_string(index=False))

    return {
        "ue_daypart": ue_daypart,
        "ue_city": ue_city,
        "ue_hour": ue_hour,
        "store_nights_city": city_sn,
    }


if __name__ == "__main__":
    run_unit_economics()
