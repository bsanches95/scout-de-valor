-- One row per regular player, team and season: per-90 metrics, ratios and possession-adjusted defensive actions.
-- Regular = at least 900 minutes, scaled down for a season in progress (900 x matches played / 38).
-- Possession adjustment (StatsBomb's PAdj): action x 2 / (1 + EXP(-0.1 x (team possession - 50))).
-- A team with more of the ball has fewer chances to defend, so its defenders' actions are scaled up.
CREATE OR REPLACE TABLE gold.player_season_per90 AS
WITH base AS (
    SELECT
        p.player_id,
        p.tm_player_id,
        p.team_id,
        p.league_code,
        p.season,
        p.player_name,
        p.team_name,
        p.position_group,
        p.age_at_season_start,
        p.market_value_eur,
        p.contract_end,
        s.minutes,
        s.appearances,
        s.starts,
        s.rating,
        s.goals,
        s.assists,
        s.penalties_scored,
        s.shots_total,
        s.shots_on_target,
        s.key_passes,
        s.passes_total,
        s.passes_accuracy,
        s.tackles,
        s.interceptions,
        s.blocks,
        s.duels_total,
        s.duels_won,
        s.dribbles_attempted,
        s.dribbles_successful,
        s.fouls_drawn,
        s.fouls_committed,
        s.saves,
        s.goals_conceded,
        t.possession_pct_est,
        -- Factor for defensive actions: 1 at 50% possession, above 1 when the team has the ball more.
        2.0 / (1.0 + EXP(-0.1 * (t.possession_pct_est - 50.0)))              AS padj_factor,
        900.0 * LEAST(1.0, t.matches_equiv / 38.0)                            AS min_minutes
    FROM gold.player_season AS p
    JOIN silver.player_season_stats AS s
        ON s.player_id = p.player_id
       AND s.team_id = p.team_id
       AND s.season = p.season
    JOIN gold.team_season AS t
        ON t.team_id = p.team_id
       AND t.season = p.season
)

SELECT
    player_id,
    tm_player_id,
    team_id,
    league_code,
    season,
    player_name,
    team_name,
    position_group,
    age_at_season_start,
    market_value_eur,
    contract_end,
    minutes,
    appearances,
    starts,
    rating,
    possession_pct_est,

    -- Attacking, per 90 minutes
    goals * 90.0 / minutes                                        AS goals_per90,
    (goals - penalties_scored) * 90.0 / minutes                   AS non_penalty_goals_per90,
    assists * 90.0 / minutes                                      AS assists_per90,
    (goals - penalties_scored + assists) * 90.0 / minutes         AS np_goal_contributions_per90,
    shots_total * 90.0 / minutes                                  AS shots_per90,
    shots_on_target * 90.0 / minutes                              AS shots_on_target_per90,
    key_passes * 90.0 / minutes                                   AS key_passes_per90,
    dribbles_successful * 90.0 / minutes                          AS dribbles_successful_per90,
    fouls_drawn * 90.0 / minutes                                  AS fouls_drawn_per90,

    -- Passing
    passes_total * 90.0 / minutes                                 AS passes_per90,
    passes_accuracy                                               AS passes_accuracy,

    -- Defending, per 90 minutes, raw and possession-adjusted
    tackles * 90.0 / minutes                                      AS tackles_per90,
    interceptions * 90.0 / minutes                                AS interceptions_per90,
    blocks * 90.0 / minutes                                       AS blocks_per90,
    tackles * padj_factor * 90.0 / minutes                        AS tackles_padj_per90,
    interceptions * padj_factor * 90.0 / minutes                  AS interceptions_padj_per90,
    (tackles + interceptions + blocks) * padj_factor * 90.0 / minutes AS defensive_actions_padj_per90,
    duels_won * 90.0 / minutes                                    AS duels_won_per90,
    fouls_committed * 90.0 / minutes                              AS fouls_committed_per90,

    -- Goalkeeping, per 90 minutes
    saves * 90.0 / minutes                                        AS saves_per90,
    goals_conceded * 90.0 / minutes                               AS goals_conceded_per90,

    -- Ratios (NULL when the player has no attempts)
    shots_on_target * 1.0 / NULLIF(shots_total, 0)                AS shot_accuracy,
    (goals - penalties_scored) * 1.0 / NULLIF(shots_total, 0)     AS np_goals_per_shot,
    duels_won * 1.0 / NULLIF(duels_total, 0)                      AS duel_win_rate,
    dribbles_successful * 1.0 / NULLIF(dribbles_attempted, 0)     AS dribble_success_rate,
    saves * 1.0 / NULLIF(saves + goals_conceded, 0)               AS save_rate
FROM base
WHERE minutes >= min_minutes;
