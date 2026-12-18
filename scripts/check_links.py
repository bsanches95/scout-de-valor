"""Activity 3.2 check: show the player pairs that were matched without comparing names.

Pairs made by "club_dob" (same club, season and birth date) ignore the names, so
they are listed side by side to confirm they are the same person (nicknames such
as Gabigol) and not a coincidence.

Run from the repository root with the virtual environment active:
    python scripts/check_links.py
"""

from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_FILE = ROOT / "data" / "warehouse.duckdb"

QUERY = """
SELECT
    l.method,
    a.player_name                          AS api_name,
    CONCAT(a.first_name, ' ', a.last_name) AS api_full_name,
    t.player_name                          AS transfermarkt_name,
    a.birth_date                           AS api_birth_date,
    t.birth_date                           AS tm_birth_date,
    l.name_score
FROM silver.player_link AS l
JOIN silver.api_player AS a ON a.player_id = l.player_id
JOIN silver.tm_player AS t ON t.tm_player_id = l.tm_player_id
WHERE l.method IN ('club_dob', 'club_name')
ORDER BY l.method, l.name_score
"""

if __name__ == "__main__":
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 10)
    con = duckdb.connect(str(DB_FILE), read_only=True)
    print(con.execute(QUERY).df().to_string(index=False))
