-- severity: error
-- One row per league and season where under 95% of regular players (900+ minutes) are linked to Transfermarkt.
SELECT
    league_code,
    season,
    COUNT(*)                                                       AS regular_players,
    SUM(CASE WHEN tm_player_id IS NOT NULL THEN 1 ELSE 0 END)      AS linked,
    ROUND(100.0 * SUM(CASE WHEN tm_player_id IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 1) AS linked_pct
FROM gold.player_stint
WHERE is_valid
  AND minutes >= 900
GROUP BY league_code, season
HAVING SUM(CASE WHEN tm_player_id IS NOT NULL THEN 1 ELSE 0 END) < 0.95 * COUNT(*);
