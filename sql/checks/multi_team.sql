-- One row per stint, only for players with more than one club in the same league and season:
-- the cleaning decision taken in gold.player_stint for each case.
-- passes_total is shown after cleaning (repeated season totals already split by minutes share).
SELECT
    st.league_code,
    st.season,
    ap.player_name,
    t.team_name,
    st.minutes,
    ROUND(st.passes_total, 0)        AS passes_total,
    st.tm_confirmed,
    st.stint_rule,
    st.is_valid
FROM gold.player_stint AS st
LEFT JOIN silver.api_player AS ap
    ON ap.player_id = st.player_id
LEFT JOIN silver.api_team AS t
    ON t.team_id = st.team_id
   AND t.season = st.season
WHERE st.teams_in_season > 1
ORDER BY st.stint_rule, st.league_code, st.season, ap.player_name, st.minutes DESC;
