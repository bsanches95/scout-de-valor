-- severity: warn
-- One row per player season with an age at the start of the season outside 15-45: usually a wrong birth date.
SELECT player_id, team_id, season, player_name, ROUND(age_at_season_start, 1) AS age_at_season_start
FROM gold.player_season
WHERE age_at_season_start < 15
   OR age_at_season_start > 45;
