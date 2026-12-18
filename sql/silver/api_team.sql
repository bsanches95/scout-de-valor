-- One row per API-Football team, league and season.
CREATE OR REPLACE TABLE silver.api_team AS
SELECT DISTINCT
    CAST(team_id AS INTEGER)       AS team_id,
    team_name,
    CASE CAST(league_id AS INTEGER)
        WHEN 71 THEN 'BRA1'
        WHEN 140 THEN 'ES1'
    END                            AS league_code,
    CAST(season AS INTEGER)        AS season
FROM bronze.api_football_player_season
WHERE team_id IS NOT NULL;
