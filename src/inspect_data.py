"""Comprehensive raw dataset inspection script for Zippto Night Owl."""
from pathlib import Path
import json
import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "1797833337810-zippto_night_owl_v1.1"


def main() -> None:
    print("=== FILE INVENTORY ===")
    for p in sorted(RAW_DIR.iterdir()):
        print(f"  {p.name}: {p.stat().st_size:,} bytes")

    orders = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    customers = pd.read_csv(RAW_DIR / "customers.csv")
    stores = pd.read_csv(RAW_DIR / "stores.csv")
    riders = pd.read_csv(RAW_DIR / "riders.csv")
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv")
    with open(RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)
    rider_costs = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")

    tables = {
        "orders": orders,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment_assignment": exp,
        "cost_rider_by_hour": rider_costs,
    }

    print("\n=== TABLE SCHEMAS & NULLS ===")
    for name, df in tables.items():
        print(f"\n--- {name} (rows={len(df):,}, cols={len(df.columns)}) ---")
        for col in df.columns:
            nulls = int(df[col].isna().sum())
            nunique = int(df[col].nunique(dropna=True))
            print(f"  {col:20s} dtype={str(df[col].dtype):10s} nulls={nulls:6d} nunique={nunique:7d}")

    print("\n=== ORDERS CATEGORICALS ===")
    for col in ["city", "status", "source_system", "is_test", "promo_code"]:
        print(f"\nValue counts for {col} (including NaN):")
        print(orders[col].value_counts(dropna=False).to_string())

    print("\n=== ORDERS NUMERIC SUMMARY ===")
    print(orders[["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]].describe().to_string())

    print("\n=== NEGATIVE OR EXTREME NUMERIC VALUES ===")
    print("gmv < 0:", int((orders["gmv"] < 0).sum()))
    print("gmv == 0:", int((orders["gmv"] == 0).sum()))
    print("discount < 0:", int((orders["discount"] < 0).sum()))
    print("delivery_fee < 0:", int((orders["delivery_fee"] < 0).sum()))
    print("promised_minutes <= 0:", int((orders["promised_minutes"] <= 0).sum()))
    print("delivered_minutes <= 0:", int((orders["delivered_minutes"] <= 0).sum()))
    print("delivered_minutes > 120:", int((orders["delivered_minutes"] > 120).sum()))

    print("\n=== REFUND ROWS BREAKDOWN ===")
    neg_gmv = orders[orders["gmv"] < 0]
    print("gmv < 0 by status:\n", neg_gmv["status"].value_counts(dropna=False).to_string())
    ref_rows = orders[orders["status"] == "REFUNDED"]
    print("status == REFUNDED count:", len(ref_rows))
    print("status == REFUNDED gmv summary:\n", ref_rows["gmv"].describe().to_string())
    print("status == REFUNDED discount/delivery_fee non-zero:",
          int((ref_rows["discount"] != 0).sum()), int((ref_rows["delivery_fee"] != 0).sum()))

    print("\n=== DUPLICATE & ORDER_ID PATTERNS ===")
    print("Exact full-row duplicates:", int(orders.duplicated().sum()))
    non_ref = orders[orders["status"] != "REFUNDED"]
    print("Non-refund rows:", len(non_ref), "unique order_id:", non_ref["order_id"].nunique())
    print("Non-refund duplicate order_id rows:", int(non_ref.duplicated(subset=["order_id"]).sum()))
    dup_ids = non_ref[non_ref.duplicated(subset=["order_id"], keep=False)].sort_values("order_id")
    print("Sample non-refund duplicate order_id rows (first 10):")
    print(dup_ids.head(10).to_string())

    # Check if any duplicate order_id has differing values across columns
    dup_exact_non_ref = non_ref.duplicated().sum()
    print("Exact full-row duplicates among non-refund rows:", int(dup_exact_non_ref))

    print("\n=== TIMESTAMP PATTERNS ===")
    has_z = orders["created_at"].astype(str).str.endswith("Z")
    has_t = orders["created_at"].astype(str).str.contains("T", regex=False)
    has_plus = orders["created_at"].astype(str).str.contains(r"\+", regex=True)
    print("created_at ends with Z:", int(has_z.sum()))
    print("created_at contains T:", int(has_t.sum()))
    print("created_at contains +:", int(has_plus.sum()))
    print("Cross-tab source_system vs ends_with_Z:")
    print(pd.crosstab(orders["source_system"].fillna("MISSING"), has_z).to_string())

    print("\n=== JOIN INTEGRITY ===")
    print("orders.customer_id not in customers:", int((~orders["customer_id"].isin(customers["customer_id"])).sum()))
    print("orders.store_id not in stores:", int((~orders["store_id"].isin(stores["store_id"])).sum()))
    print("orders.rider_id not in riders (non-null):", int((~orders["rider_id"].dropna().isin(riders["rider_id"])).sum()))
    print("customers vs experiment_assignment symmetric diff:",
          len(set(customers["customer_id"]) ^ set(exp["customer_id"])))
    print("customers duplicate customer_id:", int(customers["customer_id"].duplicated().sum()))
    print("exp duplicate customer_id:", int(exp["customer_id"].duplicated().sum()))
    print("exp group counts:\n", exp["experiment_group"].value_counts(dropna=False).to_string())
    print("exp assigned_at counts:\n", exp["assigned_at"].value_counts(dropna=False).to_string())


if __name__ == "__main__":
    main()
