"""Generate CFO Decision Memo (1-page PDF) and Final Technical Report PDF using ReportLab."""
from __future__ import annotations

import html
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.config import OUTPUTS_DIR, REPORTS_DIR


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("TitleCustom", parent=base["Heading1"], fontSize=16, leading=20, textColor=colors.HexColor("#1B365D"), spaceAfter=4),
        "subtitle": ParagraphStyle("SubCustom", parent=base["Normal"], fontSize=9.5, leading=12, textColor=colors.HexColor("#4A5568"), spaceAfter=8),
        "h2": ParagraphStyle("H2Custom", parent=base["Heading2"], fontSize=11.5, leading=14, textColor=colors.HexColor("#1B365D"), spaceBefore=7, spaceAfter=3),
        "h3": ParagraphStyle("H3Custom", parent=base["Heading3"], fontSize=10, leading=13, textColor=colors.HexColor("#2C5282"), spaceBefore=5, spaceAfter=2),
        "body": ParagraphStyle("BodyCustom", parent=base["Normal"], fontSize=8.8, leading=11.8, spaceAfter=4),
        "bullet": ParagraphStyle("BulletCustom", parent=base["Normal"], fontSize=8.6, leading=11.4, leftIndent=10, spaceAfter=2.5),
        "code": ParagraphStyle("CodeCustom", parent=base["Code"], fontSize=7.2, leading=9.2, backColor=colors.HexColor("#F7FAFC"), leftIndent=6, rightIndent=6, spaceAfter=4),
        "tbl": ParagraphStyle("TblCustom", parent=base["Normal"], fontSize=7.6, leading=9.6),
    }


