"""Activity 2.6: run every collection step in order, with a log and a summary.

Steps:
  1. API-Football download   (stops by itself when the daily quota runs out)
  2. API-Football to Parquet  (uses whatever has been downloaded so far)
  3. Transfermarkt            (downloads only what is missing, then rebuilds its Parquet)

A step that stops early (for example, quota reached) does not stop the others.
Everything printed is also saved to data/logs/collection_YYYY-MM-DD_HHMM.log.

Run from the repository root with the virtual environment active:
    python scripts/run_collection.py
    python scripts/run_collection.py --set current   # later, with the Pro plan
"""

import argparse
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "data" / "logs"


def run_step(name: str, args: list[str], log) -> int:
    header = f"\n{'=' * 70}\n{name}\n{'=' * 70}"
    print(header)
    log.write(header + "\n")
    # Force UTF-8 in each step: on Windows a piped Python writes in the console's
    # legacy code page, which turns "Brasileirão" into "Brasileir�o".
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    process = subprocess.Popen(
        [sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", env=env,
    )
    for line in process.stdout:
        print(line, end="")
        log.write(line)
        log.flush()
    return process.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run all data collection steps.")
    parser.add_argument("--set", choices=["development", "current"], default="development",
                        help="API-Football seasons to collect (default: development)")
    args = parser.parse_args()

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    started = datetime.now()
    log_path = LOG_DIR / f"collection_{started:%Y-%m-%d_%H%M}.log"

    steps = [
        ("1. API-Football: download", ["-m", "extract.api_football", "--set", args.set]),
        ("2. API-Football: Parquet and coverage check", ["-m", "extract.flatten_api_football"]),
        ("3. Transfermarkt: download and Parquet", ["-m", "extract.transfermarkt"]),
    ]
    results = []
    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"Collection started {started:%Y-%m-%d %H:%M}\n")
        for name, step_args in steps:
            results.append((name, run_step(name, step_args, log)))

        lines = ["", "=" * 70, "SUMMARY", "=" * 70]
        for name, code in results:
            status = "done" if code == 0 else "stopped early (see above; usually quota or nothing new yet)"
            lines.append(f"  {name}: {status}")
        minutes = (datetime.now() - started).total_seconds() / 60
        lines.append(f"\nTook {minutes:.0f} min. Log saved to {log_path.relative_to(ROOT).as_posix()}")
        summary = "\n".join(lines)
        print(summary)
        log.write(summary + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
