"""Experiment analysis (ITT at assigned-user level) for Zippto Night Owl."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from src.config import PROCESSED_DIR, RAW_DATA_DIR, OUTPUTS_DIR


def bootstrap_diff_ci(
    x_treat: np.ndarray,
    x_ctrl: np.ndarray,
    n_boot: int = 2000,
    seed: int = 42,
) -> tuple[float, float, float]:
    """Return (mean_diff, ci_low, ci_high) via vectorized bootstrap."""
    rng = np.random.default_rng(seed)
    n_t, n_c = len(x_treat), len(x_ctrl)
    # Chunked bootstrap to keep memory tiny
    diffs = np.empty(n_boot, dtype=np.float64)
    for i in range(n_boot):
        idx_t = rng.integers(0, n_t, size=n_t)
        idx_c = rng.integers(0, n_c, size=n_c)
        diffs[i] = x_treat[idx_t].mean() - x_ctrl[idx_c].mean()
    obs = float(x_treat.mean() - x_ctrl.mean())
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return obs, float(lo), float(hi)


def eval_metric(
    df_users: pd.DataFrame,
    col: str,
    label: str,
    is_proportion: bool = False,
) -> dict:
    t = df_users.loc[df_users["experiment_group"] == "free_delivery", col].to_numpy(dtype=np.float64)
    c = df_users.loc[df_users["experiment_group"] == "control", col].to_numpy(dtype=np.float64)
    t_mean, c_mean = float(t.mean()), float(c.mean())
    diff, ci_lo, ci_hi = bootstrap_diff_ci(t, c)
    lift_pct = (diff / c_mean * 100.0) if c_mean != 0 else np.nan
    t_stat, p_val = stats.ttest_ind(t, c, equal_var=False)
    _, mw_p = stats.mannwhitneyu(t, c, alternative="two-sided")
    return {
        "metric": label,
        "n_free_delivery": len(t),
        "n_control": len(c),
        "free_delivery_mean": round(t_mean, 6),
        "control_mean": round(c_mean, 6),
        "abs_diff": round(diff, 6),
        "ci_95_low": round(ci_lo, 6),
        "ci_95_high": round(ci_hi, 6),
        "rel_lift_pct": round(lift_pct, 2) if not np.isnan(lift_pct) else np.nan,
        "welch_p_value": float(p_val),
        "mann_whitney_p": float(mw_p),
        "stat_sig_5pct": bool(p_val < 0.05),
    }


def run_experiment_analysis() -> dict[str, pd.DataFrame]:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    delivered = pd.read_parquet(PROCESSED_DIR / "delivered_orders.parquet")
    customers = pd.read_csv(RAW_DATA_DIR / "customers.csv")
    exp = pd.read_csv(RAW_DATA_DIR / "experiment_assignment.csv")

    users = exp.merge(customers[["customer_id", "city", "signup_date"]], on="customer_id", how="left")

    # 1. Sample Ratio Mismatch (SRM)
    n_fd = int((users["experiment_group"] == "free_delivery").sum())
    n_ct = int((users["experiment_group"] == "control").sum())
    n_tot = len(users)
    chi2_srm, p_srm = stats.chisquare([n_fd, n_ct], f_exp=[n_tot / 2, n_tot / 2])
    srm_df = pd.DataFrame([{
        "free_delivery_users": n_fd,
        "control_users": n_ct,
        "total_users": n_tot,
        "free_delivery_share_pct": round(100.0 * n_fd / n_tot, 3),
        "chi2_srm": round(float(chi2_srm), 4),
        "p_value_srm": round(float(p_srm), 4),
        "srm_detected_p01": bool(p_srm < 0.01),
    }])

    # 2. Randomization balance: city + pre-launch behavior (Weeks 1-8)
    ct_city = pd.crosstab(users["city"], users["experiment_group"])
    chi2_city, p_city, _, _ = stats.chi2_contingency(ct_city)

    pre = delivered[~delivered["since_launch"]]
    pre_user = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
    )
    users = users.merge(pre_user, on="customer_id", how="left")
    users["pre_orders"] = users["pre_orders"].fillna(0.0)
    users["pre_gmv"] = users["pre_gmv"].fillna(0.0)
    users["pre_active"] = (users["pre_orders"] > 0).astype(float)

    balance_rows = [
        {
            "check": "City distribution (4 cities)",
            "free_delivery": f"{n_fd:,} users",
            "control": f"{n_ct:,} users",
            "test": "Chi-square",
            "p_value": round(float(p_city), 4),
            "balanced": bool(p_city >= 0.05),
        }
    ]
    for col, lbl in [
        ("pre_active", "Pre-launch active rate (W1-W8)"),
        ("pre_orders", "Pre-launch orders per user (W1-W8)"),
        ("pre_gmv", "Pre-launch GMV per user (W1-W8)"),
    ]:
        t = users.loc[users["experiment_group"] == "free_delivery", col]
        c = users.loc[users["experiment_group"] == "control", col]
        _, pv = stats.ttest_ind(t, c, equal_var=False)
        balance_rows.append({
            "check": lbl,
            "free_delivery": round(float(t.mean()), 4),
            "control": round(float(c.mean()), 4),
            "test": "Welch t-test",
            "p_value": round(float(pv), 4),
            "balanced": bool(pv >= 0.05),
        })
    balance_df = pd.DataFrame(balance_rows)

    # 3. Since-launch user-level ITT metrics (Weeks 9-16)
    sl = delivered[delivered["since_launch"]].copy()
    sl_night = sl[sl["is_night"]].copy()
    sl_day = sl[~sl["is_night"]].copy()

    u_all = sl.groupby("customer_id", as_index=False).agg(
        total_orders=("order_id", "count"),
        total_net_gmv=("net_gmv", "sum"),
        total_net_rev=("net_revenue", "sum"),
        total_cm_var=("cm_before_store", "sum"),
    )
    u_night = sl_night.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_net_gmv=("net_gmv", "sum"),
        night_net_rev=("net_revenue", "sum"),
        night_cm_var=("cm_before_store", "sum"),
        night_cm_post_store=("cm_order_level_only", "sum"),
    )
    u_day = sl_day.groupby("customer_id", as_index=False).agg(
        day_orders=("order_id", "count"),
    )

    users = users.merge(u_all, on="customer_id", how="left")
    users = users.merge(u_night, on="customer_id", how="left")
    users = users.merge(u_day, on="customer_id", how="left")
    fill_cols = [
        "total_orders", "total_net_gmv", "total_net_rev", "total_cm_var",
        "night_orders", "night_gmv", "night_net_gmv", "night_net_rev",
        "night_cm_var", "night_cm_post_store", "day_orders",
    ]
    users[fill_cols] = users[fill_cols].fillna(0.0)
    users["night_converted"] = (users["night_orders"] >= 1).astype(float)
    users["night_repeat_among_all"] = (users["night_orders"] >= 2).astype(float)

    itt_metrics = [
        eval_metric(users, "night_converted", "Night order rate (% of assigned users >=1 night order)"),
        eval_metric(users, "night_orders", "Night orders per assigned user"),
        eval_metric(users, "day_orders", "Day orders per assigned user (cannibalization check)"),
        eval_metric(users, "total_orders", "Total order frequency per assigned user (all hours)"),
        eval_metric(users, "night_net_rev", "Night net revenue per assigned user (INR)"),
        eval_metric(users, "night_cm_var", "Night variable CM per assigned user (before store cost, INR)"),
        eval_metric(users, "night_cm_post_store", "Night CM per assigned user (after allocated store cost, INR)"),
        eval_metric(users, "total_net_rev", "Total net revenue per assigned user (INR)"),
        eval_metric(users, "total_cm_var", "Total variable CM per assigned user (INR)"),
    ]

    # Order-level AOV among night orders (and user-level mean AOV among night buyers)
    night_buyers = users[users["night_orders"] > 0].copy()
    night_buyers["night_user_aov"] = night_buyers["night_gmv"] / night_buyers["night_orders"]
    itt_metrics.append(eval_metric(night_buyers, "night_user_aov", "Night AOV among night buyers (user-level mean, INR)"))

    # Order-level AOV across all night orders
    t_ord_aov = sl_night.loc[sl_night["experiment_group"] == "free_delivery", "gmv"].to_numpy(dtype=np.float64)
    c_ord_aov = sl_night.loc[sl_night["experiment_group"] == "control", "gmv"].to_numpy(dtype=np.float64)
    diff_aov, lo_aov, hi_aov = bootstrap_diff_ci(t_ord_aov, c_ord_aov, n_boot=1000)
    _, p_aov = stats.ttest_ind(t_ord_aov, c_ord_aov, equal_var=False)
    _, mw_aov = stats.mannwhitneyu(t_ord_aov, c_ord_aov, alternative="two-sided")
    itt_metrics.append({
        "metric": "Night AOV (order-level GMV, INR)",
        "n_free_delivery": len(t_ord_aov),
        "n_control": len(c_ord_aov),
        "free_delivery_mean": round(float(t_ord_aov.mean()), 2),
        "control_mean": round(float(c_ord_aov.mean()), 2),
        "abs_diff": round(diff_aov, 2),
        "ci_95_low": round(lo_aov, 2),
        "ci_95_high": round(hi_aov, 2),
        "rel_lift_pct": round(diff_aov / float(c_ord_aov.mean()) * 100.0, 2),
        "welch_p_value": float(p_aov),
        "mann_whitney_p": float(mw_aov),
        "stat_sig_5pct": bool(p_aov < 0.05),
    })

    results_df = pd.DataFrame(itt_metrics)

    # 4. Weekly treatment effects (Weeks 9-16) for novelty/decay check
    weekly_rows = []
    for wk in sorted(sl_night["week_num"].unique()):
        wk_orders = sl_night[sl_night["week_num"] == wk].groupby("customer_id", as_index=False).agg(
            wk_night_orders=("order_id", "count"),
            wk_night_cm_var=("cm_before_store", "sum"),
        )
        u_wk = users[["customer_id", "experiment_group"]].merge(wk_orders, on="customer_id", how="left")
        u_wk["wk_night_orders"] = u_wk["wk_night_orders"].fillna(0.0)
        u_wk["wk_night_cm_var"] = u_wk["wk_night_cm_var"].fillna(0.0)

        t_w = u_wk.loc[u_wk["experiment_group"] == "free_delivery", "wk_night_orders"].to_numpy()
        c_w = u_wk.loc[u_wk["experiment_group"] == "control", "wk_night_orders"].to_numpy()
        diff_w, lo_w, hi_w = bootstrap_diff_ci(t_w, c_w, n_boot=1000)
        _, p_w = stats.ttest_ind(t_w, c_w, equal_var=False)
        weekly_rows.append({
            "week_num": int(wk),
            "week_start_ist": sl_night.loc[sl_night["week_num"] == wk, "week_start_ist"].iloc[0],
            "free_delivery_orders_per_user": round(float(t_w.mean()), 5),
            "control_orders_per_user": round(float(c_w.mean()), 5),
            "abs_diff": round(diff_w, 5),
            "ci_95_low": round(lo_w, 5),
            "ci_95_high": round(hi_w, 5),
            "rel_lift_pct": round(diff_w / float(c_w.mean()) * 100.0, 2),
            "p_value": round(float(p_w), 6),
        })
    weekly_df = pd.DataFrame(weekly_rows)

    srm_df.to_csv(OUTPUTS_DIR / "experiment_srm.csv", index=False)
    balance_df.to_csv(OUTPUTS_DIR / "experiment_balance.csv", index=False)
    results_df.to_csv(OUTPUTS_DIR / "experiment_results.csv", index=False)
    weekly_df.to_csv(OUTPUTS_DIR / "experiment_weekly.csv", index=False)

    print("=== EXPERIMENT SRM ===")
    print(srm_df.to_string(index=False))
    print("\n=== RANDOMIZATION BALANCE ===")
    print(balance_df.to_string(index=False))
    print("\n=== EXPERIMENT ITT RESULTS ===")
    print(results_df[["metric", "free_delivery_mean", "control_mean", "abs_diff", "rel_lift_pct", "welch_p_value", "stat_sig_5pct"]].to_string(index=False))
    print("\n=== WEEKLY TREATMENT EFFECTS (NIGHT ORDERS / USER) ===")
    print(weekly_df.to_string(index=False))

    return {
        "srm": srm_df,
        "balance": balance_df,
        "results": results_df,
        "weekly": weekly_df,
    }


if __name__ == "__main__":
    run_experiment_analysis()
