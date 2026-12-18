-- severity: error
-- One row per valid stint or player season with an impossible value: negative counts or market value,
-- or more minutes than a 38-match season holds (38 x 90).
SELECT 'player_stint' AS source_table, player_id, team_id, season, 'minutes' AS field, CAST(minutes AS DOUBLE) AS field_value
FROM gold.player_stint
WHERE is_valid AND (minutes < 0 OR minutes > 38 * 90)
UNION ALL
SELECT 'player_stint', player_id, team_id, season, 'goals', goals
FROM gold.player_stint
WHERE is_valid AND goals < 0
UNION ALL
SELECT 'player_stint', player_id, team_id, season, 'passes_total', passes_total
FROM gold.player_stint
WHERE is_valid AND passes_total < 0
UNION ALL
SELECT 'player_season', player_id, team_id, season, 'market_value_eur', market_value_eur
FROM gold.player_season
WHERE market_value_eur < 0;
