"""Bonus analysis: descriptive customer comparison and 4-week night demand forecast."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from src.config import PROCESSED_DIR, OUTPUTS_DIR


def run_customer_comparison(delivered: pd.DataFrame) -> pd.DataFrame:
    """Descriptive (non-causal) comparison of night-ordering vs day-only customers since launch."""
    sl = delivered[delivered["since_launch"]].copy()
    pre = delivered[~delivered["since_launch"]].copy()

    cust_sl = sl.groupby("customer_id", as_index=False).agg(
        night_orders=("is_night", "sum"),
        day_orders=("is_night", lambda s: int((~s).sum())),
        day_gmv=("gmv", lambda s: float(s[sl.loc[s.index, "is_night"] == False].sum())),
        day_net_gmv=("net_gmv", lambda s: float(s[sl.loc[s.index, "is_night"] == False].sum())),
        day_cm=("cm_before_store", lambda s: float(s[sl.loc[s.index, "is_night"] == False].sum())),
    )
    cust_pre = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
    )
    cust = cust_sl.merge(cust_pre, on="customer_id", how="left")
    cust[["pre_orders", "pre_gmv"]] = cust[["pre_orders", "pre_gmv"]].fillna(0.0)
    cust["segment"] = np.where(cust["night_orders"] >= 1, "Night-Ordering Customers", "Day-Only Customers")

    rows = []
    for seg, grp in cust.groupby("segment"):
        n_cust = len(grp)
        day_ord_tot = int(grp["day_orders"].sum())
        rows.append({
            "segment": seg,
            "customers": n_cust,
            "avg_day_orders_since_launch": round(float(grp["day_orders"].mean()), 3),
            "avg_day_aov_inr": round(float(grp["day_gmv"].sum() / day_ord_tot), 2) if day_ord_tot > 0 else 0.0,
            "avg_day_net_gmv_per_cust": round(float(grp["day_net_gmv"].mean()), 2),
            "avg_day_cm_per_cust": round(float(grp["day_cm"].mean()), 2),
            "avg_pre_launch_orders": round(float(grp["pre_orders"].mean()), 3),
            "avg_pre_launch_gmv": round(float(grp["pre_gmv"].mean()), 2),
            "note": "Descriptive comparison only (non-causal; self-selected segments)",
        })
    comp_df = pd.DataFrame(rows)
    comp_df.to_csv(OUTPUTS_DIR / "customer_day_comparison.csv", index=False)
    print("=== DESCRIPTIVE CUSTOMER COMPARISON (NON-CAUSAL) ===")
    print(comp_df.drop(columns=["note"]).to_string(index=False))
    return comp_df


def _build_design_matrix(dates: pd.Series, t0: pd.Timestamp) -> pd.DataFrame:
    dt = pd.to_datetime(dates)
    t = (dt - t0).dt.days.astype(float)
    dow = dt.dt.day_of_week
    X = pd.DataFrame({"const": 1.0, "trend": t}, index=dates.index)
    for d in range(1, 7):
        X[f"dow_{d}"] = (dow == d).astype(float)
    return X


def _fit_ols_predict(
    X_train: pd.DataFrame, y_train: np.ndarray, X_new: pd.DataFrame, alpha: float = 0.05
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact OLS fit and prediction intervals using numpy + scipy.stats.t."""
    X_tr = X_train.to_numpy(dtype=np.float64)
    X_nw = X_new.to_numpy(dtype=np.float64)
    n, p = X_tr.shape
    XtX_inv = np.linalg.pinv(X_tr.T @ X_tr)
    beta = XtX_inv @ (X_tr.T @ y_train)
    resid = y_train - X_tr @ beta
    s2 = float((resid @ resid) / (n - p))
    y_hat = X_nw @ beta
    # Prediction variance: s^2 * (1 + x^T (X^T X)^-1 x)
    lev = np.sum((X_nw @ XtX_inv) * X_nw, axis=1)
    se_pred = np.sqrt(s2 * (1.0 + lev))
    t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df=n - p))
    return y_hat, y_hat - t_crit * se_pred, y_hat + t_crit * se_pred


