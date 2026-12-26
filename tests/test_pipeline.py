"""Pytest suite for Zippto Night Owl analytical pipeline."""
from pathlib import Path
import pandas as pd

from src.config import OUTPUTS_DIR, PROCESSED_DIR, REPORTS_DIR
from src.validate import run_validation


def test_validation_suite_all_pass():
    val_df = run_validation()
    assert (val_df["status"] == "PASS").all()


def test_mandatory_outputs_exist():
    required_outputs = [
        OUTPUTS_DIR / "business_answers.csv",
        OUTPUTS_DIR / "data_quality_report.csv",
        OUTPUTS_DIR / "validation_report.csv",
        OUTPUTS_DIR / "ue_by_daypart.csv",
        OUTPUTS_DIR / "ue_by_city.csv",
        OUTPUTS_DIR / "ue_by_hour.csv",
        OUTPUTS_DIR / "experiment_srm.csv",
        OUTPUTS_DIR / "experiment_balance.csv",
        OUTPUTS_DIR / "experiment_results.csv",
        OUTPUTS_DIR / "experiment_weekly.csv",
        OUTPUTS_DIR / "night_demand_forecast.csv",
        OUTPUTS_DIR / "forecast_backtest_summary.csv",
        REPORTS_DIR / "cfo_decision_memo.pdf",
        REPORTS_DIR / "zippto_final_report.pdf",
    ]
    for p in required_outputs:
        assert p.exists(), f"Missing required deliverable: {p}"
        assert p.stat().st_size > 0, f"Empty deliverable: {p}"


def test_business_answers_count():
    ans = pd.read_csv(OUTPUTS_DIR / "business_answers.csv")
    assert len(ans) == 12
    assert (ans["validation_status"] == "PASS").all()


def test_no_pii_in_dashboard_outputs():
    for fname in ["dashboard_agg_orders.csv", "dashboard_agg_store_nights.csv", "dashboard_repeat_summary.csv"]:
        df = pd.read_csv(OUTPUTS_DIR / fname)
        assert "customer_id" not in df.columns
        assert "order_id" not in df.columns
