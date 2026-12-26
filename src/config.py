"""Shared configuration, paths, and business definitions for Zippto Night Owl."""
from pathlib import Path
import json

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "1797833337810-zippto_night_owl_v1.1"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
REPORTS_DIR = PROJECT_ROOT / "reports"
SQL_DIR = PROJECT_ROOT / "sql"

LAUNCH_TS_STR = "2026-09-28 00:00:00"
IST_TZ = "Asia/Kolkata"
NIGHT_HOURS = (0, 1, 2, 3)  # 00:00 to before 04:00 IST

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def load_cost_sheet() -> dict:
    with open(RAW_DATA_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        return json.load(f)