def run_night_forecast(delivered: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Backtest on Weeks 15-16 (14 days) and forecast Weeks 17-20 (28 days) with 95% PIs."""
    sl_night = delivered[delivered["since_launch"] & delivered["is_night"]].copy()
    daily = (
        sl_night.groupby("date_ist", as_index=False)
        .agg(night_orders=("order_id", "count"))
        .sort_values("date_ist")
        .reset_index(drop=True)
    )
    daily["date"] = pd.to_datetime(daily["date_ist"])
    t0 = daily["date"].min()

    # Backtest: train first 42 days (W9-W14), test last 14 days (W15-W16)
    train = daily.iloc[:42].copy()
    test = daily.iloc[42:].copy()

    X_train = _build_design_matrix(train["date"], t0)
    X_test = _build_design_matrix(test["date"], t0)
    y_hat_bt, lo_bt, hi_bt = _fit_ols_predict(X_train, train["night_orders"].to_numpy(dtype=np.float64), X_test)

    test["predicted"] = y_hat_bt
    test["pi_95_low"] = lo_bt
    test["pi_95_high"] = hi_bt
    test["abs_err"] = (test["night_orders"] - test["predicted"]).abs()
    test["ape_pct"] = 100.0 * test["abs_err"] / test["night_orders"]
    test["in_pi_95"] = (test["night_orders"] >= test["pi_95_low"]) & (test["night_orders"] <= test["pi_95_high"])

    bt_summary = pd.DataFrame([{
        "train_days": len(train),
        "test_days": len(test),
        "mae_orders_per_day": round(float(test["abs_err"].mean()), 2),
        "rmse_orders_per_day": round(float(np.sqrt((test["abs_err"] ** 2).mean())), 2),
        "mape_pct": round(float(test["ape_pct"].mean()), 2),
        "pi_95_coverage_pct": round(100.0 * float(test["in_pi_95"].mean()), 1),
    }])

    # Full fit on all 56 days -> forecast next 28 days (Weeks 17-20)
    X_full = _build_design_matrix(daily["date"], t0)
    y_full = daily["night_orders"].to_numpy(dtype=np.float64)
    y_hist, lo_hist, hi_hist = _fit_ols_predict(X_full, y_full, X_full)

    hist_df = pd.DataFrame({
        "date_ist": daily["date_ist"],
        "period_type": "Actual",
        "actual_orders": daily["night_orders"],
        "forecast_orders": np.round(y_hist, 1),
        "pi_95_low": np.round(lo_hist, 1),
        "pi_95_high": np.round(hi_hist, 1),
    })

    future_dates = pd.date_range(daily["date"].max() + pd.Timedelta(days=1), periods=28, freq="D")
    future_s = pd.Series(future_dates)
    X_fut = _build_design_matrix(future_s, t0)
    y_fut, lo_fut, hi_fut = _fit_ols_predict(X_full, y_full, X_fut)

    fut_df = pd.DataFrame({
        "date_ist": future_dates.strftime("%Y-%m-%d"),
        "period_type": "Forecast",
        "actual_orders": np.nan,
        "forecast_orders": np.round(y_fut, 1),
        "pi_95_low": np.round(np.maximum(0.0, lo_fut), 1),
        "pi_95_high": np.round(hi_fut, 1),
    })

    forecast_df = pd.concat([hist_df, fut_df], ignore_index=True)
    forecast_df.to_csv(OUTPUTS_DIR / "night_demand_forecast.csv", index=False)
    bt_summary.to_csv(OUTPUTS_DIR / "forecast_backtest_summary.csv", index=False)

    print("\n=== FORECAST BACKTEST (W15-W16) ===")
    print(bt_summary.to_string(index=False))
    print("\n=== 4-WEEK FORECAST TOTAL (W17-W20) ===")
    print(f"  Forecasted 28-day total: {fut_df['forecast_orders'].sum():,.0f} orders "
          f"(95% PI: {fut_df['pi_95_low'].sum():,.0f} - {fut_df['pi_95_high'].sum():,.0f})")

    return forecast_df, bt_summary


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    delivered = pd.read_parquet(PROCESSED_DIR / "delivered_orders.parquet")
    run_customer_comparison(delivered)
    run_night_forecast(delivered)


if __name__ == "__main__":
    main()
