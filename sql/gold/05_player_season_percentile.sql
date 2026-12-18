-- One row per regular player stint and metric: the value and its percentile (0 to 100) among players of the same
-- position group, league and season. 100 is always the best: metrics where less is better are ranked in reverse.
-- Goalkeepers are ranked only on goalkeeping and passing metrics, outfield players on everything else
-- (silver.metric_catalog, applies_to). Tied values share the midpoint of their ranks.
-- Long format (one row per metric) so the report and the next stages can pick metrics without changing the table.
-- is_short_sample marks players under 1.5x the minutes cut: their per-90 figures swing more, so read them with care.
-- A metric with no value for a player (a ratio with no attempts) gets no row and does not count in that ranking.
CREATE OR REPLACE TABLE gold.player_season_percentile AS
WITH long_values AS (
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'goals_per90' AS metric, CAST(goals_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'non_penalty_goals_per90' AS metric, CAST(non_penalty_goals_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'assists_per90' AS metric, CAST(assists_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'np_goal_contributions_per90' AS metric, CAST(np_goal_contributions_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'shots_per90' AS metric, CAST(shots_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'shots_on_target_per90' AS metric, CAST(shots_on_target_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'key_passes_per90' AS metric, CAST(key_passes_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'dribbles_successful_per90' AS metric, CAST(dribbles_successful_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'fouls_drawn_per90' AS metric, CAST(fouls_drawn_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'passes_per90' AS metric, CAST(passes_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'passes_accuracy' AS metric, CAST(passes_accuracy AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'tackles_padj_per90' AS metric, CAST(tackles_padj_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'interceptions_padj_per90' AS metric, CAST(interceptions_padj_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'blocks_per90' AS metric, CAST(blocks_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'defensive_actions_padj_per90' AS metric, CAST(defensive_actions_padj_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'duels_won_per90' AS metric, CAST(duels_won_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'fouls_committed_per90' AS metric, CAST(fouls_committed_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'saves_per90' AS metric, CAST(saves_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'goals_conceded_per90' AS metric, CAST(goals_conceded_per90 AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'shot_accuracy' AS metric, CAST(shot_accuracy AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'np_goals_per_shot' AS metric, CAST(np_goals_per_shot AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'duel_win_rate' AS metric, CAST(duel_win_rate AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'dribble_success_rate' AS metric, CAST(dribble_success_rate AS DOUBLE) AS metric_value FROM gold.player_season_per90
    UNION ALL
    SELECT player_id, team_id, league_code, season, position_group, minutes, 'save_rate' AS metric, CAST(save_rate AS DOUBLE) AS metric_value FROM gold.player_season_per90
),

ranked AS (
    SELECT
        v.player_id,
        v.team_id,
        v.league_code,
        v.season,
        v.position_group,
        v.minutes,
        v.metric,
        c.metric_family,
        c.label_pt,
        c.higher_is_better,
        v.metric_value,
        COUNT(*) OVER (PARTITION BY v.league_code, v.season, v.position_group, v.metric)   AS peers,
        RANK() OVER (
            PARTITION BY v.league_code, v.season, v.position_group, v.metric
            ORDER BY CASE WHEN c.higher_is_better THEN v.metric_value ELSE -v.metric_value END
        )                                                                                     AS rank_low_to_high,
        COUNT(*) OVER (PARTITION BY v.league_code, v.season, v.position_group, v.metric, v.metric_value)
                                                                                              AS tied
    FROM long_values AS v
    JOIN silver.metric_catalog AS c
        ON c.metric = v.metric
    WHERE v.metric_value IS NOT NULL
      AND v.position_group IS NOT NULL
      AND (c.applies_to = 'all'
           OR (c.applies_to = 'goalkeeper' AND v.position_group = 'goalkeeper')
           OR (c.applies_to = 'outfield' AND v.position_group <> 'goalkeeper'))
)

SELECT
    r.player_id,
    r.team_id,
    r.league_code,
    r.season,
    r.position_group,
    r.minutes,
    r.minutes < 1350.0 * t.season_progress     AS is_short_sample,
    r.metric,
    r.metric_family,
    r.label_pt,
    r.higher_is_better,
    r.metric_value,
    r.peers,
    -- Tied players share the midpoint of their ranks, so a block of equal values is not all pushed to the bottom.
    100.0 * ((r.rank_low_to_high - 1) + (r.tied - 1) / 2.0) / NULLIF(r.peers - 1, 0)    AS percentile
FROM ranked AS r
JOIN gold.team_season AS t
    ON t.team_id = r.team_id
   AND t.season = r.season;
