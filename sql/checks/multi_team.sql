-- One row per player, team and season, only for players with more than one team in the same league and season.
-- Purpose: tell genuine mid-season transfers (different numbers per club) from duplicated rows
-- (the same season repeated under two clubs, with near-identical numbers).
WITH multi AS (
    SELECT
        s.player_id,
        s.league_code,
        s.season,
        s.team_id,
        s.appearances,
        s.starts,
        s.minutes,
        s.goals,
        s.assists,
        s.passes_total,
        s.key_passes,
        COUNT(*) OVER (PARTITION BY s.player_id, s.league_code, s.season)    AS teams_in_season,
        MAX(s.minutes) OVER (PARTITION BY s.player_id, s.league_code, s.season) AS max_minutes,
        MIN(s.minutes) OVER (PARTITION BY s.player_id, s.league_code, s.season) AS min_minutes
    FROM silver.player_season_stats AS s
)
SELECT
    m.league_code,
    m.season,
    p.player_name,
    p.team_name,
    m.appearances,
    m.starts,
    m.minutes,
    m.goals,
    m.assists,
    m.passes_total,
    m.key_passes,
    ROUND(CAST(m.min_minutes AS DOUBLE) / NULLIF(m.max_minutes, 0), 2)    AS minutes_ratio
FROM multi AS m
JOIN gold.player_season AS p
    ON p.player_id = m.player_id
   AND p.team_id = m.team_id
   AND p.season = m.season
WHERE m.teams_in_season > 1
ORDER BY minutes_ratio DESC, m.league_code, m.season, p.player_name, m.minutes DESC;
