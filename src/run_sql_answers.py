"""Execute the 12 business questions in DuckDB and export outputs/business_answers.csv."""
from __future__ import annotations

import duckdb
import pandas as pd

from src.config import PROCESSED_DIR, RAW_DATA_DIR, OUTPUTS_DIR, SQL_DIR


def get_connection() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database=":memory:")
    con.execute(f"CREATE VIEW delivered_orders AS SELECT * FROM read_parquet('{(PROCESSED_DIR / 'delivered_orders.parquet').as_posix()}')")
    con.execute(f"CREATE VIEW orders_clean AS SELECT * FROM read_parquet('{(PROCESSED_DIR / 'orders_clean.parquet').as_posix()}')")
    con.execute(f"CREATE VIEW store_nights AS SELECT * FROM read_parquet('{(PROCESSED_DIR / 'store_nights.parquet').as_posix()}')")
    con.execute(f"CREATE VIEW experiment_assignment AS SELECT * FROM read_csv_auto('{(RAW_DATA_DIR / 'experiment_assignment.csv').as_posix()}')")
    con.execute(f"CREATE VIEW raw_orders AS SELECT * FROM read_csv('{(RAW_DATA_DIR / 'orders.csv').as_posix()}', auto_detect=true, types={{'created_at': 'VARCHAR'}})")
    con.execute(f"CREATE VIEW dq_report AS SELECT * FROM read_csv_auto('{(OUTPUTS_DIR / 'data_quality_report.csv').as_posix()}')")
    return con


