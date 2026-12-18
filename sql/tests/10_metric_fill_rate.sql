-- severity: warn
-- One row per league, season and metric that under half of the eligible players have a value for.
-- A metric this empty ranks a small, self-selected group: check the source field before using it.
WITH eligible AS (
    SELECT p.league_code, p.season, c.metric, COUNT(*) AS eligible_players
    FROM gold.player_season_per90 AS p
    JOIN silver.metric_catalog AS c
        ON c.applies_to = 'all'
        OR (c.applies_to = 'goalkeeper' AND p.position_group = 'goalkeeper')
        OR (c.applies_to = 'outfield' AND p.position_group <> 'goalkeeper')
    WHERE p.position_group IS NOT NULL
    GROUP BY p.league_code, p.season, c.metric
),

filled AS (
    SELECT league_code, season, metric, COUNT(*) AS filled_players
    FROM gold.player_season_percentile
    GROUP BY league_code, season, metric
)

SELECT
    e.league_code,
    e.season,
    e.metric,
    e.eligible_players,
    COALESCE(f.filled_players, 0)                                              AS filled_players,
    ROUND(100.0 * COALESCE(f.filled_players, 0) / e.eligible_players, 1)      AS filled_pct
FROM eligible AS e
LEFT JOIN filled AS f
    ON f.league_code = e.league_code
   AND f.season = e.season
   AND f.metric = e.metric
WHERE COALESCE(f.filled_players, 0) < 0.5 * e.eligible_players;
