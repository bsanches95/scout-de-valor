# SQL compatibility: DuckDB → Snowflake

All SQL in `sql/` must run on DuckDB (phase 1) and on Snowflake (phase 2) with as few changes as possible. This file is completed in activity 1.5 and updated whenever a difference is found.

## Rules

- Use standard SQL and functions that exist in both engines.
- Use `CREATE OR REPLACE TABLE ... AS SELECT` for every model.
- Write identifiers in lower case, without quotes.
- Keep engine-specific code out of the SQL files; when unavoidable, list it below.

## Known differences

| Topic | DuckDB | Snowflake | Approach |
| --- | --- | --- | --- |
| Reading files | `read_parquet('path')` | stage + `COPY INTO` | Only in bronze loaders, never in silver/gold |
| _to be filled_ | | | |
