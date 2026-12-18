-- severity: error
-- One row per player, team and season that appears more than once in gold.player_season.
SELECT player_id, team_id, season, COUNT(*) AS copies
FROM gold.player_season
GROUP BY player_id, team_id, season
HAVING COUNT(*) > 1;
