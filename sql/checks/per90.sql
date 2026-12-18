-- Activity 3.4/3.5 check: does the ranking look like football? Top 5 per position group in the latest
-- Brasileirão season, by the metric that best describes the role.
WITH latest AS (
    SELECT MAX(season) AS season FROM gold.player_season_per90 WHERE league_code = 'BRA1'
),
scored AS (
    SELECT
        p.position_group,
        p.player_name,
        p.team_name,
        p.minutes,
        CASE p.position_group
            WHEN 'striker'              THEN 'non_penalty_goals_per90'
            WHEN 'winger'               THEN 'np_goal_contributions_per90'
            WHEN 'midfielder'           THEN 'key_passes_per90'
            WHEN 'defensive_midfielder' THEN 'defensive_actions_padj_per90'
            WHEN 'full_back'            THEN 'key_passes_per90'
            WHEN 'centre_back'          THEN 'defensive_actions_padj_per90'
            WHEN 'goalkeeper'           THEN 'save_rate'
        END AS metric,
        CASE p.position_group
            WHEN 'striker'              THEN p.non_penalty_goals_per90
            WHEN 'winger'               THEN p.np_goal_contributions_per90
            WHEN 'midfielder'           THEN p.key_passes_per90
            WHEN 'defensive_midfielder' THEN p.defensive_actions_padj_per90
            WHEN 'full_back'            THEN p.key_passes_per90
            WHEN 'centre_back'          THEN p.defensive_actions_padj_per90
            WHEN 'goalkeeper'           THEN p.save_rate
        END AS value
    FROM gold.player_season_per90 AS p
    JOIN latest AS l ON l.season = p.season
    WHERE p.league_code = 'BRA1'
)
SELECT position_group, metric, player_name, team_name, minutes, ROUND(value, 2) AS value
FROM scored
QUALIFY ROW_NUMBER() OVER (PARTITION BY position_group ORDER BY value DESC NULLS LAST) <= 5
ORDER BY position_group, value DESC;
