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
  6. Quality tests: run every .sql file in sql/tests/. Each query returns the rows that
     break a rule, so zero rows is a pass. A file's "-- severity:" line says whether a
     failure is an error (the run fails) or a warning (reported, the run goes on).
  7. Load audit: record the run, the row count of every table and every test result in
     the audit schema, which keeps the history of all runs.

The warehouse is the file data/warehouse.duckdb (git-ignored).

Run from the repository root with the virtual environment active:
    python scripts/run_pipeline.py
"""

import sys
import time
from datetime import datetime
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


def table_counts(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, int]]:
    tables = con.execute(
        "SELECT table_schema, table_name FROM information_schema.tables "
        "WHERE table_schema IN ('bronze', 'silver', 'gold') ORDER BY 1, 2").fetchall()
    return [(schema, table, con.execute(f"SELECT COUNT(*) FROM {schema}.{table}").fetchone()[0])
            for schema, table in tables]


def print_counts(counts: list[tuple[str, str, int]]) -> None:
    for schema, table, rows in counts:
        if schema != "bronze":
            print(f"  {schema}.{table}: {rows:,} rows")


def read_header(sql_text: str, key: str, default: str) -> str:
    """Value of a "-- key: value" line at the top of a SQL file."""
    for line in sql_text.splitlines():
        if not line.startswith("--"):
            break
        name, _, value = line[2:].partition(":")
        if name.strip().lower() == key:
            return value.strip()
    return default


def run_tests(con: duckdb.DuckDBPyConnection) -> list[dict]:
    results = []
    for test_file in sorted((SQL_DIR / "tests").glob("*.sql")):
        sql_text = test_file.read_text(encoding="utf-8")
        severity = read_header(sql_text, "severity", "error")
        try:
            failing = con.execute(sql_text).df()
            failing_rows = len(failing)
            status = "pass" if failing_rows == 0 else ("fail" if severity == "error" else "warn")
        except duckdb.Error as exc:
            failing, failing_rows, status = None, None, "broken"
            print(f"  [BROKEN] {test_file.stem}: {exc}")
        results.append({"test_name": test_file.stem, "severity": severity,
                        "failing_rows": failing_rows, "status": status})
        if status in ("fail", "warn"):
            print(f"  [{status.upper()}]   {test_file.stem}: {failing_rows} row(s)")
            print("         " + failing.head(5).to_string(index=False).replace("\n", "\n         "))
        elif status == "pass":
            print(f"  [PASS]   {test_file.stem}")
    return results


AUDIT_DDL = [
    """CREATE TABLE IF NOT EXISTS audit.load_run (
        run_id VARCHAR, started_at TIMESTAMP, finished_at TIMESTAMP, status VARCHAR,
        tests_failed INTEGER, tests_warned INTEGER)""",
    """CREATE TABLE IF NOT EXISTS audit.table_count (
        run_id VARCHAR, table_schema VARCHAR, table_name VARCHAR, row_count BIGINT)""",
    """CREATE TABLE IF NOT EXISTS audit.test_result (
        run_id VARCHAR, test_name VARCHAR, severity VARCHAR, failing_rows INTEGER, status VARCHAR)""",
]


def write_audit(con, run_id, started_at, status, counts, results) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS audit")
    for ddl in AUDIT_DDL:
        con.execute(ddl)
    failed = sum(r["status"] in ("fail", "broken") for r in results)
    warned = sum(r["status"] == "warn" for r in results)
    con.execute("INSERT INTO audit.load_run VALUES (?, ?, ?, ?, ?, ?)",
                [run_id, started_at, datetime.now(), status, failed, warned])
    if counts:
        con.executemany("INSERT INTO audit.table_count VALUES (?, ?, ?, ?)",
                        [[run_id, s, t, n] for s, t, n in counts])
    if results:
        con.executemany("INSERT INTO audit.test_result VALUES (?, ?, ?, ?, ?)",
                        [[run_id, r["test_name"], r["severity"], r["failing_rows"], r["status"]]
                         for r in results])


def main() -> int:
    started_at = datetime.now()
    run_id = started_at.strftime("%Y%m%d_%H%M%S")
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_FILE))
    for schema in ("bronze", "silver", "gold"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    print(f"Run {run_id}\n")
    print("1. Bronze (loading files)")
    load_bronze(con)

    print("\n2. Silver (sql/silver/)")
    if not run_layer(con, "silver"):
        write_audit(con, run_id, started_at, "failed_silver", [], [])
        print("\nStopped: fix the SQL file above and run again.")
        return 1

    print("\n3. Python steps")
    print("  models/player_link.py: linking API-Football and Transfermarkt players")
    player_link.run(con)

    print("\n4. Gold (sql/gold/)")
    if not run_layer(con, "gold"):
        write_audit(con, run_id, started_at, "failed_gold", [], [])
        print("\nStopped: fix the SQL file above and run again.")
        return 1

    print("\n5. Tables")
    counts = table_counts(con)
    print_counts(counts)

    print("\n6. Quality tests (sql/tests/)")
    results = run_tests(con)
    failed = [r for r in results if r["status"] in ("fail", "broken")]
    warned = [r for r in results if r["status"] == "warn"]
    status = "failed_tests" if failed else "success"

    print("\n7. Load audit")
    write_audit(con, run_id, started_at, status, counts, results)
    con.close()
    passed = len(results) - len(failed) - len(warned)
    print(f"  {passed} passed, {len(warned)} warning(s), {len(failed)} failed: recorded as run {run_id}")
    print(f"\nWarehouse: {DB_FILE.relative_to(ROOT).as_posix()}")
    if failed:
        print("Run finished with failed tests: see step 6.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
