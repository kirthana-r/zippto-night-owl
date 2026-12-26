# Dataset Documentation: Zippto Night Owl (v1.1)

Raw data files are stored locally under `data/1797833337810-zippto_night_owl_v1.1/` and are **never modified or overwritten**. Raw CSV/JSON files are excluded from Git tracking via `.gitignore`.

## Tables & Relationships

1. **`orders.csv`** (~340,249 raw rows across 16 weeks starting 2026-08-03)
   - Primary transaction log containing delivered, cancelled, and refunded rows (`status`), promo codes, GMV, discounts, delivery fees, promised vs. delivered minutes, `source_system`, and `is_test`.
   - Join keys: `customer_id -> customers.customer_id`, `store_id -> stores.store_id`, `rider_id -> riders.rider_id`.
   - Refund rows are separate negative rows linked by `order_id` with `status = 'REFUNDED'`.
   - Known data-quality issues audited and cleaned in `src/clean_data.py`: exact/order-level duplicates, inconsistent city spellings, mixed UTC (`Z` / `legacy_pos`) and IST timestamps, negative refund rows, test orders (`is_test == True`), invalid statuses/values, and unmatched/missing keys.

2. **`customers.csv`** (42,000 rows)
   - `customer_id` (PK), `city`, `signup_date`.

3. **`stores.csv`** (28 rows)
   - `store_id` (PK), `city`, `night_enabled` (`True`/`False`).
   - 7 stores per city (Bengaluru, Mumbai, Gurugram, Hyderabad); 4 `night_enabled = True` per city (16 night-enabled stores total).

4. **`riders.csv`** (240 rows)
   - `rider_id` (PK), `city`.

5. **`experiment_assignment.csv`** (42,000 rows)
   - `customer_id` (PK), `experiment_group` (`free_delivery` or `control`), `assigned_at`.

6. **`cost_sheet.json`**
   - `gross_margin_on_goods`: 0.22
   - `packaging_cost_per_order`: 7.0 INR
   - `night_store_cost_per_store_per_night_inr`: 2300.0 INR
   - Net revenue formula: `0.22 * (GMV - discount) + delivery_fee` (adjusted for refunds where applicable).

7. **`cost_rider_by_hour.csv`** (24 rows)
   - `hour` (0–23 IST), `rider_cost_per_order` (58 INR for hours 0–3, 42 INR for hours 4–5 and 22–23, 34 INR for hours 6–21).