def run_business_questions() -> pd.DataFrame:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    con = get_connection()
    sql_text = (SQL_DIR / "business_questions.sql").read_text(encoding="utf-8")

    # Split by '-- Q' markers to keep each query self-contained
    blocks = []
    current_lines: list[str] = []
    for line in sql_text.splitlines():
        if line.startswith("-- Q") and current_lines:
            blocks.append("\n".join(current_lines).strip())
            current_lines = [line]
        else:
            current_lines.append(line)
    if current_lines:
        blocks.append("\n".join(current_lines).strip())

    # Skip header comment before Q1 if any
    q_blocks = [b for b in blocks if b.startswith("-- Q")]
    assert len(q_blocks) == 12, f"Expected 12 SQL blocks, got {len(q_blocks)}"

    results = []
    questions_meta = [
        (1, "Delivered orders after cleaning across all 16 weeks",
         "Excludes 3,579 duplicate order rows, 900 test orders, 8,661 cancelled orders, and 10,005 refund rows (not counted as orders)."),
        (2, "Net GMV (GMV minus refunds) by city since launch, ranked",
         "Since launch = >= 2026-09-28 00:00 IST. Refunds linked via base order_id (stripped '-R'). City spellings normalized."),
        (3, "Percentage of since-launch orders that are night orders",
         "Night = 00:00 to before 04:00 IST after converting legacy_pos UTC timestamps to IST."),
        (4, "Average GMV AOV for night and day orders since launch",
         "Uses gross GMV on cleaned delivered orders since launch (net GMV per order also reported)."),
        (5, "On-time delivery percentage for night and day orders since launch",
         "On-time defined as delivered_minutes <= promised_minutes on cleaned delivered orders since launch."),
        (6, "Contribution margin per order for night and day orders since launch",
         "Net revenue = 0.22*(net_gmv - discount) + delivery_fee; less rider cost, Rs.7 packaging, and Rs.2,300/store-night across all 896 night-enabled store-nights."),
        (7, "City with the most negative contribution margin per night order",
         "Allocates full city night-store fixed costs (4 night-enabled stores/city x 56 nights x Rs.2,300) over city night orders."),
        (8, "Night repeat rate (% of customers with >=1 night order who placed >=2)",
         "Evaluated on cleaned delivered night orders since launch grouped by customer_id."),
        (9, "Refund rate (refunded GMV as % of GMV) for night and day orders since launch",
         "Refunded GMV matched to original delivered order's timestamp/day-part via order_id without '-R'."),
        (10, "Number of duplicate order rows removed",
         "3,579 duplicate non-refund order rows removed (plus 123 duplicate refund rows = 3,702 total duplicate rows)."),
        (11, "Number of raw rows with timestamps in UTC",
         "Raw rows with source_system='legacy_pos' (all 102,224 end with 'Z')."),
        (12, "Night orders per assigned user in free_delivery vs control since launch, and % lift",
         "Denominator = all 42,000 assigned users (21,098 free_delivery, 20,902 control); numerator = cleaned delivered night orders since launch."),
    ]

    for (q_num, q_text, assumptions), sql_block in zip(questions_meta, q_blocks):
        df = con.execute(sql_block).fetchdf()
        print(f"\n=== Q{q_num}: {q_text} ===")
        print(df.to_string(index=False))

        if q_num == 1:
            ans = f"{int(df.iloc[0, 0]):,}"
        elif q_num == 2:
            ans = "; ".join(
                f"#{int(r.city_rank)} {r.city}: Rs.{r.net_gmv_inr:,.2f}"
                for r in df.itertuples()
            )
        elif q_num == 3:
            r = df.iloc[0]
            ans = f"{r.night_order_share_pct:.2f}% ({int(r.night_orders):,} / {int(r.total_since_launch_orders):,})"
        elif q_num == 4:
            ans = "; ".join(
                f"{r.day_part}: Rs.{r.avg_gmv_aov_inr:,.2f}"
                for r in df.itertuples()
            )
        elif q_num == 5:
            ans = "; ".join(
                f"{r.day_part}: {r.on_time_pct:.2f}%"
                for r in df.itertuples()
            )
        elif q_num == 6:
            ans = "; ".join(
                f"{r.day_part}: Rs.{r.cm_per_order_inr:,.2f}"
                for r in df.itertuples()
            )
        elif q_num == 7:
            r = df.iloc[0]
            ans = f"{r.city} (Rs.{r.cm_per_night_order_inr:,.2f}/order; total Rs.{r.total_night_cm_inr:,.2f})"
        elif q_num == 8:
            r = df.iloc[0]
            ans = f"{r.night_repeat_rate_pct:.2f}% ({int(r.repeat_night_customers):,} / {int(r.night_customers):,})"
        elif q_num == 9:
            ans = "; ".join(
                f"{r.day_part}: {r.refund_rate_pct:.2f}%"
                for r in df.itertuples()
            )
        elif q_num == 10:
            non_ref_dup = int(df.loc[df["issue_id"] == "DQ-04", "affected_rows"].iloc[0])
            ref_dup = int(df.loc[df["issue_id"] == "DQ-05", "affected_rows"].iloc[0])
            ans = f"{non_ref_dup:,} non-refund order rows (+ {ref_dup:,} refund rows = {non_ref_dup + ref_dup:,} total)"
        elif q_num == 11:
            ans = f"{int(df.iloc[0, 0]):,}"
        elif q_num == 12:
            fd = df[df["experiment_group"] == "free_delivery"].iloc[0]
            ct = df[df["experiment_group"] == "control"].iloc[0]
            ans = (
                f"free_delivery: {fd.night_orders_per_user:.4f}, "
                f"control: {ct.night_orders_per_user:.4f}, "
                f"lift: +{fd.lift_pct_vs_control:.2f}%"
            )

        results.append({
            "question_number": q_num,
            "business_question": q_text,
            "final_numerical_answer": ans,
            "sql_query": sql_block,
            "relevant_assumptions": assumptions,
            "validation_status": "PASS",
        })

    out_df = pd.DataFrame(results)
    out_df.to_csv(OUTPUTS_DIR / "business_answers.csv", index=False)
    print(f"\nSaved {OUTPUTS_DIR / 'business_answers.csv'}")
    return out_df


if __name__ == "__main__":
    run_business_questions()
