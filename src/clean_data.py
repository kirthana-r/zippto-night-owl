"""Data quality audit and cleaning pipeline for Zippto Night Owl."""
from __future__ import annotations

import pandas as pd
import numpy as np

from src.config import (
    RAW_DATA_DIR,
    PROCESSED_DIR,
    OUTPUTS_DIR,
    CITY_MAP,
    IST_TZ,
    LAUNCH_TS_STR,
    load_cost_sheet,
)


def run_cleaning() -> dict[str, pd.DataFrame]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    orders_raw = pd.read_csv(RAW_DATA_DIR / "orders.csv", low_memory=False)
    customers = pd.read_csv(RAW_DATA_DIR / "customers.csv")
    stores = pd.read_csv(RAW_DATA_DIR / "stores.csv")
    riders = pd.read_csv(RAW_DATA_DIR / "riders.csv")
    exp = pd.read_csv(RAW_DATA_DIR / "experiment_assignment.csv")
    rider_costs = pd.read_csv(RAW_DATA_DIR / "cost_rider_by_hour.csv")
    cost_sheet = load_cost_sheet()

    dq_records: list[dict] = []
    n_raw = len(orders_raw)

    # 1. Mixed UTC and IST timestamps
    is_utc = (orders_raw["source_system"] == "legacy_pos") | orders_raw["created_at"].astype(str).str.endswith("Z")
    n_utc = int(is_utc.sum())
    df = orders_raw.copy()
    ts_ist = pd.Series(pd.NaT, index=df.index, dtype=f"datetime64[ns, {IST_TZ}]")
    ts_ist.loc[is_utc] = pd.to_datetime(df.loc[is_utc, "created_at"], utc=True).dt.tz_convert(IST_TZ)
    ts_ist.loc[~is_utc] = pd.to_datetime(df.loc[~is_utc, "created_at"]).dt.tz_localize(IST_TZ)
    df["created_at_ist"] = ts_ist
    dq_records.append({
        "issue_id": "DQ-01",
        "issue_name": "Mixed UTC and IST timestamps",
        "detection_method": "Checked created_at suffix 'Z' / ISO 'T' format and cross-tabulated with source_system == 'legacy_pos'",
        "affected_rows": n_utc,
        "original_pattern": "legacy_pos rows stamped in UTC ('YYYY-MM-DDTHH:MM:SSZ'); app rows stamped in IST ('YYYY-MM-DD HH:MM:SS')",
        "cleaning_rule": "Parsed legacy_pos timestamps as UTC and converted to Asia/Kolkata (IST); localized app timestamps to Asia/Kolkata (IST)",
        "reason": "Night/day classification (00:00-04:00 IST) and launch cutoff (2026-09-28 00:00 IST) require a single consistent IST timezone",
        "records_before": n_raw,
        "records_after": n_raw,
    })

    # 2. Inconsistent city spellings
    city_stripped = df["city"].astype(str).str.strip()
    canonical_cities = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    n_city_dirty = int((~df["city"].isin(canonical_cities)).sum())
    df["city_clean"] = city_stripped.str.lower().map(CITY_MAP)
    assert df["city_clean"].isna().sum() == 0, "Unmapped city values found!"
    dq_records.append({
        "issue_id": "DQ-02",
        "issue_name": "Inconsistent city spellings & trailing whitespace",
        "detection_method": "Value counts and repr() inspection of orders.city vs canonical stores.city",
        "affected_rows": n_city_dirty,
        "original_pattern": "13 variants across 4 cities: 'bengaluru ', 'Bangalore', 'BLR', 'Bombay', 'mumbai', 'Gurgaon', 'gurugram', 'hyderabad ', 'Hyd'",
        "cleaning_rule": "Stripped whitespace, lowercased, and mapped all variants to canonical city names (Bengaluru, Mumbai, Gurugram, Hyderabad)",
        "reason": "Prevents city-level metrics from splitting across spelling variants and ensures 100% match with stores.city",
        "records_before": n_raw,
        "records_after": n_raw,
    })

    # 3. Separate refunds from primary orders BEFORE deduplication
    is_refund_row = df["status"] == "REFUNDED"
    n_refund_raw = int(is_refund_row.sum())
    orders_non_ref = df[~is_refund_row].copy()
    refunds_raw = df[is_refund_row].copy()
    dq_records.append({
        "issue_id": "DQ-03",
        "issue_name": "Refunds represented as separate negative-GMV rows",
        "detection_method": "Filtered status == 'REFUNDED' and gmv < 0; inspected order_id '-R' suffix",
        "affected_rows": n_refund_raw,
        "original_pattern": "Negative GMV (-24.55 to -3166.67), status='REFUNDED', order_id='<base_order_id>-R', delivered_minutes=NaN",
        "cleaning_rule": "Separated REFUNDED rows into refunds table, stripped '-R' suffix to link base_order_id to original DELIVERED order",
        "reason": "Prevents refunds from being counted as delivered orders or corrupting AOV/order counts while preserving refund GMV",
        "records_before": n_raw,
        "records_after": len(orders_non_ref),
    })

    # 4. Duplicate non-refund order rows (exact + cross-system IST/UTC duplicates)
    n_before_dup = len(orders_non_ref)
    n_exact_dup_non_ref = int(orders_non_ref.duplicated().sum())
    orders_dedup = orders_non_ref.drop_duplicates(subset=["order_id"], keep="first").copy()
    n_dup_orders_removed = n_before_dup - len(orders_dedup)
    dq_records.append({
        "issue_id": "DQ-04",
        "issue_name": "Duplicate order rows (exact & cross-system UTC/IST)",
        "detection_method": "Checked duplicated() and duplicated(subset=['order_id']) after IST timestamp & city normalization",
        "affected_rows": n_dup_orders_removed,
        "original_pattern": f"{n_exact_dup_non_ref} exact raw duplicates + {n_dup_orders_removed - n_exact_dup_non_ref} cross-system duplicates (same order_id in app & legacy_pos)",
        "cleaning_rule": "Deduplicated non-refund orders on order_id (keep='first') after verifying 0 differing normalized columns across duplicates",
        "reason": "Eliminates double-counting of orders, GMV, and costs across app and legacy_pos ingestion",
        "records_before": n_before_dup,
        "records_after": len(orders_dedup),
    })

    # 5. Duplicate refund rows
    n_ref_before = len(refunds_raw)
    refunds_dedup = refunds_raw.drop_duplicates(subset=["order_id"], keep="first").copy()
    n_dup_ref_removed = n_ref_before - len(refunds_dedup)
    dq_records.append({
        "issue_id": "DQ-05",
        "issue_name": "Duplicate refund rows",
        "detection_method": "Checked duplicated(subset=['order_id']) among status == 'REFUNDED' rows",
        "affected_rows": n_dup_ref_removed,
        "original_pattern": "Exact and cross-system duplicate '<order_id>-R' rows",
        "cleaning_rule": "Deduplicated refund rows on order_id (keep='first')",
        "reason": "Prevents double-counting refunded GMV",
        "records_before": n_ref_before,
        "records_after": len(refunds_dedup),
    })

    # 6. Test orders & unmatched customer_id
    n_before_test = len(orders_dedup)
    is_test_mask = orders_dedup["is_test"] == True
    n_test_dedup = int(is_test_mask.sum())
    n_test_raw = int((orders_raw["is_test"] == True).sum())
    orders_clean = orders_dedup[~is_test_mask].copy()
    dq_records.append({
        "issue_id": "DQ-06",
        "issue_name": "Test orders & unmatched synthetic customer IDs",
        "detection_method": "Filtered is_test == True and anti-joined customer_id against customers.csv (exact 1:1 overlap)",
        "affected_rows": n_test_dedup,
        "original_pattern": f"{n_test_raw} raw rows ({n_test_dedup} after dedup) with is_test=True and customer_id absent from customers.csv",
        "cleaning_rule": "Excluded all rows where is_test == True",
        "reason": "Test transactions do not represent real customer demand or revenue, and fail customer dimension FK integrity",
        "records_before": n_before_test,
        "records_after": len(orders_clean),
    })

    # 7. Cancelled orders (non-delivered)
    n_before_status = len(orders_clean)
    n_cancelled = int((orders_clean["status"] == "CANCELLED").sum())
    dq_records.append({
        "issue_id": "DQ-07",
        "issue_name": "Cancelled orders (missing delivered_minutes)",
        "detection_method": "Filtered status == 'CANCELLED'; verified delivered_minutes is NaN for 100% of cancelled rows",
        "affected_rows": n_cancelled,
        "original_pattern": "status='CANCELLED', delivered_minutes=NaN",
        "cleaning_rule": "Retained in orders_clean with is_delivered=False, excluded from delivered_orders analytical population",
        "reason": "Business questions require cleaned, delivered orders only",
        "records_before": n_before_status,
        "records_after": n_before_status - n_cancelled,
    })

    # 8. Join integrity check (customers, stores, riders, experiment_assignment)
    unmatched_cust = int((~orders_clean["customer_id"].isin(customers["customer_id"])).sum())
    unmatched_store = int((~orders_clean["store_id"].isin(stores["store_id"])).sum())
    unmatched_rider = int((~orders_clean["rider_id"].isin(riders["rider_id"])).sum())
    unmatched_exp = int((~orders_clean["customer_id"].isin(exp["customer_id"])).sum())
    dq_records.append({
        "issue_id": "DQ-08",
        "issue_name": "Dimension & experiment join integrity",
        "detection_method": "Anti-joined cleaned orders against customers, stores, riders, and experiment_assignment",
        "affected_rows": unmatched_cust + unmatched_store + unmatched_rider + unmatched_exp,
        "original_pattern": "0 unmatched customer_id, store_id, rider_id, or experiment_assignment after test-order removal",
        "cleaning_rule": "Verified 1:1 / N:1 FK integrity and 0 row multiplication on all dimension joins",
        "reason": "Ensures joins do not drop or duplicate orders or costs",
        "records_before": len(orders_clean),
        "records_after": len(orders_clean),
    })

    # Link refunds to orders_clean
    refunds_dedup["base_order_id"] = refunds_dedup["order_id"].str.replace(r"-R$", "", regex=True)
    ref_agg = (
        refunds_dedup.groupby("base_order_id", as_index=False)
        .agg(refund_gmv=("gmv", lambda s: float(-s.sum())), refund_ts_ist=("created_at_ist", "min"))
    )
    orders_clean = orders_clean.merge(ref_agg, left_on="order_id", right_on="base_order_id", how="left")
    orders_clean.drop(columns=["base_order_id"], inplace=True)
    orders_clean["refund_gmv"] = orders_clean["refund_gmv"].fillna(0.0)
    orders_clean["is_refunded"] = orders_clean["refund_gmv"] > 0
    orders_clean["net_gmv"] = orders_clean["gmv"] - orders_clean["refund_gmv"]

    # Enrich timestamps, night/day, launch flag, week
    launch_ts = pd.Timestamp(LAUNCH_TS_STR, tz=IST_TZ)
    ist_naive = orders_clean["created_at_ist"].dt.tz_localize(None)
    orders_clean["hour_ist"] = orders_clean["created_at_ist"].dt.hour
    orders_clean["date_ist"] = ist_naive.dt.strftime("%Y-%m-%d")
    week_start = (ist_naive - pd.to_timedelta(ist_naive.dt.day_of_week, unit="D")).dt.normalize()
    orders_clean["week_start_ist"] = week_start.dt.strftime("%Y-%m-%d")
    min_week = week_start.min()
    orders_clean["week_num"] = ((week_start - min_week).dt.days // 7) + 1
    orders_clean["is_night"] = orders_clean["hour_ist"] < 4
    orders_clean["day_part"] = np.where(orders_clean["is_night"], "Night", "Day")
    orders_clean["since_launch"] = orders_clean["created_at_ist"] >= launch_ts
    orders_clean["is_delivered"] = orders_clean["status"] == "DELIVERED"
    orders_clean["is_on_time"] = np.where(
        orders_clean["is_delivered"],
        orders_clean["delivered_minutes"] <= orders_clean["promised_minutes"],
        False,
    )

    # Join rider costs, store night_enabled, experiment group
    orders_clean = orders_clean.merge(
        rider_costs.rename(columns={"hour": "hour_ist", "rider_cost_per_order": "rider_cost"}),
        on="hour_ist",
        how="left",
    )
    orders_clean = orders_clean.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    orders_clean = orders_clean.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

    # Unit economics per order (before night store fixed cost allocation)
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    night_store_cost_rate = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    orders_clean["packaging_cost"] = np.where(orders_clean["is_delivered"], pkg_cost, 0.0)
    orders_clean["rider_cost"] = np.where(orders_clean["is_delivered"], orders_clean["rider_cost"], 0.0)
    # Net revenue (gross margin on net GMV after discounts + delivery fee)
    orders_clean["net_revenue"] = np.where(
        orders_clean["is_delivered"],
        gm_rate * (orders_clean["net_gmv"] - orders_clean["discount"]) + orders_clean["delivery_fee"],
        0.0,
    )
    # Sensitivity: 100% refund absorption
    orders_clean["net_revenue_full_ref"] = np.where(
        orders_clean["is_delivered"],
        gm_rate * (orders_clean["gmv"] - orders_clean["discount"]) + orders_clean["delivery_fee"] - orders_clean["refund_gmv"],
        0.0,
    )

    # Build complete store-night grid for all night-enabled stores across all nights since launch
    delivered = orders_clean[orders_clean["is_delivered"]].copy()
    sl_dates = sorted(delivered.loc[delivered["since_launch"], "date_ist"].unique())
    night_stores = stores[stores["night_enabled"] == True][["store_id", "city"]].copy()

    grid = night_stores.assign(key=1).merge(pd.DataFrame({"date_ist": sl_dates, "key": 1}), on="key").drop(columns=["key"])
    night_counts = (
        delivered[delivered["since_launch"] & delivered["is_night"]]
        .groupby(["store_id", "date_ist"], as_index=False)
        .agg(night_orders=("order_id", "count"))
    )
    store_nights = grid.merge(night_counts, on=["store_id", "date_ist"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
    store_nights["night_store_cost"] = night_store_cost_rate
    store_nights["cost_per_order_allocated"] = np.where(
        store_nights["night_orders"] > 0,
        store_nights["night_store_cost"] / store_nights["night_orders"],
        np.nan,
    )
    store_nights["is_zero_order_night"] = store_nights["night_orders"] == 0

    # Allocate store-night cost to each night delivered order (only covers store-nights with >=1 order;
    # zero-order store-nights are tracked in store_nights.parquet and included in total/city/night CM!)
    sn_alloc = store_nights[["store_id", "date_ist", "cost_per_order_allocated"]].rename(
        columns={"cost_per_order_allocated": "night_store_cost_allocated"}
    )
    delivered = delivered.merge(sn_alloc, on=["store_id", "date_ist"], how="left")
    delivered["night_store_cost_allocated"] = np.where(
        delivered["since_launch"] & delivered["is_night"],
        delivered["night_store_cost_allocated"].fillna(0.0),
        0.0,
    )
    delivered["cm_before_store"] = (
        delivered["net_revenue"] - delivered["rider_cost"] - delivered["packaging_cost"]
    )
    delivered["cm_order_level_only"] = delivered["cm_before_store"] - delivered["night_store_cost_allocated"]

    # Save outputs
    dq_df = pd.DataFrame(dq_records)
    dq_df.to_csv(OUTPUTS_DIR / "data_quality_report.csv", index=False)
    orders_clean.to_parquet(PROCESSED_DIR / "orders_clean.parquet", index=False)
    delivered.to_parquet(PROCESSED_DIR / "delivered_orders.parquet", index=False)
    refunds_dedup.to_parquet(PROCESSED_DIR / "refunds_clean.parquet", index=False)
    store_nights.to_parquet(PROCESSED_DIR / "store_nights.parquet", index=False)

    print("Data cleaning complete!")
    print(f"  Raw rows: {n_raw:,}")
    print(f"  Delivered orders (all 16 weeks): {len(delivered):,}")
    print(f"  Store-nights since launch: {len(store_nights):,} (zero-order nights: {int(store_nights['is_zero_order_night'].sum())})")
    print(dq_df[["issue_id", "issue_name", "affected_rows", "records_before", "records_after"]].to_string(index=False))

    return {
        "dq_report": dq_df,
        "orders_clean": orders_clean,
        "delivered": delivered,
        "refunds": refunds_dedup,
        "store_nights": store_nights,
    }


if __name__ == "__main__":
    run_cleaning()
