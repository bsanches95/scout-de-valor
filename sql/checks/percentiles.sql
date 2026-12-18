-- One row per league, season and position group: how many players are ranked, how many have a short sample,
-- and the range of percentiles (should run from 0 to 100 in every group).
SELECT
    league_code,
    season,
    position_group,
    COUNT(DISTINCT player_id || '-' || team_id)                                       AS players,
    COUNT(DISTINCT CASE WHEN is_short_sample THEN player_id || '-' || team_id END)    AS short_sample,
    ROUND(MIN(percentile), 0)                                                         AS min_pct,
    ROUND(MAX(percentile), 0)                                                         AS max_pct
FROM gold.player_season_percentile
GROUP BY league_code, season, position_group
ORDER BY league_code, season, position_group;
