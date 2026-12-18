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
| API-Football | Player season statistics (Brasileirão and LaLiga) |
| Transfermarkt | Squads, detailed position, birth date, market value, contract, transfer fees |
| LaLiga | Official squad cost limit per club |
| Capology | Salary estimates for Espanyol's squad |

Raw data from these sources is not redistributed. Only code and derived metrics are published.
Collection rules and the decision log are in [docs/data_sources.md](docs/data_sources.md).

## Metrics by position

Each player is compared with players of the same position group, league and season, as a percentile
(100 is always the best). The metrics per position live in `sql/silver/position_metric.sql`, each with
its reason. ★ marks the headline metrics; the rest complete the profile used to find similar players.

| Position | Metrics |
| --- | --- |
| Centre-back (10) | ★ defensive_actions_padj_per90, ★ duel_win_rate, tackles_padj_per90, interceptions_padj_per90, blocks_per90, duels_won_per90, fouls_committed_per90, passes_per90, non_penalty_goals_per90, shots_per90 |
| Full-back (11) | ★ key_passes_per90, ★ tackles_padj_per90, assists_per90, dribbles_successful_per90, dribble_success_rate, interceptions_padj_per90, duels_won_per90, duel_win_rate, passes_per90, fouls_drawn_per90, fouls_committed_per90 |
| Defensive midfielder (11) | ★ defensive_actions_padj_per90, ★ passes_per90, tackles_padj_per90, interceptions_padj_per90, duels_won_per90, duel_win_rate, blocks_per90, key_passes_per90, dribble_success_rate, fouls_drawn_per90, fouls_committed_per90 |
| Midfielder (12) | ★ key_passes_per90, ★ np_goal_contributions_per90, assists_per90, non_penalty_goals_per90, shots_per90, shot_accuracy, dribbles_successful_per90, dribble_success_rate, passes_per90, fouls_drawn_per90, tackles_padj_per90, duels_won_per90 |
| Winger (12) | ★ np_goal_contributions_per90, ★ dribbles_successful_per90, non_penalty_goals_per90, assists_per90, key_passes_per90, dribble_success_rate, shots_per90, shots_on_target_per90, np_goals_per_shot, fouls_drawn_per90, duels_won_per90, tackles_padj_per90 |
| Striker (12) | ★ non_penalty_goals_per90, ★ np_goals_per_shot, shots_per90, shots_on_target_per90, shot_accuracy, np_goal_contributions_per90, assists_per90, key_passes_per90, duels_won_per90, duel_win_rate, fouls_drawn_per90, dribbles_successful_per90 |
| Goalkeeper (4) | ★ save_rate, saves_per90, goals_conceded_per90, passes_per90 |

Choices:

- **Club-neutral.** No club's playing style is built into the metrics, so the project can serve any club;
  the target club is a setting in `config/scope.yaml`.
- **Non-penalty goals instead of goals.** Penalties depend on who the team's taker is, not on the player.
- **Volume and efficiency together** where the data allows (dribbles completed and dribble success rate).
- **Defensive actions adjusted for possession** (StatsBomb's PAdj), so players of teams that rarely have the
  ball are not favoured. Possession is estimated from pass volume, as the source has no possession figure.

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
- The statistics source has no expected goals (xG), progressive passes, crosses, separate aerial duels or
  shot-quality data for goalkeepers. Goalkeepers are the weakest-measured position (4 metrics).
- API-Football files a player's past season under clubs he joined later, and repeats season totals for players
  who moved mid-season. `gold.player_stint` cleans this with Transfermarkt squads (rules in the file); the
  quality tests in `sql/tests/` check that no repeated season gets through.
- On the free plan, squads are capped at 60 players. In 2023 and 2024 some squads lose real players this way
  (about 4% of the league's minutes); they are recollected with one month of the paid plan.
- API-Football's pass accuracy is too sparse and inconsistent to use, so it gets no percentile.
