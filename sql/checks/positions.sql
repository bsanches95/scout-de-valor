-- Activity 3.3 check: players per position group and where the group came from, regular players only.
SELECT
    league_code,
    season,
    position_group,
    position_source,
    COUNT(*) AS players
FROM gold.player_season
WHERE minutes >= 900
GROUP BY league_code, season, position_group, position_source
ORDER BY league_code, season, position_group, position_source;
