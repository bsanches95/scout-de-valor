-- severity: error
-- One row per player, team, league and season that appears more than once in silver.player_season_stats.
SELECT player_id, team_id, league_code, season, COUNT(*) AS copies
FROM silver.player_season_stats
GROUP BY player_id, team_id, league_code, season
HAVING COUNT(*) > 1;
