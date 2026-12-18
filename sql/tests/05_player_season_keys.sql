-- severity: error
-- One row per gold.player_season row with a missing key, name or position group.
SELECT player_id, team_id, league_code, season, player_name, position_group
FROM gold.player_season
WHERE player_id IS NULL
   OR team_id IS NULL
   OR league_code IS NULL
   OR season IS NULL
   OR player_name IS NULL
   OR position_group IS NULL;
