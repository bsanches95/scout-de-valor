-- One row per stint dropped because Transfermarkt does not list the player in that club's squad.
-- Purpose: find genuine mid-season moves dropped by mistake. A team whose minutes fall well below a full season
-- (coverage_after) and would recover with the dropped stint (coverage_if_kept) points to a real stint.
-- minutes_ratio compares the dropped stint with the player's kept stint: near 1.00 means a repeated season.
WITH team_minutes AS (
    SELECT
        team_id,
        season,
        SUM(CASE WHEN is_valid THEN minutes ELSE 0 END) / (38.0 * 990.0)   AS coverage_after
    FROM gold.player_stint
    GROUP BY team_id, season
),

kept AS (
    SELECT
        player_id,
        league_code,
        season,
        MAX(minutes) AS kept_minutes
    FROM gold.player_stint
    WHERE is_valid
    GROUP BY player_id, league_code, season
)

SELECT
    st.season,
    ap.player_name,
    t.team_name,
    st.minutes,
    st.goals,
    ROUND(CAST(LEAST(st.minutes, k.kept_minutes) AS DOUBLE)
          / NULLIF(GREATEST(st.minutes, k.kept_minutes), 0), 2)                AS minutes_ratio,
    ROUND(tm.coverage_after, 3)                                               AS coverage_after,
    ROUND(tm.coverage_after + st.minutes / (38.0 * 990.0), 3)                 AS coverage_if_kept
FROM gold.player_stint AS st
JOIN kept AS k
    ON k.player_id = st.player_id
   AND k.league_code = st.league_code
   AND k.season = st.season
JOIN team_minutes AS tm
    ON tm.team_id = st.team_id
   AND tm.season = st.season
LEFT JOIN silver.api_player AS ap
    ON ap.player_id = st.player_id
LEFT JOIN silver.api_team AS t
    ON t.team_id = st.team_id
   AND t.season = st.season
WHERE st.stint_rule = 'not_in_tm_squad'
ORDER BY minutes_ratio, st.season, t.team_name;