def _styled_table(data: list[list], col_widths=None, header_bg="#1B365D") -> Table:
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7.8),
        ("FONTSIZE", (0, 1), (-1, -1), 7.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def build_cfo_memo(out_path: str) -> None:
    """Build strictly 1-page CFO Decision Memo PDF."""
    s = _styles()
    doc = SimpleDocTemplate(
        out_path, pagesize=A4,
        leftMargin=14 * mm, rightMargin=14 * mm, topMargin=11 * mm, bottomMargin=11 * mm,
    )
    story = [
        Paragraph("ZIPPTO NIGHT OWL — CFO DECISION MEMO", s["title"]),
        Paragraph("To: Chief Financial Officer | From: Senior Data & Analytics Lead | Date: December 2026 | Scope: Weeks 1–16 (Launch: 28 Sep 2026)", s["subtitle"]),
        Paragraph("<b>RECOMMENDATION: MODIFY NIGHT DELIVERY — Exit Hyderabad &amp; Gurugram; End Free-Delivery Subsidy; Optimize Bengaluru &amp; Mumbai</b>", s["h2"]),
        Paragraph(
            "Night delivery (00:00–04:00 IST) generated 29,343 delivered orders (16.89% of post-launch volume) and an 85.72% repeat rate, "
            "with superior reliability (80.31% on-time vs. 66.58% day). However, <b>night delivery is contribution-margin negative at -Rs.24.36/order "
            "(-Rs.714,893 total loss over 8 weeks)</b>, and the free-delivery subsidy eroded margin (-33.13% variable CM/user) while its order lift "
            "decayed from +36.57% in Week 9 to -0.03% by Week 16. Blanket expansion or continuation is financially unjustified; we recommend targeted modification.",
            s["body"],
        ),
        Paragraph("<b>1. Three Strongest Pieces of Numerical Evidence</b>", s["h2"]),
        Paragraph("• <b>Negative Unit Economics Driven by Fixed Store-Night Overhead:</b> Variable CM per night order is +Rs.45.87 (Rs.110.87 net rev − Rs.58.00 rider − Rs.7.00 packaging), requiring <b>50.1 orders/store-night</b> to cover the Rs.2,300/store-night fixed cost. Actual volume averaged 32.75 orders/store-night (Rs.70.23 fixed cost/order), yielding <b>-Rs.24.36 CM/order</b> vs. +Rs.94.88/order for day.", s["bullet"]),
        Paragraph("• <b>Severe City Divergence:</b> Hyderabad (-Rs.54.67/order; -Rs.276,700) and Gurugram (-Rs.53.49/order; -Rs.280,222) account for <b>77.9% of total night losses</b> at ~23 orders/store-night. Bengaluru (-Rs.4.69/order; 45.0 orders/store-night) is near break-even, and Mumbai (-Rs.12.34/order; 40.1 orders/store-night) is recoverable.", s["bullet"]),
        Paragraph("• <b>Free-Delivery Experiment Failed Commercial Viability:</b> Across 42,000 assigned users (no SRM, p=0.339), free delivery lifted night orders/user by +14.85% (0.7467 vs 0.6501, p=1.66e-10) but had <b>no significant effect on new buyer conversion</b> (21.53% vs 21.18%, p=0.377) or AOV (Rs.475.54 vs Rs.474.54, p=0.707), decayed to <b>-0.03% by Week 16 (p=0.994)</b>, and cut night variable CM/user by <b>-33.13%</b> (Rs.25.71 vs Rs.38.44, p=7.31e-54).", s["bullet"]),
    ]

    summary_tbl = _styled_table([
        ["Segment / City (Since Launch)", "Orders", "Orders / Store-Night", "Var. CM / Order", "Post-Store CM / Order", "Total Night CM (8 Wks)"],
        ["Night — Bengaluru (4 stores)", "10,070", "45.0", "+Rs.46.47", "-Rs.4.69", "-Rs.47,253"],
        ["Night — Mumbai (4 stores)", "8,973", "40.1", "+Rs.45.08", "-Rs.12.34", "-Rs.110,718"],
        ["Night — Gurugram (4 stores)", "5,239", "23.4", "+Rs.44.85", "-Rs.53.49", "-Rs.280,222"],
        ["Night — Hyderabad (4 stores)", "5,061", "22.6", "+Rs.47.12", "-Rs.54.67", "-Rs.276,700"],
        ["All Night vs. Day Benchmark", "29,343 vs 144,383", "32.75 (Night)", "+Rs.45.87 vs +Rs.94.88", "-Rs.24.36 vs +Rs.94.88", "-Rs.714,893 vs +Rs.13.70M"],
    ], col_widths=[44 * mm, 26 * mm, 26 * mm, 26 * mm, 28 * mm, 32 * mm])
    story.append(Spacer(1, 2 * mm))
    story.append(summary_tbl)

    story.extend([
        Paragraph("<b>2. Financial Implications, Risks &amp; Limitations</b>", s["h2"]),
        Paragraph("• <b>Run-Rate Impact:</b> Status quo burns Rs.714.9k per 8 weeks (~Rs.4.65M annualized). Exiting Hyderabad &amp; Gurugram saves Rs.556.9k/8 weeks (~Rs.3.62M/yr) immediately. Ending the Rs.25 free-delivery waiver recovers ~Rs.12.73/assigned user in variable CM.", s["bullet"]),
        Paragraph("• <b>Risks &amp; Limitations:</b> (1) No app-session exposure log prevents separating pure awareness from intent; (2) Minor pre-launch active-rate imbalance (86.82% vs 85.77%, p=0.0017) slightly favors treatment; (3) Refund rate is higher at night (2.72% vs 1.81% day); under 100% refund-cost absorption, night CM worsens by ~Rs.10/order; (4) 4-week forecast projects 13,433 night orders (~30.0/store-night), confirming organic growth alone will not reach the 50.1 break-even.", s["bullet"]),
        Paragraph("<b>3. Recommended Next Steps (Next 30–60 Days)</b>", s["h2"]),
        Paragraph("1. <b>Pause night operations</b> in Hyderabad &amp; Gurugram (8 stores) to stop 78% of night losses immediately.<br/>"
                  "2. <b>Discontinue blanket free night delivery</b>; reinstate Rs.25 delivery fee or restrict free delivery to baskets &ge; Rs.600.<br/>"
                  "3. <b>Concentrate night hours</b> in top Bengaluru &amp; Mumbai stores (or consolidate to 2 stores/city) to lift utilization above 50 orders/store-night, and audit night-specific refund drivers (2.72% vs 1.81%).", s["bullet"]),
    ])
    doc.build(story)


def build_final_report(
    out_path: str,
    dashboard_url: str = "https://zippto-night-owl-application.streamlit.app/",
    repo_url: str = "https://github.com/kirthana-r/zippto-night-owl",
) -> None:
    """Build comprehensive multi-page Final Report PDF."""
    s = _styles()
    doc = SimpleDocTemplate(
        out_path, pagesize=A4,
        leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
    )

    dq = pd.read_csv(OUTPUTS_DIR / "data_quality_report.csv")
    ans = pd.read_csv(OUTPUTS_DIR / "business_answers.csv")
    ue_dp = pd.read_csv(OUTPUTS_DIR / "ue_by_daypart.csv")
    ue_city = pd.read_csv(OUTPUTS_DIR / "ue_by_city.csv")
    exp_res = pd.read_csv(OUTPUTS_DIR / "experiment_results.csv")
    exp_wk = pd.read_csv(OUTPUTS_DIR / "experiment_weekly.csv")
    cust_comp = pd.read_csv(OUTPUTS_DIR / "customer_day_comparison.csv")
    bt = pd.read_csv(OUTPUTS_DIR / "forecast_backtest_summary.csv")

    story = [
        Paragraph("ZIPPTO NIGHT OWL — FINAL ANALYTICS REPORT", s["title"]),
        Paragraph("Autonomous End-to-End Analytics, Experimentation &amp; Unit Economics Assessment | 16 Weeks (2026-08-03 to 2026-11-22 IST)", s["subtitle"]),
        Paragraph(f"<b>Dashboard:</b> {dashboard_url} | <b>Repository:</b> {repo_url}", s["body"]),

        Paragraph("<b>1. Executive Summary</b>", s["h2"]),
        Paragraph(
            "Zippto launched Night Owl delivery (00:00–04:00 IST) in Week 9 (28 Sep 2026) across 16 night-enabled stores (4 per city). "
            "Across 16 weeks, we audited 340,249 raw order rows into 316,981 cleaned delivered orders (173,726 since launch; 29,343 night orders, 16.89% share). "
            "While night delivery achieved strong repeat usage (85.72% repeat rate) and 80.31% on-time delivery, it is <b>contribution-margin negative at -Rs.24.36/order (-Rs.714,893 total)</b> "
            "because 32.75 orders/store-night falls short of the 50.1 orders/store-night break-even required to cover the Rs.2,300/store-night fixed cost. "
            "Furthermore, the free-delivery experiment (+14.85% lift in night orders/user) suffered severe novelty decay (+36.57% in W9 to -0.03% in W16) and reduced variable CM/user by -33.13%.",
            s["body"],
        ),

        Paragraph("<b>2. Methodology &amp; Business Definitions</b>", s["h2"]),
        Paragraph(
            "• <b>Night vs. Day:</b> Night = 00:00 to before 04:00 IST; Day = 04:00 to before 24:00 IST. All legacy_pos UTC timestamps were converted to IST prior to classification.<br/>"
            "• <b>Launch Cutoff:</b> 2026-09-28 00:00 IST (Week 9). Since-launch metrics cover Weeks 9–16 (56 days).<br/>"
            "• <b>Population &amp; Revenue:</b> Cleaned, delivered orders only for operational KPIs; all 42,000 assigned users for experiment ITT metrics. "
            "Net revenue = 22% × (Net GMV − Discount) + Delivery Fee, where Net GMV = GMV − Refunded GMV.",
            s["body"],
        ),

        Paragraph("<b>3. Data Quality Audit (Before &amp; After Counts)</b>", s["h2"]),
    ]

    dq_rows = [["ID", "Issue", "Affected", "Before", "After", "Cleaning Rule"]]
    for r in dq.itertuples():
        dq_rows.append([
            r.issue_id,
            Paragraph(str(r.issue_name), s["tbl"]),
            f"{int(r.affected_rows):,}",
            f"{int(r.records_before):,}",
            f"{int(r.records_after):,}",
            Paragraph(str(r.cleaning_rule), s["tbl"]),
        ])
    story.append(_styled_table(dq_rows, col_widths=[14 * mm, 36 * mm, 16 * mm, 16 * mm, 16 * mm, 82 * mm]))

    story.append(PageBreak())
    story.append(Paragraph("<b>4. All 12 Business Questions &amp; Reproducible SQL Queries</b>", s["h2"]))
    ans_rows = [["Q#", "Business Question & Assumptions", "Final Numerical Answer", "DuckDB SQL Query", "Status"]]
    for r in ans.itertuples():
        sql_escaped = html.escape(str(r.sql_query)).replace("\n", "<br/>")
        q_block = f"<b>{html.escape(str(r.business_question))}</b><br/><i>{html.escape(str(r.relevant_assumptions))}</i>"
        ans_rows.append([
            f"Q{r.question_number}",
            Paragraph(q_block, s["tbl"]),
            Paragraph(html.escape(str(r.final_numerical_answer)), s["tbl"]),
            Paragraph(f"<font face='Courier' size='6.2'>{sql_escaped}</font>", s["tbl"]),
            str(r.validation_status),
        ])
    story.append(_styled_table(ans_rows, col_widths=[8 * mm, 44 * mm, 42 * mm, 76 * mm, 10 * mm]))

    story.append(Paragraph("<b>5. Unit Economics &amp; Store-Night Allocation</b>", s["h2"]))
    story.append(Paragraph(
        "Night store fixed cost (Rs.2,300/store/night × 16 night-enabled stores × 56 nights = Rs.2,060,800) is accounted for via a complete 896-row store-night grid "
        "(0 zero-order store-nights observed). Before fixed store cost, night orders generate +Rs.45.87/order variable CM; after Rs.70.23/order allocated store cost, "
        "<b>night orders are contribution-margin NEGATIVE (-Rs.24.36/order)</b>. Under a stricter sensitivity where 100% of refunded GMV is absorbed as lost inventory, night CM is -Rs.34.43/order.",
        s["body"],
    ))
    ue_rows = [["City", "Day Part", "Orders", "Var. CM/Ord", "Store Cost", "CM/Ord", "Total CM (INR)", "Break-Even/Night"]]
    for r in ue_city.itertuples():
        be = f"{r.breakeven_orders_per_store_night:.1f}" if pd.notna(r.breakeven_orders_per_store_night) else "—"
        ue_rows.append([
            r.city, r.day_part, f"{int(r.orders):,}", f"Rs.{r.variable_cm_per_order:.2f}",
            f"Rs.{r.night_store_cost_total:,.0f}", f"Rs.{r.cm_per_order:.2f}", f"Rs.{r.cm_total:,.0f}", be,
        ])
    story.append(_styled_table(ue_rows, col_widths=[24 * mm, 16 * mm, 18 * mm, 22 * mm, 24 * mm, 20 * mm, 30 * mm, 26 * mm]))

    story.append(PageBreak())
    story.append(Paragraph("<b>6. Experiment Analysis (Free Delivery vs. Control, N=42,000)</b>", s["h2"]))
    story.append(Paragraph(
        "Sample Ratio Mismatch check passed (21,098 free_delivery vs. 20,902 control; 50.23%, χ²=0.915, p=0.339). "
        "Randomization was balanced on city (p=0.493), pre-launch orders/user (p=0.826), and pre-launch GMV/user (p=0.534), with a minor imbalance in pre-launch active rate (86.82% vs. 85.77%, p=0.0017).",
        s["body"],
    ))
    exp_rows = [["Metric (ITT)", "Free Deliv.", "Control", "Lift (%)", "95% Boot CI", "p-value"]]
    for r in exp_res.itertuples():
        exp_rows.append([
            Paragraph(str(r.metric), s["tbl"]),
            f"{r.free_delivery_mean:.4f}",
            f"{r.control_mean:.4f}",
            f"{r.rel_lift_pct:+.2f}%",
            f"[{r.ci_95_low:.4f}, {r.ci_95_high:.4f}]",
            f"{r.welch_p_value:.2e}",
        ])
    story.append(_styled_table(exp_rows, col_widths=[64 * mm, 22 * mm, 22 * mm, 18 * mm, 34 * mm, 20 * mm]))

    story.append(Paragraph("<b>Weekly Novelty Decay (Night Orders / Assigned User, W9–W16)</b>", s["h3"]))
    wk_rows = [["Week", "Start (IST)", "Free Deliv.", "Control", "Diff", "Lift (%)", "p-value"]]
    for r in exp_wk.itertuples():
        wk_rows.append([f"W{r.week_num}", r.week_start_ist, f"{r.free_delivery_orders_per_user:.5f}", f"{r.control_orders_per_user:.5f}", f"{r.abs_diff:+.5f}", f"{r.rel_lift_pct:+.2f}%", f"{r.p_value:.4f}"])
    story.append(_styled_table(wk_rows, col_widths=[16 * mm, 28 * mm, 28 * mm, 28 * mm, 26 * mm, 26 * mm, 28 * mm]))

    story.append(Paragraph("<b>7. Customer Analysis &amp; 4-Week Demand Forecast</b>", s["h2"]))
    story.append(Paragraph(
        "• <b>Repeat &amp; Descriptive Comparison (Non-Causal):</b> Night repeat rate is 85.72% (7,687/8,968). Descriptively, night-ordering customers placed 3.439 day orders since launch vs. 3.968 for day-only customers (and 3.454 vs. 3.730 pre-launch), confirming self-selection rather than a daytime halo.<br/>"
        f"• <b>4-Week Forecast (W17–W20):</b> OLS with day-of-week seasonality &amp; linear trend backtested on W15–W16 achieved <b>MAPE = {bt.iloc[0]['mape_pct']:.2f}%</b> (MAE = {bt.iloc[0]['mae_orders_per_day']:.1f}/day, 100% 95% PI coverage). "
        "Forecasted W17–W20 total is <b>13,433 night orders</b> (95% PI: 11,828–15,038; ~30.0 orders/store-night).",
        s["body"],
    ))

    story.append(Paragraph("<b>8. AI Judgment &amp; Independent Verification</b>", s["h2"]))
    story.append(Paragraph(
        "• <b>Where AI Helped:</b> Rapid schema profiling, vectorized DuckDB/Pandas pipeline generation, bootstrap CI computation, and automated pytest validation.<br/>"
        "• <b>Independently Checked:</b> All 12 business answers cross-checked between DuckDB SQL and independent Pandas computations; store-night grid verified against 16×56=896 expected records; experiment denominators verified at 42,000 assigned users.<br/>"
        "• <b>Actual Errors/Issues Detected &amp; Corrected:</b> (1) Initial city mapping missed 9,041 rows of <i>'hyderabad '</i> due to trailing whitespace, caught via repr() value inspection and fixed with .str.strip().str.lower(); "
        "(2) Refund rows initially showed 0 order_id matches until inspection revealed the '-R' suffix (e.g., O0306630-R), enabling exact 10,005/10,005 linkage to original delivered orders; "
        "(3) statsmodels.api failed to load due to a Windows DLL policy on linbin, replaced with exact numpy/scipy OLS prediction intervals.<br/>"
        "• <b>Human Judgment Required:</b> Strategic trade-off between exiting Hyderabad/Gurugram vs. testing higher minimum-basket fees, and acceptable payback horizon for customer habit formation.",
        s["body"],
    ))

    story.append(Paragraph("<b>9. Limitations &amp; Recommendations</b>", s["h2"]))
    story.append(Paragraph(
        "• <b>Limitations:</b> Lack of session-level app-open denominator for true exposed conversion; minor pre-launch active-rate imbalance (p=0.0017); 8-week post-launch window.<br/>"
        "• <b>Recommendations:</b> Exit Hyderabad &amp; Gurugram night operations, end the blanket Rs.25 free-delivery subsidy, and focus on lifting Bengaluru &amp; Mumbai above 50.1 orders/store-night.",
        s["body"],
    ))

    doc.build(story)


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    cfo_path = REPORTS_DIR / "cfo_decision_memo.pdf"
    rep_path = REPORTS_DIR / "zippto_final_report.pdf"
    build_cfo_memo(str(cfo_path))
    build_final_report(str(rep_path))
    print(f"Generated {cfo_path}")
    print(f"Generated {rep_path}")


if __name__ == "__main__":
    main()
