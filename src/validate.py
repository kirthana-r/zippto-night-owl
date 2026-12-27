"""Automated validation suite cross-checking DuckDB, Pandas, Unit Economics, Experiment, and Dashboard."""
from __future__ import annotations

import pandas as pd
import numpy as np

from src.config import PROCESSED_DIR, RAW_DATA_DIR, OUTPUTS_DIR, load_cost_sheet


def run_validation() -> pd.DataFrame:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    delivered = pd.read_parquet(PROCESSED_DIR / "delivered_orders.parquet")
    orders_clean = pd.read_parquet(PROCESSED_DIR / "orders_clean.parquet")
    refunds = pd.read_parquet(PROCESSED_DIR / "refunds_clean.parquet")
    store_nights = pd.read_parquet(PROCESSED_DIR / "store_nights.parquet")
    stores = pd.read_csv(RAW_DATA_DIR / "stores.csv")
    exp = pd.read_csv(RAW_DATA_DIR / "experiment_assignment.csv")
    dash_agg = pd.read_csv(OUTPUTS_DIR / "dashboard_agg_orders.csv")
    dash_sn = pd.read_csv(OUTPUTS_DIR / "dashboard_agg_store_nights.csv")
    ue_dp = pd.read_csv(OUTPUTS_DIR / "ue_by_daypart.csv")
    exp_res = pd.read_csv(OUTPUTS_DIR / "experiment_results.csv")
    cost_sheet = load_cost_sheet()

    checks: list[dict] = []

    def add_check(check_id: str, name: str, expected: str, actual: str, passed: bool) -> None:
        checks.append({
            "check_id": check_id,
            "check_name": name,
            "expected": expected,
            "actual": actual,
            "status": "PASS" if passed else "FAIL",
        })

    # 1. Duplicate order IDs & rows
    dup_orders = int(orders_clean["order_id"].duplicated().sum())
    dup_deliv = int(delivered["order_id"].duplicated().sum())
    dup_ref = int(refunds["order_id"].duplicated().sum())
    add_check("VAL-01", "Zero duplicate order_ids in cleaned tables", "0 / 0 / 0", f"{dup_orders} / {dup_deliv} / {dup_ref}",
              dup_orders == 0 and dup_deliv == 0 and dup_ref == 0)

    # 2. Delivered order count & test order exclusion
    n_deliv = len(delivered)
    n_test = int((orders_clean["is_test"] == True).sum())
    add_check("VAL-02", "Cleaned delivered orders count & zero test orders", "316981 & 0 test", f"{n_deliv} & {n_test} test",
              n_deliv == 316981 and n_test == 0)

    # 3. Timestamp conversion & night/day classification
    pre_night = int((delivered[~delivered["since_launch"] & delivered["is_night"]]).shape[0])
    sl_night_hours = set(delivered.loc[delivered["is_night"], "hour_ist"].unique())
    add_check("VAL-03", "IST night hours (0..3) & zero pre-launch night orders", "{0,1,2,3} & 0", f"{sl_night_hours} & {pre_night}",
              sl_night_hours == {0, 1, 2, 3} and pre_night == 0)

    # 4. Refund treatment (all refunds linked, none counted as delivered orders)
    ref_in_deliv = int((delivered["status"] == "REFUNDED").sum())
    total_ref_pandas = float(-refunds["gmv"].sum())
    total_ref_linked = float(delivered["refund_gmv"].sum())
    add_check("VAL-04", "Refunds excluded from orders & 100% GMV reconciled", f"0 & Rs.{total_ref_pandas:,.2f}",
              f"{ref_in_deliv} & Rs.{total_ref_linked:,.2f}",
              ref_in_deliv == 0 and abs(total_ref_pandas - total_ref_linked) < 0.01)

    # 5. City mapping matches stores.city 100%
    m_city = delivered.merge(stores[["store_id", "city"]], on="store_id", how="left", suffixes=("_raw", "_store"))
    city_mismatch = int((m_city["city_clean"] != m_city["city_store"]).sum())
    add_check("VAL-05", "Normalized city matches stores.city 100%", "0 mismatches", f"{city_mismatch} mismatches",
              city_mismatch == 0)

    # 6. Store-night grid completeness & cost reconciliation
    expected_sn = 16 * 56
    actual_sn = len(store_nights)
    expected_sn_cost = expected_sn * float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    actual_sn_cost = float(store_nights["night_store_cost"].sum())
    add_check("VAL-06", "Complete 896 store-night grid & cost total", f"{expected_sn} & Rs.{expected_sn_cost:,.2f}",
              f"{actual_sn} & Rs.{actual_sn_cost:,.2f}",
              actual_sn == expected_sn and abs(expected_sn_cost - actual_sn_cost) < 0.01)

    # 7. Independent Pandas vs UE/SQL cross-check for Night & Day CM
    sl = delivered[delivered["since_launch"]]
    night_cm_pd = float(sl[sl["is_night"]]["cm_before_store"].sum() - actual_sn_cost)
    night_cm_ue = float(ue_dp.loc[ue_dp["day_part"] == "Night", "cm_total"].iloc[0])
    day_cm_pd = float(sl[~sl["is_night"]]["cm_before_store"].sum())
    day_cm_ue = float(ue_dp.loc[ue_dp["day_part"] == "Day", "cm_total"].iloc[0])
    add_check("VAL-07", "Independent Pandas vs UE Night/Day CM match", f"Rs.{night_cm_pd:,.2f} / Rs.{day_cm_pd:,.2f}",
              f"Rs.{night_cm_ue:,.2f} / Rs.{day_cm_ue:,.2f}",
              abs(night_cm_pd - night_cm_ue) < 0.05 and abs(day_cm_pd - day_cm_ue) < 0.05)

    # 8. Experiment denominator check
    exp_n_fd = int(exp_res.loc[exp_res["metric"] == "Night orders per assigned user", "n_free_delivery"].iloc[0])
    exp_n_ct = int(exp_res.loc[exp_res["metric"] == "Night orders per assigned user", "n_control"].iloc[0])
    add_check("VAL-08", "Experiment ITT denominator matches assigned users (42,000)", "42000",
              f"{exp_n_fd + exp_n_ct}",
              (exp_n_fd + exp_n_ct) == len(exp))

    # 9. Dashboard aggregated data consistency
    dash_ord_sum = int(dash_agg["orders"].sum())
    dash_gmv_sum = float(dash_agg["gmv"].sum())
    deliv_gmv_sum = float(delivered["gmv"].sum())
    dash_sn_sum = float(dash_sn["night_store_cost"].sum())
    add_check("VAL-09", "Dashboard aggregates match delivered orders & store-nights",
              f"{n_deliv} & Rs.{deliv_gmv_sum:,.2f} & Rs.{expected_sn_cost:,.2f}",
              f"{dash_ord_sum} & Rs.{dash_gmv_sum:,.2f} & Rs.{dash_sn_sum:,.2f}",
              dash_ord_sum == n_deliv and abs(dash_gmv_sum - deliv_gmv_sum) < 0.05 and abs(dash_sn_sum - expected_sn_cost) < 0.01)

    val_df = pd.DataFrame(checks)
    val_df.to_csv(OUTPUTS_DIR / "validation_report.csv", index=False)
    print(val_df.to_string(index=False))
    assert (val_df["status"] == "PASS").all(), "Some validation checks failed!"
    return val_df


if __name__ == "__main__":
    run_validation()
