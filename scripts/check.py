"""Run a saved check query from sql/checks/ against the local warehouse and print the result.

Queries live in files so they never have to be typed in the terminal (PowerShell
treats quotes and || differently from SQL).

Run from the repository root with the virtual environment active:
    python scripts/check.py              # list the available checks
    python scripts/check.py positions    # run sql/checks/positions.sql
"""

import sys
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_FILE = ROOT / "data" / "warehouse.duckdb"
CHECKS_DIR = ROOT / "sql" / "checks"


def main() -> int:
    available = sorted(p.stem for p in CHECKS_DIR.glob("*.sql"))
    if len(sys.argv) < 2 or sys.argv[1] not in available:
        print("Available checks: " + ", ".join(available))
        print("Usage: python scripts/check.py <name>")
        return 1
    query = (CHECKS_DIR / f"{sys.argv[1]}.sql").read_text(encoding="utf-8")
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 20)
    pd.set_option("display.max_rows", 500)
    con = duckdb.connect(str(DB_FILE), read_only=True)
    print(con.execute(query).df().to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
