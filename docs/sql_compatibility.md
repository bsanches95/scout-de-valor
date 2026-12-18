# SQL compatibility: DuckDB → Snowflake (activity 1.5)

All SQL in `sql/` runs on DuckDB in phase 1 and on Snowflake in phase 2. Following the rules below, the silver and gold files should move to Snowflake with no changes. Anything that cannot follow them goes in the "Exceptions" table at the end.

## The split of work

| Layer | Who does the engine-specific work | Why |
| --- | --- | --- |
| Bronze (loading) | Python loaders, one per engine | Reading files is very different in each engine |
| Silver and gold | Plain SQL files, identical in both engines | This is where the portability matters |
| JSON and text clean-up | Python, before the data reaches bronze | JSON and accent handling differ the most between engines |

So the bronze tables arrive in SQL already **flat** (one column per field, no nested JSON) and with **normalized names** (lower case, no accents), produced in Python.

## Rules for silver and gold SQL

1. **One model per file**, named after the table: `sql/silver/tm_player.sql`. Gold files start with a number (`sql/gold/01_player_season.sql`) because gold tables build on each other and run in file-name order.
2. **Every model starts with** `CREATE OR REPLACE TABLE schema.table AS` followed by a `SELECT`. Both engines support it.
3. **Always qualify tables with their schema** (`bronze.`, `silver.`, `gold.`). Never use a database name in the SQL: the connection chooses the database.
4. **Lower-case names, never quoted, and never a reserved word** (`window`, `order`, `group`, `value`...): rename the column at the source instead.
    Snowflake turns unquoted names into upper case and treats quoted names as case-sensitive; unquoted lower case behaves the same in both engines. Use `snake_case`.
5. **No `SELECT *` in silver and gold.** List the columns, so a change in a source does not silently change a table.
6. **Division always protected:** `goals / NULLIF(minutes, 0)`. Never `DIV0` (Snowflake only) or `//` (DuckDB integer division).
7. **Decimals as `DOUBLE`.** `CAST(x AS DOUBLE)` works in both (in Snowflake it is the same as `FLOAT`).
8. **Dates by subtraction:** `date_a - date_b` gives a number of days in both engines. Age in years: `(season_start - birth_date) / 365.25`. Avoid `DATEDIFF` and `date_diff`, which take their arguments differently.
9. **Conversions that may fail use `TRY_CAST` on text:** `TRY_CAST(CAST(x AS VARCHAR) AS DOUBLE)`. It exists in both and returns `NULL` instead of an error, but Snowflake only accepts text as its input.
10. **Keys with `MD5`** when a table needs a surrogate key: `MD5(CONCAT(player_id, '|', season))`. Never auto-increment columns or sequences.
11. **Window functions are fine** (`PERCENT_RANK`, `ROW_NUMBER`, `AVG() OVER`), and so is `QUALIFY`. Both engines support them.
12. **Numbers:** `ROUND`, `ABS`, `EXP`, `LN`, `SQRT`, `POWER`, `LEAST`, `GREATEST`, `FLOOR`, `CEIL` work the same in both.
13. **Aggregates from this list only:** `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `MEDIAN`, `STDDEV_SAMP`, `PERCENTILE_CONT(p) WITHIN GROUP (ORDER BY x)`.
14. **Text functions from this list only:** `LOWER`, `UPPER`, `TRIM`, `REPLACE`, `CONCAT`, `SPLIT_PART`, `LENGTH`, `LEFT`, `COALESCE`. Anything fancier (accents, regex) is done in Python before bronze.
15. **No engine extras:** no DuckDB list/struct functions, no Snowflake `VARIANT`, `FLATTEN` or `:` JSON paths.
16. **Comments with `--`**, and every file starts with a one-line comment saying what the table holds and its grain, for example `-- One row per player and season.`

## Template for a model

```sql
-- One row per player, team and season, with per-90 metrics.
CREATE OR REPLACE TABLE gold.player_season_per90 AS
SELECT
    s.player_id,
    s.team_id,
    s.season,
    s.minutes,
    s.goals * 90.0 / NULLIF(s.minutes, 0)       AS goals_per90,
    s.key_passes * 90.0 / NULLIF(s.minutes, 0)  AS key_passes_per90,
    (s.season_start - p.birth_date) / 365.25    AS age
FROM silver.player_season AS s
JOIN silver.player AS p
    ON p.player_id = s.player_id
WHERE s.minutes >= 900;
```

## How to check

Before each commit, the SQL runs on DuckDB in the local pipeline. In phase 2 (activity 6.4), the same files run on Snowflake and the gold tables are compared row by row with the DuckDB ones.

## Exceptions

Rules that a file had to break, and why. Each one is fixed by hand during the migration.

| File | Engine-specific code | Reason |
| --- | --- | --- |
| _none yet_ | | |
