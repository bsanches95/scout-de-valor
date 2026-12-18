-- severity: error
-- One row per player and season that still has two valid stints with the same minutes (a repeated season kept twice).
SELECT player_id, league_code, season, COUNT(*) AS valid_stints, MIN(minutes) AS min_minutes, MAX(minutes) AS max_minutes
FROM gold.player_stint
WHERE is_valid
GROUP BY player_id, league_code, season
HAVING COUNT(*) > 1
   AND MIN(minutes) >= 0.99 * MAX(minutes);
