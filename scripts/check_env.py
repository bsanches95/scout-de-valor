"""Check that the local environment is ready for phase 1.

Run from the repository root:
    python scripts/check_env.py
"""

import importlib
import sys
from pathlib import Path

REQUIRED = ["duckdb", "pandas", "pyarrow", "requests", "yaml", "dotenv", "sklearn", "numpy"]
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def check_python() -> bool:
    ok = sys.version_info >= (3, 10)
    print(f"[{'OK' if ok else 'FAIL'}] Python {sys.version.split()[0]} (3.10+ required)")
    return ok


def check_packages() -> bool:
    all_ok = True
    for name in REQUIRED:
        try:
            module = importlib.import_module(name)
            version = getattr(module, "__version__", "?")
            print(f"[OK]   {name} {version}")
        except ImportError:
            print(f"[FAIL] {name} not installed (pip install -r requirements.txt)")
            all_ok = False
    return all_ok


def check_duckdb_parquet() -> bool:
    """Write and read a small Parquet file with DuckDB, as the pipeline will."""
    import duckdb

    DATA_DIR.mkdir(exist_ok=True)
    test_file = DATA_DIR / "_env_check.parquet"
    try:
        con = duckdb.connect()
        con.execute(
            "COPY (SELECT 1 AS player_id, 'Test Player' AS name, 90 AS minutes) "
            f"TO '{test_file.as_posix()}' (FORMAT PARQUET)"
        )
        rows = con.execute(f"SELECT COUNT(*) FROM read_parquet('{test_file.as_posix()}')").fetchone()[0]
        ok = rows == 1
        print(f"[{'OK' if ok else 'FAIL'}] DuckDB wrote and read a Parquet file in data/")
        return ok
    except Exception as exc:  # noqa: BLE001
        print(f"[FAIL] DuckDB/Parquet test: {exc}")
        return False
    finally:
        test_file.unlink(missing_ok=True)


def check_data_ignored() -> bool:
    gitignore = ROOT / ".gitignore"
    ok = gitignore.exists() and "data/*" in gitignore.read_text(encoding="utf-8")
    print(f"[{'OK' if ok else 'FAIL'}] data/ is ignored by Git")
    return ok


def main() -> int:
    print("Checking the local environment...\n")
    results = [check_python(), check_packages()]
    if results[-1]:
        results.append(check_duckdb_parquet())
    results.append(check_data_ignored())
    print("\nAll checks passed." if all(results) else "\nSome checks failed. See above.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
