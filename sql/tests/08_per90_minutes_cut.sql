-- severity: error
-- One row per gold.player_season_per90 row below the minutes cut (900 x season progress).
SELECT p.player_id, p.team_id, p.season, p.minutes, 900.0 * t.season_progress AS min_minutes
FROM gold.player_season_per90 AS p
JOIN gold.team_season AS t
    ON t.team_id = p.team_id
   AND t.season = p.season
WHERE p.minutes < 900.0 * t.season_progress;
