"""Inspect REFUNDED order_id patterns and differing duplicate order_ids."""
from pathlib import Path
import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "1797833337810-zippto_night_owl_v1.1"


def main() -> None:
    orders = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    is_utc = orders["source_system"] == "legacy_pos"
    ts_ist = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]")
    ts_ist.loc[is_utc] = pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
    ts_ist.loc[~is_utc] = pd.to_datetime(orders.loc[~is_utc, "created_at"]).dt.tz_localize("Asia/Kolkata")
    orders["created_at_ist"] = ts_ist

    city_map = {
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai",
        "gurugram": "Gurugram", "gurgaon": "Gurugram",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    }
    orders["city_clean"] = orders["city"].str.strip().str.lower().map(city_map)

    print("=== SAMPLE REFUNDED ROWS ===")
    ref = orders[orders["status"] == "REFUNDED"]
    print(ref.head(10).to_string())
    print("Sample REFUNDED order_ids:", ref["order_id"].head(10).tolist())
    # Check if stripping suffix matches non-refund order_ids
    non_ref_ids = set(orders.loc[orders["status"] != "REFUNDED", "order_id"])
    ref_ids = set(ref["order_id"])
    print("Exact overlap ref_ids & non_ref_ids:", len(ref_ids & non_ref_ids))
    # Check if ref_id has -R or _R
    print("Any ref order_id len != 8:", int((ref["order_id"].str.len() != 8).sum()))
    print("Any non-ref order_id len != 8:", int((orders.loc[orders["status"] != "REFUNDED", "order_id"].str.len() != 8).sum()))

    # Check if REFUNDED rows share (customer_id, store_id, date) with DELIVERED rows
    deliv = orders[orders["status"] == "DELIVERED"].copy()
    ref_c = ref.copy()
    ref_c["date_ist"] = ref_c["created_at_ist"].dt.date
    deliv["date_ist"] = deliv["created_at_ist"].dt.date
    m = ref_c.merge(deliv, on=["customer_id", "store_id", "date_ist"], suffixes=("_ref", "_deliv"))
    print("REFUNDED matched to DELIVERED on (customer_id, store_id, date_ist):", len(m))
    if len(m) > 0:
        print(m[["order_id_ref", "order_id_deliv", "gmv_ref", "gmv_deliv", "created_at_ist_ref", "created_at_ist_deliv"]].head(10).to_string())

    print("\n=== DIFFERING DUPLICATE NON-REFUND ORDER_IDS ===")
    non_ref = orders[orders["status"] != "REFUNDED"].copy()
    dups = non_ref[non_ref.duplicated(subset=["order_id"], keep=False)].sort_values("order_id")
    check_cols = ["customer_id", "store_id", "rider_id", "city_clean", "created_at_ist",
                  "status", "gmv", "discount", "delivery_fee", "promo_code",
                  "promised_minutes", "delivered_minutes", "is_test"]
    for col in check_cols:
        n_diff = int((dups.groupby("order_id")[col].nunique(dropna=False) > 1).sum())
        if n_diff > 0:
            print(f"  Column '{col}' differs in {n_diff} duplicate order_ids")
    # Print 5 differing duplicate pairs
    grouped = dups.groupby("order_id")[check_cols].nunique(dropna=False)
    diff_ids = grouped[(grouped > 1).any(axis=1)].index[:5]
    print(dups[dups["order_id"].isin(diff_ids)].to_string())

    print("\n=== ORDERS ON 2026-11-23 IST ===")
    nov23 = orders[orders["created_at_ist"] >= "2026-11-23 00:00:00+05:30"]
    print("Count on 2026-11-23 IST:", len(nov23))
    print(nov23[["order_id", "source_system", "created_at", "created_at_ist", "status"]].head(10).to_string())


if __name__ == "__main__":
    main()
