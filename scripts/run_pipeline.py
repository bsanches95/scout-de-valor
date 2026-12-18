"""Build the local warehouse: bronze -> silver -> gold, in DuckDB (phase 1).

Steps:
  1. Bronze: load the Parquet and CSV files into DuckDB tables. This is the only
     engine-specific part (DuckDB reads files directly; Snowflake will use a stage
     and COPY INTO in phase 2), so it lives here in Python and not in sql/.
  2. Silver: run every .sql file in sql/silver/, in file-name order
     (docs/sql_compatibility.md).
  3. Python steps that SQL cannot do portably, such as linking the players of the
     two sources (models/player_link.py).
  4. Gold: run every .sql file in sql/gold/, in file-name order.
  5. Print the row count of every table.

The warehouse is the file data/warehouse.duckdb (git-ignored).

Run from the repository root with the virtual environment active:
    python scripts/run_pipeline.py
"""

import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # so "models" and "extract" import when run as a script

from models import player_link  # noqa: E402
DB_FILE = ROOT / "data" / "warehouse.duckdb"
SQL_DIR = ROOT / "sql"

# bronze table -> source file (path relative to the repository root)
BRONZE_SOURCES = {
    "api_football_player_season": "data/bronze/api_football_player_season.parquet",
    "transfermarkt_squad_player": "data/bronze/transfermarkt_squad_player.parquet",
    "squad_cost_limits": "data/manual/squad_cost_limits.csv",
    "espanyol_salaries": "data/manual/espanyol_salaries.csv",
}


def load_bronze(con: duckdb.DuckDBPyConnection) -> None:
    for table, relative in BRONZE_SOURCES.items():
        path = ROOT / relative
        if not path.exists():
            print(f"  [SKIP] bronze.{table}: {relative} not found")
            continue
        reader = "read_parquet" if path.suffix == ".parquet" else "read_csv_auto"
        con.execute(f"CREATE OR REPLACE TABLE bronze.{table} AS "
                    f"SELECT * FROM {reader}('{path.as_posix()}')")
        rows = con.execute(f"SELECT COUNT(*) FROM bronze.{table}").fetchone()[0]
        print(f"  bronze.{table}: {rows:,} rows")


def run_layer(con: duckdb.DuckDBPyConnection, layer: str) -> bool:
    files = sorted((SQL_DIR / layer).glob("*.sql"))
    if not files:
        print(f"  (no SQL files in sql/{layer}/ yet)")
        return True
    for sql_file in files:
        started = time.perf_counter()
        try:
            con.execute(sql_file.read_text(encoding="utf-8"))
        except duckdb.Error as exc:
            print(f"  [FAIL] {sql_file.relative_to(ROOT).as_posix()}\n         {exc}")
            return False
        print(f"  [OK]   {sql_file.relative_to(ROOT).as_posix()} ({time.perf_counter() - started:.1f}s)")
    return True


def print_counts(con: duckdb.DuckDBPyConnection) -> None:
    tables = con.execute(
        "SELECT table_schema, table_name FROM information_schema.tables "
        "WHERE table_schema IN ('silver', 'gold') ORDER BY 1, 2").fetchall()
    for schema, table in tables:
        rows = con.execute(f"SELECT COUNT(*) FROM {schema}.{table}").fetchone()[0]
        print(f"  {schema}.{table}: {rows:,} rows")


def main() -> int:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_FILE))
    for schema in ("bronze", "silver", "gold"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    print("1. Bronze (loading files)")
    load_bronze(con)

    print("\n2. Silver (sql/silver/)")
    if not run_layer(con, "silver"):
        print("\nStopped: fix the SQL file above and run again.")
        return 1

    print("\n3. Python steps")
    print("  models/player_link.py: linking API-Football and Transfermarkt players")
    player_link.run(con)

    print("\n4. Gold (sql/gold/)")
    if not run_layer(con, "gold"):
        print("\nStopped: fix the SQL file above and run again.")
        return 1

    print("\n5. Tables")
    print_counts(con)
    con.close()
    print(f"\nWarehouse: {DB_FILE.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
