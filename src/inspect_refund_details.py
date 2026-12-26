"""Check refund linkage, refund ratios, and impact on net revenue."""
from pathlib import Path
import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "1797833337810-zippto_night_owl_v1.1"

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

non_ref = orders[orders["status"] != "REFUNDED"].drop_duplicates(subset=["order_id"]).copy()
ref = orders[orders["status"] == "REFUNDED"].copy()
print("REFUNDED raw rows:", len(ref))
ref_dedup = ref.drop_duplicates(subset=["order_id"]).copy()
print("REFUNDED deduped rows:", len(ref_dedup), "removed:", len(ref) - len(ref_dedup))

ref_dedup["base_order_id"] = ref_dedup["order_id"].str.replace(r"-R$", "", regex=True)
m = ref_dedup.merge(non_ref, left_on="base_order_id", right_on="order_id", how="left", suffixes=("_ref", "_orig"))
print("Unmatched base_order_id:", int(m["status_orig"].isna().sum()))
print("Matched orig status:\n", m["status_orig"].value_counts(dropna=False).to_string())
print("Matched orig is_test:\n", m["is_test_orig"].value_counts(dropna=False).to_string())

ratio = (-m["gmv_ref"]) / m["gmv_orig"]
print("Refund ratio (-gmv_ref / gmv_orig):\n", ratio.describe().to_string())
print("Night vs Day refund count & avg refund_gmv (since launch):")
launch = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
m_sl = m[m["created_at_ist_orig"] >= launch].copy()
m_sl["is_night"] = m_sl["created_at_ist_orig"].dt.hour < 4
print(m_sl.groupby("is_night")["gmv_ref"].agg(["count", "sum", "mean"]).to_string())
