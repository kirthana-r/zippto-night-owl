# Zippto Night Owl — Analytics, Unit Economics & Experimentation

End-to-end analytics engineering, statistical experimentation, unit economics modeling, forecasting, and executive decision support for **Zippto Night Owl** (00:00–04:00 IST night delivery).

## Executive Summary & CFO Recommendation
**Recommendation: MODIFY Night Delivery** — Exit Hyderabad and Gurugram night operations immediately, discontinue the blanket free-delivery subsidy, and focus on lifting Bengaluru and Mumbai above the **50.1 orders/store-night** break-even threshold.

- **Night Unit Economics:** Variable CM is **+Rs.45.87/order**, but Rs.2,300/store-night fixed overhead across 16 stores × 56 nights (Rs.2,060,800) yields **-Rs.24.36 CM/order (-Rs.714,893 total)** vs. **+Rs.94.88/order (+Rs.13.70M)** for Day.
- **City Divergence:** Hyderabad (**-Rs.54.67/order**, -Rs.276.7k) and Gurugram (**-Rs.53.49/order**, -Rs.280.2k) drive 77.9% of night losses; Bengaluru (-Rs.4.69/order, 45.0 orders/store-night) is near break-even.
- **Free-Delivery Experiment (N=42,000):** +14.85% lift in night orders/user (p=1.66e-10), but **no significant lift in buyer conversion** (p=0.377), **full novelty decay to -0.03% by Week 16** (p=0.994), and **-33.13% drop in night variable CM/user** (p=7.31e-54).

## Project Structure
```
├── dashboard/
│   └── app.py                  # Interactive Streamlit + Plotly dashboard (10 tabs, Ask the Data)
├── data/
│   └── README.md               # Schema & relationships (raw CSV/JSON excluded from Git)
├── outputs/                    # Safe, aggregated CSVs (no customer-level PII)
│   ├── business_answers.csv
│   ├── data_quality_report.csv
│   ├── validation_report.csv
│   └── ...
├── reports/
│   ├── cfo_decision_memo.pdf   # 1-page executive CFO memo
│   └── zippto_final_report.pdf # Full technical & analytical report
├── sql/
│   └── business_questions.sql  # DuckDB SQL for all 12 business questions
├── src/
│   ├── config.py
│   ├── clean_data.py           # Data quality audit & cleaning pipeline
│   ├── run_sql_answers.py      # DuckDB runner for 12 business questions
│   ├── unit_economics.py       # Contribution margin & store-night allocation
│   ├── experiment_analysis.py  # SRM, balance, bootstrap ITT, weekly novelty decay
│   ├── bonus_analysis.py       # Non-causal customer comparison & 4-week forecast
│   ├── build_dashboard_data.py # Non-PII aggregated datasets for Streamlit
│   ├── generate_reports.py     # ReportLab PDF generators
│   └── validate.py             # Automated cross-checks
├── tests/
│   └── test_pipeline.py        # Pytest verification suite
└── requirements.txt
```

## Reproduction Instructions
1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Place the raw Zippto Night Owl v1.1 dataset under `data/1797833337810-zippto_night_owl_v1.1/`.
3. Run the end-to-end pipeline:
   ```bash
   python -m src.clean_data
   python -m src.run_sql_answers
   python -m src.unit_economics
   python -m src.experiment_analysis
   python -m src.bonus_analysis
   python -m src.build_dashboard_data
   python -m src.validate
   python -m src.generate_reports
   python -m pytest -v
   ```
4. Launch the interactive dashboard:
   ```bash
   streamlit run dashboard/app.py
   ```
