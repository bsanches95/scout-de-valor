-- severity: error
-- One row per percentile that is missing or outside 0-100.
SELECT player_id, team_id, season, metric, percentile
FROM gold.player_season_percentile
WHERE percentile IS NULL
   OR percentile < 0
   OR percentile > 100;
