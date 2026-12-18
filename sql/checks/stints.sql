-- One row per league, season and cleaning rule: how many stints each rule decided, and how many are kept.
SELECT
    league_code,
    season,
    stint_rule,
    COUNT(*)                                          AS stints,
    SUM(CASE WHEN is_valid THEN 1 ELSE 0 END)         AS kept,
    SUM(minutes)                                      AS minutes
FROM gold.player_stint
GROUP BY league_code, season, stint_rule
ORDER BY league_code, season, stint_rule;
