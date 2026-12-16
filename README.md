# Scout de Valor: Brasileirão → Espanyol

A data pipeline and scouting model that finds players in Brazil's Série A who fit RCD Espanyol's needs, are undervalued relative to their performance, and fit within the club's LaLiga squad cost limit.

> Status: in development. This README grows as each stage is completed.

## The problem

A mid-budget LaLiga club has to sign well and cheaply. This project answers four questions:

1. Where is Espanyol's squad weakest compared with the rest of LaLiga?
2. Which Série A players best match the profile the club needs, after adjusting for the gap between the two leagues?
3. Which of those players perform above what their market value suggests?
4. How much of Espanyol's squad cost limit would each target consume per season?

## Architecture

The project runs in two phases, so the Snowflake trial (30 days) is used only once the pipeline is ready.

| Phase | Weeks | Where it runs | What happens |
| --- | --- | --- | --- |
| 1. Local | 1–5 | Python + DuckDB on a laptop | Data collection to Parquet, bronze/silver/gold layers in SQL, models |
| 2. Cloud | 6–8 | Snowflake + GitHub Actions + Power BI | Migration, scheduled collection, final Power BI report |

SQL is written to run on both DuckDB and Snowflake (see `docs/sql_compatibility.md`).

## Repository structure

```
scout-de-valor/
├── config/        # project scope: seasons, leagues, position groups, minimum minutes
├── data/          # local data (git-ignored; never published)
├── docs/          # methodology notes and design decisions
├── extract/       # Python extractors (Sofascore, Transfermarkt, LaLiga cost limits)
├── models/        # league adjustment, similarity search and market value model
├── scripts/       # utilities (environment check, pipeline runners)
└── sql/
    ├── bronze/    # raw data as collected
    ├── silver/    # cleaned and linked tables
    └── gold/      # player-season metrics, percentiles, value index, cost impact
```

## Data sources

| Source | Used for |
| --- | --- |
| Sofascore | Match and player statistics (Série A and LaLiga) |
| Transfermarkt | Market value, contract, age, transfer fees |
| LaLiga | Official squad cost limit per club |
| Capology | Salary estimates for Espanyol's squad |

Raw data from these sources is not redistributed. Only code and derived metrics are published.

## Getting started

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/check_env.py
```

## Limitations

- Market values are community estimates, not real transfer prices.
- Salaries and the squad cost calculation are estimates; LaLiga's official rules include items this model does not cover.
- The model points to where scouts should look. It does not decide who to sign.
