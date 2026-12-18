-- severity: warn
-- One row per team in a complete season with under 85% of a season's player-minutes.
-- Expected for some squads on the free plan (60 players per squad); recollected in activity 5.8.
SELECT team_id, league_code, season, ROUND(matches_equiv / 38.0, 3) AS coverage
FROM gold.team_season
WHERE season_progress = 1.0
  AND matches_equiv < 38 * 0.85;
