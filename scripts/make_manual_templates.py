"""Activity 2.5: create the two hand-filled CSV files, pre-filled where possible.

Creates (never overwrites an existing file):
  data/manual/squad_cost_limits.csv   one row per LaLiga club and season, limit left blank
  data/manual/espanyol_salaries.csv   Espanyol's current squad, salary left blank

Run from the repository root with the virtual environment active:
    python scripts/make_manual_templates.py
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
TM_FILE = ROOT / "data" / "bronze" / "transfermarkt_squad_player.parquet"
OUT_DIR = ROOT / "data" / "manual"
SCOPE_FILE = ROOT / "config" / "scope.yaml"

LIMITS_URL = "https://www.laliga.com/transparencia/gestion-economica/limite-coste-plantilla"
SALARIES_URL = "https://capology.com/club/espanyol/nominas/"
ESPANYOL_TM_ID = 714


def write_once(df: pd.DataFrame, path: Path) -> None:
    if path.exists():
        print(f"[SKIP] {path.relative_to(ROOT).as_posix()} already exists; not overwritten.")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")  # utf-8-sig opens correctly in Excel
    print(f"[OK]   {path.relative_to(ROOT).as_posix()} created with {len(df)} rows.")


def main() -> int:
    if not TM_FILE.exists():
        print("Transfermarkt data not found. Run: python -m extract.transfermarkt")
        return 1
    tm = pd.read_parquet(TM_FILE)
    scope = yaml.safe_load(SCOPE_FILE.read_text(encoding="utf-8"))
    current_season = max(scope["leagues"]["target"]["seasons"]["current"])

    # 1. Squad cost limits: every LaLiga club of the current season.
    clubs = (tm[(tm["league_code"] == "ES1") & (tm["season"] == current_season)]
             [["tm_club_id", "club_name"]].drop_duplicates().sort_values("club_name"))
    limits = clubs.assign(
        season=f"{current_season}-{str(current_season + 1)[-2:]}",
        limit_window="after summer window",
        limit_eur="",
        date_checked="",
        source_url=LIMITS_URL,
    )
    limits.loc[limits["tm_club_id"] == ESPANYOL_TM_ID, "limit_eur"] = "61800000"
    write_once(limits, OUT_DIR / "squad_cost_limits.csv")

    # 2. Espanyol salaries: the current squad.
    squad = (tm[(tm["tm_club_id"] == ESPANYOL_TM_ID) & (tm["season"] == current_season)]
             [["tm_player_id", "player_name", "position_detail", "contract_end", "market_value_eur"]]
             .sort_values(["position_detail", "player_name"]))
    salaries = squad.assign(
        season=f"{current_season}-{str(current_season + 1)[-2:]}",
        gross_annual_salary_eur="",
        date_checked="",
        source_url=SALARIES_URL,
    )
    write_once(salaries, OUT_DIR / "espanyol_salaries.csv")

    print("\nFill the blank columns by hand (numbers without dots or currency signs, e.g. 1500000;")
    print("dates as YYYY-MM-DD). Leave a cell blank when the source has no value.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
