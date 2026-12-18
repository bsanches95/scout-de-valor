-- One row per team and season: estimated possession, used to adjust defensive actions (activity 3.5).
-- The data has no possession figure, so it is estimated from pass volume: a team passing as much as the league
-- average gets 50%; possession_pct_est = 100 x team passes / (team passes + league average passes), per match.
-- "Matches" are team player-minutes / 990 (11 players x 90 min), which also works for a season in progress.
CREATE OR REPLACE TABLE gold.team_season AS
WITH team_totals AS (
    SELECT
        team_id,
        league_code,
        season,
        SUM(minutes) / 990.0               AS matches_equiv,
        SUM(passes_total)                  AS passes_total
    FROM gold.player_stint
    WHERE is_valid
    GROUP BY team_id, league_code, season
),

per_match AS (
    SELECT
        team_id,
        league_code,
        season,
        matches_equiv,
        passes_total / NULLIF(matches_equiv, 0)    AS passes_per_match
    FROM team_totals
)

SELECT
    p.team_id,
    p.league_code,
    p.season,
    p.matches_equiv,
    -- Share of the season played, for the minutes cut: the most complete team in the league stands for the
    -- matches played so far. 95%+ counts as a complete season, so small data gaps do not lower the cut.
    CASE WHEN MAX(p.matches_equiv) OVER (PARTITION BY p.league_code, p.season) / 38.0 >= 0.95 THEN 1.0
         ELSE MAX(p.matches_equiv) OVER (PARTITION BY p.league_code, p.season) / 38.0
    END                                                                   AS season_progress,
    p.passes_per_match,
    AVG(p.passes_per_match) OVER (PARTITION BY p.league_code, p.season)    AS league_avg_passes_per_match,
    100.0 * p.passes_per_match
        / NULLIF(p.passes_per_match + AVG(p.passes_per_match) OVER (PARTITION BY p.league_code, p.season), 0)
                                                                          AS possession_pct_est
FROM per_match AS p;
