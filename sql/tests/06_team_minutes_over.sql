-- severity: error
-- One row per team and season with more player-minutes than a full season allows (38 matches x 11 x 90, plus 5%).
-- More than that means duplicated rows got through.
SELECT team_id, league_code, season, ROUND(matches_equiv, 1) AS matches_equiv
FROM gold.team_season
WHERE matches_equiv > 38 * 1.05;
