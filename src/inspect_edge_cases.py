"""Deep-dive edge case inspection for Zippto Night Owl."""
from pathlib import Path
import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "1797833337810-zippto_night_owl_v1.1"


def main() -> None:
    orders = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    customers = pd.read_csv(RAW_DIR / "customers.csv")
    stores = pd.read_csv(RAW_DIR / "stores.csv")

    # 1. Exact city strings with repr
    print("=== CITY STRINGS (repr) ===")
    for val, cnt in orders["city"].value_counts(dropna=False).items():
        print(f"  {repr(val)}: {cnt}")

    # 2. Test orders vs missing customer_id
    test_orders = orders[orders["is_test"] == True]
    not_in_cust = orders[~orders["customer_id"].isin(customers["customer_id"])]
    print("\n=== TEST ORDERS ===")
    print("is_test==True count:", len(test_orders))
    print("customer_id not in customers count:", len(not_in_cust))
    print("Same index set?", test_orders.index.equals(not_in_cust.index))
    print("is_test==True by status:\n", test_orders["status"].value_counts().to_string())
    print("is_test==True duplicate order_id:", int(test_orders[test_orders["status"] != "REFUNDED"].duplicated("order_id").sum()))

    # 3. Parse timestamps to IST
    is_utc = orders["source_system"] == "legacy_pos"
    ts_ist = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]")
    ts_utc = pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True)
    ts_ist.loc[is_utc] = ts_utc.dt.tz_convert("Asia/Kolkata")
    ts_app = pd.to_datetime(orders.loc[~is_utc, "created_at"]).dt.tz_localize("Asia/Kolkata")
    ts_ist.loc[~is_utc] = ts_app
    orders["created_at_ist"] = ts_ist

    print("\n=== TIMESTAMP RANGE (IST) ===")
    print("min IST:", orders["created_at_ist"].min())
    print("max IST:", orders["created_at_ist"].max())
    print("null timestamps:", int(orders["created_at_ist"].isna().sum()))

    # 4. Canonical city
    city_map = {
        "Bengaluru": "Bengaluru",
        "bengaluru ": "Bengaluru",
        "Bangalore": "Bengaluru",
        "BLR": "Bengaluru",
        "Mumbai": "Mumbai",
        "Bombay": "Mumbai",
        "mumbai": "Mumbai",
        "Gurugram": "Gurugram",
        "Gurgaon": "Gurugram",
        "gurugram": "Gurugram",
        "Hyderabad": "Hyderabad",
        "hyderabad": "Hyderabad",
        "Hyd": "Hyderabad",
    }
    orders["city_clean"] = orders["city"].map(city_map)
    print("Unmapped cities:", int(orders["city_clean"].isna().sum()))

    # Check if store's city always matches order's city_clean
    m_store = orders.merge(stores, on="store_id", how="left", suffixes=("", "_store"))
    print("Order city_clean != store city:", int((m_store["city_clean"] != m_store["city_store"]).sum()))

    # 5. Check duplicate order_ids among non-refund rows AFTER normalizing ts_ist & city_clean
    non_ref = orders[orders["status"] != "REFUNDED"].copy()
    dups = non_ref[non_ref.duplicated(subset=["order_id"], keep=False)].sort_values("order_id")
    print("\n=== NON-REFUND DUPLICATE ORDER_IDS AFTER NORMALIZATION ===")
    print("Total duplicate rows (extra beyond first):", int(non_ref.duplicated(subset=["order_id"]).sum()))
    check_cols = ["customer_id", "store_id", "rider_id", "city_clean", "created_at_ist",
                  "status", "gmv", "discount", "delivery_fee", "promo_code",
                  "promised_minutes", "delivered_minutes", "is_test"]
    grouped = dups.groupby("order_id")[check_cols].nunique(dropna=False)
    any_diff = (grouped > 1).any(axis=1)
    print("Duplicate order_ids with ANY differing normalized column:", int(any_diff.sum()))

    # 6. Check REFUNDED rows: duplicates, linkage to non-refund orders, partial vs full refunds
    ref = orders[orders["status"] == "REFUNDED"].copy()
    print("\n=== REFUNDED ROWS ===")
    print("Total REFUNDED rows:", len(ref))
    print("Exact duplicate REFUNDED rows:", int(ref.duplicated().sum()))
    print("Duplicate order_id in REFUNDED rows:", int(ref.duplicated(subset=["order_id"]).sum()))
    ref_dups = ref[ref.duplicated(subset=["order_id"], keep=False)]
    print("Duplicate REFUNDED order_ids with differing normalized cols:",
          int((ref_dups.groupby("order_id")[check_cols].nunique(dropna=False) > 1).any(axis=1).sum()))

    ref_dedup = ref.drop_duplicates(subset=["order_id"])
    non_ref_dedup = non_ref.drop_duplicates(subset=["order_id"])
    ref_merged = ref_dedup.merge(
        non_ref_dedup[["order_id", "status", "gmv", "discount", "delivery_fee", "is_test", "created_at_ist"]],
        on="order_id", how="left", suffixes=("_ref", "_orig")
    )
    print("Refunds without matching non-refund order_id:", int(ref_merged["status_orig"].isna().sum()))
    print("Refunds by original order status:\n", ref_merged["status_orig"].value_counts(dropna=False).to_string())
    print("Refunds where orig is_test==True:", int((ref_merged["is_test_orig"] == True).sum()))
    ratio = (-ref_merged["gmv_ref"]) / ref_merged["gmv_orig"]
    print("Refund ratio (-gmv_ref / gmv_orig) summary:\n", ratio.describe().to_string())
    print("Full refunds (ratio ~ 1.0):", int((ratio > 0.999).sum()), "Partial refunds:", int((ratio <= 0.999).sum()))

    # 7. Check night orders before launch (2026-09-28 00:00 IST) vs since launch
    launch = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
    clean_deliv = non_ref_dedup[(~non_ref_dedup["is_test"]) & (non_ref_dedup["status"] == "DELIVERED")].copy()
    clean_deliv["is_night"] = clean_deliv["created_at_ist"].dt.hour < 4
    clean_deliv["since_launch"] = clean_deliv["created_at_ist"] >= launch
    print("\n=== DELIVERED ORDERS: NIGHT VS DAY, PRE-LAUNCH VS SINCE LAUNCH ===")
    print(pd.crosstab(clean_deliv["since_launch"], clean_deliv["is_night"], margins=True).to_string())

    # 8. Check night orders from non-night-enabled stores!
    clean_deliv = clean_deliv.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    print("\nNight orders by store night_enabled (since launch):")
    sl_night = clean_deliv[clean_deliv["since_launch"] & clean_deliv["is_night"]]
    print(sl_night["night_enabled"].value_counts(dropna=False).to_string())

    # 9. Check date span in weeks
    clean_deliv["week_start"] = (clean_deliv["created_at_ist"].dt.tz_localize(None)
                                 - pd.to_timedelta(clean_deliv["created_at_ist"].dt.dayofweek, unit="D")).dt.normalize()
    print("\n=== WEEKS COUNT ===")
    print("Unique weeks:", clean_deliv["week_start"].nunique())
    print(clean_deliv.groupby("week_start")["order_id"].count().to_string())


if __name__ == "__main__":
    main()
